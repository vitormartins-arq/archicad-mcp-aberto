"""Surface safety tests, including the folder wrapper reported from real AC30."""

import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from jsonschema import Draft7Validator

from archicad_mcp_aberto.connection import ArchicadError
from archicad_mcp_aberto.tools import surface_management as sm

# Contract copied from the native R46 input schema, not inferred from the helper.
RENAME_SCHEMA = json.loads(
    (Path(__file__).parents[1] / "fixtures/rename_attributes_r46_input_schema.json").read_text()
)

pytestmark = pytest.mark.anyio
SURFACE = "10000000-0000-4000-8000-000000000001"
FOLDER = "20000000-0000-4000-8000-000000000001"
CONTEXT = {
    "sessionId": "session",
    "projectEpoch": "epoch",
    "projectPath": "Working.pln",
    "modificationStamp": "1",
}
BEFORE = {
    "attributeId": {"guid": SURFACE},
    "index": 7,
    "name": "Stone",
    "texture": {"name": "original.png", "xSize": 2},
    "transparency": 0,
}


@pytest.fixture
def setup(monkeypatch, tmp_path):
    monkeypatch.setenv("ARCHICAD_MCP_RECEIPTS_DIR", str(tmp_path))
    state = {"after": deepcopy(BEFORE), "context": deepcopy(CONTEXT)}

    async def planner(client, operation, requests, target_folder, port):
        return {
            "operation": operation,
            "target": {"port": 19723, "project": deepcopy(CONTEXT)},
            "folders": {FOLDER: {"attributes": [SURFACE]}},
            "file": {"size": 1},
            "items": [
                {
                    "index": 0,
                    "guid": SURFACE,
                    "status": "ready",
                    "before": deepcopy(BEFORE),
                    **(
                        {
                            "new_name": "Rock",
                            "native_state": {"guid": SURFACE, "name": "Stone", "index": 7},
                        }
                        if operation == "rename"
                        else {"target_folder_guid": FOLDER}
                    ),
                }
            ],
        }

    monkeypatch.setattr(sm, "plan", planner)
    monkeypatch.setattr(
        sm.project_save, "_context", AsyncMock(side_effect=lambda *a: deepcopy(state["context"]))
    )
    monkeypatch.setattr(
        sm.model_tasks,
        "_settled_context",
        AsyncMock(side_effect=lambda *a: deepcopy(state["context"])),
    )
    backup = AsyncMock(
        side_effect=[{"confirmation_token": "backup"}, {"status": "verified", "task_token": "task"}]
    )
    save = AsyncMock(side_effect=[{"confirmation_token": "save"}, {"status": "verified"}])
    monkeypatch.setattr(sm.model_tasks, "begin_model_task", backup)
    monkeypatch.setattr(sm.model_tasks, "finish_model_task", save)
    monkeypatch.setattr(
        sm, "details", AsyncMock(side_effect=lambda *a: {SURFACE: deepcopy(state["after"])})
    )
    monkeypatch.setattr(sm, "folders", AsyncMock(return_value={FOLDER: {"attributes": [SURFACE]}}))

    class Client:
        session_id = uuid4()

        async def own_addon(self, port, name, parameters, **kwargs):
            assert name == "RenameAttributes"
            Draft7Validator(RENAME_SCHEMA).validate(parameters)
            assert parameters["expectedContext"] == state["context"]
            assert parameters["renames"][0]["expectedState"] == {
                "guid": SURFACE, "name": "Stone", "index": 7
            }
            state["after"]["name"] = parameters["renames"][0]["newName"]
            return {"results": [{"guid": SURFACE, "success": True}]}

        async def command(self, port, name, parameters, **kwargs):
            state["move"] = (name, parameters)
            return {}

    return Client(), state, backup, save


async def apply(client, operation="rename"):
    arguments = (client, operation, [{"guid": SURFACE, "new_name": "Rock"}])
    preview = await sm.manage_surfaces(*arguments, target_folder_guid=FOLDER, port=19723)
    result = await sm.manage_surfaces(
        *arguments,
        target_folder_guid=FOLDER,
        port=19723,
        dry_run=False,
        confirmation_token=preview["confirmation_token"],
    )
    return preview, result


