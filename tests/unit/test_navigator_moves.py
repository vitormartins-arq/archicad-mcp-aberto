"""move_navigator_items (Tapir 1.7.0 MoveNavigatorItem), against the simulated Archicad."""

import pytest
from pydantic import ValidationError

from archicad_mcp_aberto.connection import ArchicadClient
from archicad_mcp_aberto.tools import layout_book, navigator, navigator_moves
from tests.unit.fake_archicad import FakeArchicad, fake_transport, ok

pytestmark = pytest.mark.anyio
ARCHITECTURE = "77777777-7777-4777-8777-000000000002"
SCHEDULE = "77777777-7777-4777-8777-000000000004"
LAYOUT = "88888888-8888-4888-8888-000000000013"


@pytest.fixture(autouse=True)
def receipts(tmp_path, monkeypatch):
    monkeypatch.setenv("ARCHICAD_MCP_RECEIPTS_DIR", str(tmp_path))


async def apply(c, map_name, moves):
    tool = navigator_moves.move_navigator_items
    preview = await tool(c, map_name, moves, 19723)
    return preview, await tool(c, map_name, moves, 19723, False, preview["confirmation_token"])


async def test_view_moved_into_a_folder():
    fake = FakeArchicad(19723)
    async with ArchicadClient(transport=fake_transport(fake)) as c:
        preview, result = await apply(
            c, "view_map", [{"item": "door schedule", "folder": "Architecture"}]
        )
        rows = {r["guid"]: r for r in await navigator._view_tree(c, 19723, "PublicViewMap")}
    assert preview["items"][0]["from_name"] == "Views"
    request = next(r for r in fake.tapir_requests if r["command"] == "MoveNavigatorItem")
    assert request["parameters"] == {
        "navigatorItemIdToMove": {"guid": SCHEDULE},
        "parentNavigatorItemId": {"guid": ARCHITECTURE},
    }
    assert result["status"] == "verified"
    assert rows[SCHEDULE]["parent_guid"] == ARCHITECTURE


async def test_layout_moved_into_a_subset():
    fake = FakeArchicad(19723)
    async with ArchicadClient(transport=fake_transport(fake)) as c:
        token = (await layout_book.create_layout_subsets(c, [{"name": "Executivo"}], 19723))[
            "confirmation_token"
        ]
        await layout_book.create_layout_subsets(c, [{"name": "Executivo"}], 19723, False, token)
        _, result = await apply(c, "layout_book", [{"item": LAYOUT, "folder": "Executivo"}])
    assert result["status"] == "verified"


async def test_ignored_move_is_caught():
    fake = FakeArchicad(19723, navigator_move_ignored=True)
    async with ArchicadClient(transport=fake_transport(fake)) as c:
        _, result = await apply(c, "view_map", [{"item": SCHEDULE, "folder": ARCHITECTURE}])
    assert result["items"][0]["mismatches"] == ["folder"]


async def test_preview_refusals():
    async with ArchicadClient(transport=fake_transport(FakeArchicad(19723))) as c:
        tool = navigator_moves.move_navigator_items
        with pytest.raises(ValueError, match="already in"):
            await tool(c, "view_map", [{"item": "Ground floor", "folder": "Architecture"}], 19723)
        with pytest.raises(ValueError, match="inside itself"):
            await tool(c, "view_map", [{"item": "Architecture", "folder": "Architecture"}], 19723)
        with pytest.raises(ValueError, match="folder 'Views' does not exist"):
            await tool(c, "view_map", [{"item": "Door schedule", "folder": "Views"}], 19723)
        with pytest.raises(ValueError, match="item 'A3 Paisagem' does not exist"):
            await tool(c, "layout_book", [{"item": "A3 Paisagem", "folder": "Masters"}], 19723)
    with pytest.raises(ValidationError):
        navigator_moves.MoveRequest.model_validate({"map": "project_map", "moves": []})


async def test_move_subset_to_layout_book_root_preserves_descendant_ids_and_order():
    fake = FakeArchicad(19723)
    async with ArchicadClient(transport=fake_transport(fake)) as c:
        for subset in (
            {"name": "Outer"},
            {"name": "Inner", "parent": "Outer"},
            {"name": "First", "parent": "Inner"},
            {"name": "Second", "parent": "Inner"},
        ):
            preview = await layout_book.create_layout_subsets(c, [subset], 19723)
            await layout_book.create_layout_subsets(
                c, [subset], 19723, False, preview["confirmation_token"]
            )
        await apply(c, "layout_book", [{"item": LAYOUT, "folder": "Inner"}])
        tree = await navigator._view_tree(c, 19723, "LayoutBook")
        by_name = {row["name"]: row["guid"] for row in tree}
        preview, result = await apply(
            c, "layout_book", [{"item": by_name["Inner"], "folder": None}]
        )
    assert result["status"] == "verified"
    assert preview["items"][0]["parameters"]["parentNavigatorItemId"] == {"guid": tree[0]["guid"]}
    moved = result["items"][0]
    assert moved["after"]["guid"] == by_name["Inner"]
    assert moved["subtree_before"] == moved["subtree_after"]
    assert [row["guid"] for row in moved["subtree_after"]] == [
        by_name["Inner"],
        LAYOUT,
        by_name["First"],
        by_name["Second"],
    ]


async def test_native_layout_numbering_readback_and_automatic_mode():
    # Tapir 1.7.0 DocumentCreationCommands.cpp response shapes, simulated only.
    class NumberingFixture(FakeArchicad):
        settings = {"customLayoutNumbering": False, "customLayoutNumber": ""}

        def _tapir(self, params):
            name = params["addOnCommandId"]["commandName"]
            args = params.get("addOnCommandParameters", {})
            if name == "GetLayoutSettings":
                assert args["layoutDatabaseIds"] == [{"navigatorItemId": {"guid": LAYOUT}}]
                return ok({"addOnCommandResponse": {"layoutSettings": [dict(self.settings)]}})
            if name == "SetLayoutSettings":
                (change,) = args["layoutsData"]
                assert change["layoutNavigatorItemId"] == {"guid": LAYOUT}
                self.tapir_calls.append(name)
                self.settings.update({k: v for k, v in change.items() if k in self.settings})
                return ok({"addOnCommandResponse": {"executionResults": [{"success": True}]}})
            return super()._tapir(params)

    fake = NumberingFixture(19723)
    tool = layout_book.set_layout_numbering
    async with ArchicadClient(transport=fake_transport(fake)) as c:
        for change in (
            {"mode": "custom", "custom_id": "A-42"},
            {"mode": "automatic"},
        ):
            inputs = [{"layout_guid": LAYOUT, **change}]
            writes = fake.tapir_calls.count("SetLayoutSettings")
            preview = await tool(c, inputs, 19723)
            assert fake.tapir_calls.count("SetLayoutSettings") == writes
            receipt = await tool(c, inputs, 19723, False, preview["confirmation_token"])
            assert receipt["status"] == "verified"
        writes = fake.tapir_calls.count("SetLayoutSettings")
        preview = await tool(c, inputs, 19723)
        assert preview["items"][0]["status"] == "unchanged"
        receipt = await tool(c, inputs, 19723, False, preview["confirmation_token"])
        assert receipt["status"] == "verified"
        assert fake.tapir_calls.count("SetLayoutSettings") == writes
    assert fake.settings == {"customLayoutNumbering": False, "customLayoutNumber": "A-42"}
