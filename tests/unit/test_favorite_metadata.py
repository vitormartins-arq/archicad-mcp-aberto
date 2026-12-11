"""Offline orchestration and selective metadata verification; not live SDK proof."""

import hashlib
from copy import deepcopy
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from archicad_mcp_aberto.connection import ArchicadError
from archicad_mcp_aberto.tools import favorite_metadata as fm

pytestmark = pytest.mark.anyio
LAYER = "10000000-0000-4000-8000-000000000001"
NEW_LAYER = "10000000-0000-4000-8000-000000000002"
SYSTEM = "20000000-0000-4000-8000-000000000001"
ITEM = "30000000-0000-4000-8000-000000000001"
NEW_ITEM = "30000000-0000-4000-8000-000000000002"
CATEGORY = "40000000-0000-4000-8000-000000000001"
VALUE = "50000000-0000-4000-8000-000000000001"
OTHER_VALUE = "50000000-0000-4000-8000-000000000002"


@pytest.fixture
def native(monkeypatch, tmp_path):
    state = {
        "name": "Concreto armado",
        "elementType": "Wall",
        "layerGuid": LAYER,
        "layerIndex": 1,
        "folder": ["Walls", "Structure"],
        "classifications": [{"systemGuid": SYSTEM, "itemGuid": ITEM}],
        "categories": [{"categoryGuid": CATEGORY, "categoryId": 1, "valueGuid": VALUE}],
        "context": {
            "sessionId": "s",
            "projectEpoch": "e",
            "projectPath": "test.pln",
            "modificationStamp": "1",
        },
    }
    writes = []

    async def addon(client, port, command, params=None, timeout=None):
        assert port == 19725
        if command == "GetFavoriteMetadata":
            return deepcopy(state)
        assert command == "PatchFavoriteMetadata"
        assert params["expectedState"] == state
        if params["dryRun"]:
            return {"ready": True}
        writes.append(deepcopy(params))
        if "layerGuid" in params:
            state["layerGuid"] = params["layerGuid"]
        if "classification" in params:
            state["classifications"] = [deepcopy(params["classification"])]
        if "structuralFunctionGuid" in params:
            state["categories"][0]["valueGuid"] = params["structuralFunctionGuid"]
        return {"dispatched": True}

    async def resolve(client, port):
        return port

    monkeypatch.setattr(fm, "resolve_port", resolve)
    monkeypatch.setattr(fm.grids, "_addon", addon)
    monkeypatch.setenv("ARCHICAD_MCP_RECEIPTS_DIR", str(tmp_path))
    backup = AsyncMock(
        side_effect=[{"confirmation_token": "b"}, {"status": "verified", "task_token": "t"}]
    )
    save = AsyncMock(side_effect=[{"confirmation_token": "f"}, {"status": "verified"}])
    monkeypatch.setattr(fm.model_tasks, "begin_model_task", backup)
    monkeypatch.setattr(fm.model_tasks, "finish_model_task", save)

    class Client:
        session_id = uuid4()

    return Client(), state, writes, backup, save


async def test_preview_has_no_backup_or_mutation(native):
    c, state, writes, backup, save = native
    before = deepcopy(state)
    p = await fm.edit_favorite_metadata(c, {"name": state["name"], "layer_guid": NEW_LAYER}, 19725)
    assert p["items"][0]["status"] == "ready" and p["confirmation_token"]
    assert state == before and not writes
    backup.assert_not_awaited()
    save.assert_not_awaited()