async def test_rename_preserves_guid_texture_and_saves(setup):
    client, state, backup, save = setup
    _, result = await apply(client)
    assert result["status"] == "verified"
    assert result["items"][0]["after"]["attributeId"]["guid"] == SURFACE
    assert result["items"][0]["after"]["texture"] == BEFORE["texture"]
    assert backup.await_count == save.await_count == 2


async def test_move_uses_official_guid_wrappers_and_verifies_folder(setup):
    client, state, _, _ = setup
    _, result = await apply(client, "move")
    assert result["status"] == "verified"
    assert state["move"] == (
        "MoveAttributesAndFolders",
        {
            "attributeFolderIds": [],
            "attributeIds": [{"attributeId": {"guid": SURFACE}}],
            "targetFolderId": {"guid": FOLDER},
        },
    )


async def test_changed_texture_is_not_saved(setup):
    client, state, _, save = setup
    state["after"]["texture"]["name"] = "wrong.png"
    _, result = await apply(client)
    assert result["items"][0]["status"] == "verification_failed"
    save.assert_not_awaited()


async def test_unknown_write_is_not_retried_or_saved(setup):
    client, _, _, save = setup
    client.own_addon = AsyncMock(side_effect=ArchicadError("timeout"))
    _, result = await apply(client)
    assert result["items"][0]["status"] == "unknown"
    client.own_addon.assert_awaited_once()
    save.assert_not_awaited()


async def test_consumed_token_cannot_be_replayed(setup):
    client, _, _, _ = setup
    preview, _ = await apply(client)
    with pytest.raises(ValueError, match="consumed"):
        await sm.manage_surfaces(
            client,
            "rename",
            [{"guid": SURFACE}],
            port=19723,
            dry_run=False,
            confirmation_token=preview["confirmation_token"],
        )


async def test_changed_project_blocks_dispatch(setup):
    client, state, _, save = setup
    state["context"]["sessionId"] = "other"
    client.own_addon = AsyncMock()
    _, result = await apply(client)
    client.own_addon.assert_not_awaited()
    save.assert_not_awaited()
    assert result["status"] == "needs_review"


async def test_wrong_folder_readback_blocks_save(setup, monkeypatch):
    client, _, _, save = setup
    monkeypatch.setattr(sm, "folders", AsyncMock(return_value={FOLDER: {"attributes": []}}))
    _, result = await apply(client, "move")
    assert result["items"][0]["status"] == "verification_failed"
    save.assert_not_awaited()


def test_reference_scan_includes_face_override_and_nested_profile_surface():
    data = {
        "topSurface": 7,
        "buildingMaterial": 7,
        "profile": {"edge": {"attributeId": {"guid": SURFACE}}},
    }
    found = sm.references(data, {SURFACE: BEFORE}, {7: SURFACE})
    assert len(found) == 2
    assert all("buildingMaterial" not in path for _, path in found)


def test_folder_guid_and_membership_preserved():
    tree = sm.folder_tree(
        {
            "attributeFolderId": {"guid": FOLDER},
            "name": "Folder",
            "attributes": [{"attribute": {"attributeId": {"guid": SURFACE}, "name": "Stone"}}],
        }
    )
    assert tree[FOLDER]["attributes"] == [SURFACE]


def official_folder():
    # Shape reported by API.GetAttributeFolderStructure on AC30 BRA/Tapir1.7.3.
    return {
        "attributeFolderId": {"guid": FOLDER},
        "name": "Root",
        "attributes": [],
        "subfolders": [
            {
                "attributeFolder": {
                    "attributeFolderId": {"guid": "02AE6C7D-FC9A-4951-BA2E-F3CD35B50666"},
                    "name": "00 - SUPERFÍCIES COMPUTÁVEIS",
                    "attributes": [
                        {"attribute": {"attributeId": {"guid": SURFACE.lower()}, "name": "Stone"}}
                    ],
                    "subfolders": [],
                }
            }
        ],
    }


@pytest.mark.parametrize(
    "bad",
    [
        {"attributeId": {"guid": SURFACE}},
        {"attribute": {}},
        {"attribute": {"attributeId": {"guid": "invalid"}}},
        {"attribute": {"attributeId": {"guid": "00000000-0000-0000-0000-000000000000"}}},
        {"attribute": None},
        None,
    ],
)
def test_folder_rejects_malformed_members_instead_of_skipping(bad):
    raw = official_folder()
    raw["attributes"] = [bad]
    with pytest.raises(ValueError, match="Malformed official"):
        sm.folder_tree(raw)


