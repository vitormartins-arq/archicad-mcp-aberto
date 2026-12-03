"""Synthetic Layout Book and Publisher through the simulated Archicad transport."""

from copy import deepcopy
from pathlib import Path
from uuid import UUID

import pytest

from archicad_mcp_aberto.connection import ArchicadClient
from archicad_mcp_aberto.tools import layout_deletion, model_tasks
from tests.unit.fake_archicad import FakeArchicad, fake_transport, ok
from tests.unit.test_model_tasks import native_task  # noqa: F401

pytestmark = pytest.mark.anyio
ROOT, SUBSET, REMOVE, KEEP, SET, REMOVE_LINK, KEEP_LINK, WALL, DRAWING = [
    str(UUID(int=i)) for i in range(1, 10)
]


def node(guid, kind, children=(), source=None):
    row = {
        "navigatorItemId": {"guid": guid},
        "name": guid[-1:],
        "type": kind,
        "children": [{"navigatorItem": child} for child in children],
    }
    if source is not None:
        row["sourceNavigatorItemId"] = {"guid": source}
    return row


class SyntheticBook(FakeArchicad):
    def __init__(self, retains_links):
        super().__init__(19723, elements={WALL: "Wall"})
        self.book = node(
            ROOT,
            "Root",
            [
                node(
                    SUBSET,
                    "SubSetItem",
                    [
                        node(REMOVE, "LayoutItem", [node(DRAWING, "DrawingItem")]),
                        node(KEEP, "LayoutItem"),
                    ],
                )
            ],
        )
        self.publisher = node(
            SET,
            "Root",
            [
                node(REMOVE_LINK, "LayoutItem", source=REMOVE),
                node(KEEP_LINK, "LayoutItem", source=KEEP),
            ],
        )
        self.retains_links = retains_links
        self.deletes = 0

    def handle(self, body):
        if body["command"] == "API.IsAddOnCommandAvailable":
            return ok({"isAvailable": True})
        return super().handle(body)

    def _tapir(self, params):
        name = params["addOnCommandId"]["commandName"]
        args = params.get("addOnCommandParameters", {})
        if name == "GetNavigatorItemTree":
            if args["navigatorMapId"] == "PublisherSets":
                assert args["publisherSetName"] == "PDF"
                tree = self.publisher
            else:
                assert args["navigatorMapId"] == "LayoutBook"
                tree = self.book
            return ok({"addOnCommandResponse": {"navigatorItemTree": deepcopy(tree)}})
        if name == "DeleteNavigatorItems":
            assert args == {"navigatorItemIds": [{"navigatorItemId": {"guid": REMOVE}}]}
            self.deletes += 1
            self.book["children"][0]["navigatorItem"]["children"].pop(0)
            if not self.retains_links:
                self.publisher["children"].pop(0)
            return ok({"addOnCommandResponse": {"executionResults": [{"success": True}]}})
        return super()._tapir(params)


@pytest.mark.parametrize("retains_links", [False, True])
async def test_guarded_delete_with_checkpoint_and_publisher_readback(
    native_task,  # noqa: F811
    monkeypatch,
    retains_links,
):
    original = native_task["addon"]

    async def addon(client, port, command, parameters=None, timeout=None):
        if command == "GetPublisherSets":
            return {"sets": [{"name": "PDF", "rootGuid": SET}]}
        return await original(client, port, command, parameters, timeout)

    monkeypatch.setattr(model_tasks.grids, "_addon", addon)
    fake = SyntheticBook(retains_links)
    tool = layout_deletion.delete_layouts
    async with ArchicadClient(transport=fake_transport(fake)) as c:
        preview = await tool(c, [REMOVE], 19723, expected_subset_guid=SUBSET)
        assert preview["items"][0]["publisher_links"][0]["guid"] == REMOVE_LINK
        assert preview["items"][0]["owned_drawings"][0]["guid"] == DRAWING
        assert fake.deletes == 0 and native_task["saves"] == 0
        with pytest.raises(ValueError, match="task_token"):
            await tool(c, [REMOVE], 19723, False, preview["confirmation_token"])

        backup = await model_tasks.begin_model_task(c, 19723)
        backup = await model_tasks.begin_model_task(c, 19723, False, backup["confirmation_token"])
        assert backup["status"] == "verified"
        assert Path(backup["items"][0]["backup"]["path"]).read_bytes() == b"UNSAVED_BEFORE_TASK"
        preview = await tool(c, [REMOVE], 19723, expected_subset_guid=SUBSET)
        result = await tool(
            c, [REMOVE], 19723, False, preview["confirmation_token"], backup["task_token"], SUBSET
        )
        assert result["verification"] == {"layout_book": True, "publisher": not retains_links}
        assert result["status"] == ("needs_review" if retains_links else "verified")
        with pytest.raises(ValueError, match="consumed"):
            await tool(
                c,
                [REMOVE],
                19723,
                False,
                preview["confirmation_token"],
                backup["task_token"],
                SUBSET,
            )
    assert fake.deletes == 1
    assert fake.elements == {WALL: "Wall"}
    assert fake.book["children"][0]["navigatorItem"]["children"] == [
        {"navigatorItem": node(KEEP, "LayoutItem")}
    ]
    assert fake.publisher["children"][-1]["navigatorItem"] == node(
        KEEP_LINK, "LayoutItem", source=KEEP
    )
    assert native_task["saves"] == 1