@pytest.mark.parametrize(
    "patch",
    [
        {"layer_guid": NEW_LAYER},
        {"classification": {"system_guid": SYSTEM, "item_guid": NEW_ITEM}},
        {"structural_function_guid": OTHER_VALUE},
        {"layer_guid": NEW_LAYER, "classification": {"system_guid": SYSTEM, "item_guid": NEW_ITEM}},
    ],
)
async def test_patch_checkpoint_readback_and_save(native, patch):
    c, state, writes, backup, save = native
    request = {"name": state["name"], **patch}
    p = await fm.edit_favorite_metadata(c, request, 19725)
    result = await fm.edit_favorite_metadata(c, request, 19725, False, p["confirmation_token"])
    assert result["status"] == "verified" and len(writes) == 1
    assert state["folder"] == ["Walls", "Structure"]
    assert backup.await_count == save.await_count == 2
    with pytest.raises(ValueError, match="consumed"):
        await fm.edit_favorite_metadata(c, request, 19725, False, p["confirmation_token"])
    assert len(writes) == 1


async def test_changed_favorite_blocks_before_backup(native):
    c, state, writes, backup, _ = native
    request = {"name": state["name"], "layer_guid": NEW_LAYER}
    p = await fm.edit_favorite_metadata(c, request, 19725)
    state["folder"] = ["User changed this"]
    with pytest.raises(ValueError, match="changed preview"):
        await fm.edit_favorite_metadata(c, request, 19725, False, p["confirmation_token"])
    assert not writes
    backup.assert_not_awaited()


async def test_backup_failure_prevents_patch(native):
    c, state, writes, backup, save = native
    request = {"name": state["name"], "layer_guid": NEW_LAYER}
    p = await fm.edit_favorite_metadata(c, request, 19725)
    backup.side_effect = [{"confirmation_token": "b"}, {"status": "unknown"}]
    with pytest.raises(ValueError, match="backup required"):
        await fm.edit_favorite_metadata(c, request, 19725, False, p["confirmation_token"])
    assert not writes
    save.assert_not_awaited()


async def test_unknown_patch_not_retried_or_saved(native, monkeypatch):
    c, state, writes, _, save = native
    original = fm.grids._addon

    async def unknown(client, port, command, params=None, timeout=None):
        if command == "PatchFavoriteMetadata" and params["dryRun"] is False:
            writes.append(params)
            raise ArchicadError("lost response")
        return await original(client, port, command, params, timeout)

    monkeypatch.setattr(fm.grids, "_addon", unknown)
    request = {"name": state["name"], "layer_guid": NEW_LAYER}
    p = await fm.edit_favorite_metadata(c, request, 19725)
    result = await fm.edit_favorite_metadata(c, request, 19725, False, p["confirmation_token"])
    assert result["status"] == "needs_review" and len(writes) == 1
    assert result["items"][0]["status"] == "unknown"
    save.assert_not_awaited()


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Wall"},
        {"name": " Wall", "layer_guid": NEW_LAYER},
        {"name": "Wall", "layer_guid": "bad"},
        {"name": "Wall", "element_type": "Unsupported", "layer_guid": NEW_LAYER},
    ],
)
def test_invalid_requests_refused(payload):
    with pytest.raises(ValueError):
        fm.FavoritePatch.model_validate(payload)


@pytest.mark.parametrize("element_type", ["Object", "Lamp"])
async def test_export_preserves_snapshot_and_returns_file_hash(native, monkeypatch, element_type):
    client, state, writes, backup, save = native
    state["elementType"] = element_type
    data = b"favorite export"

    async def addon(client, port, command, params=None, timeout=None):
        assert port == 19725
        if command == "GetFavoriteMetadata":
            return deepcopy(state)
        assert command == "ExportFavorite"
        assert params["expectedState"] == state
        assert params["elementType"] == element_type
        destination = Path(params["directory"])
        assert not list(destination.iterdir())
        (destination / "favorite.xml").write_bytes(data)
        return {"exported": True, "directory": str(destination)}

    monkeypatch.setattr(fm.grids, "_addon", addon)
    result = await fm.export_favorite(client, state["name"], element_type, 19725)
    assert result["files"][0]["sha256"] == hashlib.sha256(data).hexdigest()
    assert not writes
    backup.assert_not_called()
    save.assert_not_called()