async def test_real_wrapped_folder_preview_rename_and_move(monkeypatch, tmp_path):
    target = "02AE6C7D-FC9A-4951-BA2E-F3CD35B50666"
    raw = official_folder()
    original = deepcopy(raw)
    before = deepcopy(BEFORE)
    source = tmp_path / "Working.pln"
    source.write_bytes(b"OFFLINE")
    context = {**CONTEXT, "projectPath": str(source)}
    monkeypatch.setattr(sm.model_tasks, "_settled_context", AsyncMock(return_value=context))
    monkeypatch.setattr(sm, "details", AsyncMock(return_value={SURFACE: before}))
    monkeypatch.setattr(sm.drafting, "_attributes", AsyncMock(return_value=[deepcopy(BEFORE)]))
    backup = AsyncMock()
    monkeypatch.setattr(sm.model_tasks, "begin_model_task", backup)

    async def command(port, name, parameters=None, **kwargs):
        assert port == 19723
        if name == "GetProductInfo":
            return {"version": 30, "buildNumber": 3001, "languageCode": "BRA"}
        if name == "GetAttributeFolderStructure":
            assert parameters == {"attributeType": "Surface"}
            return {"attributeFolder": deepcopy(raw)}
        assert name == "IsAddOnCommandAvailable"
        return {"available": True}

    c = SimpleNamespace(session_id=uuid4(), command=AsyncMock(side_effect=command))

    # WeakKeyDictionary requires a hashable object.
    class Client:
        session_id = c.session_id
        probe_timeout = 1
        command = c.command
        own_addon = AsyncMock(
            return_value={
                "dryRun": True,
                "results": [
                    {
                        "guid": SURFACE,
                        "ready": True,
                        "before": {"guid": SURFACE, "name": "Stone", "index": 7},
                    }
                ],
            }
        )

    client = Client()
    for operation in ("rename", "move"):
        preview = await sm.manage_surfaces(
            client,
            operation,
            [{"guid": SURFACE, "new_name": "Rock"}],
            target_folder_guid=target,
            port=19723,
        )
        assert preview["items"][0]["status"] == "ready"
        assert preview["items"][0]["before"] == BEFORE
        assert preview["folders"][target]["attributes"] == [SURFACE]
        assert preview["folders"][target]["parent"] == FOLDER
        assert preview["confirmation_token"]
        if operation == "rename":
            assert preview["rename_contract"] == "native-surface-state-v1"
            assert type(preview["runtime_process_id"]) is int
            assert preview["runtime_process_id"] > 0
            Draft7Validator(RENAME_SCHEMA).validate(client.own_addon.call_args.args[2])
            assert preview["items"][0]["native_state"]["index"] == 7
    assert raw == original and before == BEFORE
    backup.assert_not_awaited()


async def test_no_use_found_never_authorizes_deletion(monkeypatch):
    audit = {
        "items": [{"guid": SURFACE, "status": "no_use_found", "proven_unused": False}],
        "limitations": ["incomplete SDK coverage"],
    }
    monkeypatch.setattr(sm, "audit_surface_usage", AsyncMock(return_value=audit))
    client = SimpleNamespace(command=AsyncMock(), own_addon=AsyncMock())
    result = await sm.delete_unused_surfaces(client, [SURFACE], 19723)
    assert result["deleted"] == 0
    assert result["status"] == "blocked_unproven_nonuse"
    client.command.assert_not_awaited()
    client.own_addon.assert_not_awaited()


def test_official_texture_name_is_part_of_configuration():
    row = {
        **BEFORE,
        "official": {
            "name": "Stone",
            "texture": {"name": "wood.jpg"},
            "renderSettings": {"roughness": 0.5},
        },
    }
    renamed = deepcopy(row)
    renamed["name"] = renamed["official"]["name"] = "Rock"
    assert sm.configuration(row) == sm.configuration(renamed)
    renamed["official"]["texture"]["name"] = "other.jpg"
    assert sm.configuration(row) != sm.configuration(renamed)


def test_hierarchy_ids_and_partial_errors_remain_visible():
    data = {
        "subelements": [
            {"cWallPanels": [{"elementId": {"guid": SURFACE}}]},
            {"error": {"message": "unsupported"}},
        ]
    }
    assert sm.element_references(data) == {SURFACE}
    assert sm.collect_errors(data) == [{"message": "unsupported"}]


async def test_preview_does_not_checkpoint_or_write(setup):
    client, _, backup, save = setup
    client.own_addon = AsyncMock()
    await sm.manage_surfaces(client, "rename", [{"guid": SURFACE}], port=19723)
    client.own_addon.assert_not_awaited()
    backup.assert_not_awaited()
    save.assert_not_awaited()


async def test_apply_requires_explicit_port(setup):
    client, _, backup, _ = setup
    preview = await sm.manage_surfaces(client, "rename", [{"guid": SURFACE}], port=19723)
    with pytest.raises(ValueError, match="Explicit port"):
        await sm.manage_surfaces(
            client,
            "rename",
            [{"guid": SURFACE}],
            dry_run=False,
            confirmation_token=preview["confirmation_token"],
        )
    backup.assert_not_awaited()


@pytest.mark.parametrize(
    "name", ["manage_surfaces", "audit_surface_usage", "delete_unused_surfaces"]
)
@pytest.mark.parametrize("explicit_none", [False, True])
@pytest.mark.parametrize("second_state", ["ready", "busy", "no_tapir"])
async def test_surface_tools_refuse_ambiguous_target(name, explicit_none, second_state):
    from archicad_mcp_aberto.connection import AmbiguousTarget
    from tests.unit.test_ambiguous_target import client, instances

    first, second = instances(second_state)
    arguments = {}
    if name == "manage_surfaces":
        arguments = {"operation": "rename", "requests": [{"guid": SURFACE, "new_name": "Rock"}]}
    elif name == "delete_unused_surfaces":
        arguments = {"surface_guids": [SURFACE]}
    if explicit_none:
        arguments["port"] = None
    async with client(first, second) as connection:
        with pytest.raises(AmbiguousTarget):
            await getattr(sm, name)(connection, **arguments)
    assert first.calls == second.calls == ["API.GetProductInfo"]
    assert first.tapir_calls == second.tapir_calls == []


async def test_rename_dispatch_includes_native_snapshot_and_context(setup):
    client, state, _, _ = setup
    original = client.own_addon
    client.own_addon = AsyncMock(side_effect=original)
    _, result = await apply(client)
    assert result["status"] == "verified"
    params = client.own_addon.call_args.args[2]
    assert params["dryRun"] is False
    assert params["expectedContext"] == CONTEXT
    assert params["renames"][0]["expectedState"] == {"guid": SURFACE, "name": "Stone", "index": 7}


async def test_rename_changed_folder_refuses_save(setup, monkeypatch):
    client, _, _, save = setup
    monkeypatch.setattr(sm, "folders", AsyncMock(return_value={FOLDER: {"attributes": []}}))
    _, result = await apply(client)
    assert result["items"][0]["status"] == "verification_failed"
    save.assert_not_awaited()


def test_folder_membership_is_independent_of_display_order():
    first = official_folder()
    member = first["subfolders"][0]["attributeFolder"]["attributes"]
    member.append({"attribute": {"attributeId": {"guid": FOLDER}, "name": "Second"}})
    second = deepcopy(first)
    second["subfolders"][0]["attributeFolder"]["attributes"].reverse()
    assert sm.folder_tree(first) == sm.folder_tree(second)


def test_duplicate_surface_membership_is_refused():
    node = official_folder()
    member = node["subfolders"][0]["attributeFolder"]["attributes"]
    member.append(deepcopy(member[0]))
    with pytest.raises(ValueError, match="Malformed official"):
        sm.folder_tree(node)


def test_old_rename_payload_reproduces_required_root_error():
    legacy = {"attributeType": "Surface", "renames": [{"guid": SURFACE, "newName": "Rock"}]}
    errors = list(Draft7Validator(RENAME_SCHEMA).iter_errors(legacy))
    assert len(errors) == 1
    assert errors[0].validator == "required"
    assert list(errors[0].absolute_path) == []
    assert "dryRun" in errors[0].message


def test_false_dry_run_is_present_and_valid_in_native_contract():
    current = {
        "attributeType": "Surface", "dryRun": False, "expectedContext": CONTEXT,
        "renames": [{"guid": SURFACE, "newName": "Rock",
                     "expectedState": {"guid": SURFACE, "name": "Stone", "index": 7}}],
    }
    assert list(Draft7Validator(RENAME_SCHEMA).iter_errors(current)) == []
