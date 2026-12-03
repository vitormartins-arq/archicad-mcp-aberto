"""Layout Book subsets (Tapir 1.7.0 CreateLayoutSubset).

create_layout_subsets adds subsets (the folders of the Layout Book) at the top of the
book or inside an existing subset, with an optional own ID prefix and numbering style;
the rest comes from Archicad's subset defaults. A name already used by a subset under
the same parent is refused. The read-back finds each new subset in the Layout Book tree
under its parent. Never saves.
"""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from archicad_mcp_aberto.connection import ArchicadClient, ArchicadError, TapirError
from archicad_mcp_aberto.tools import documents, navigator, solids, write

MAX_SUBSETS = 20
Text = Annotated[str, Field(min_length=1, max_length=255)]


class SubsetCreate(write.InputModel):
    name: Text
    parent: Text | None = None  # an existing subset by name or GUID; None for the top
    prefix: Annotated[str, Field(max_length=255)] | None = None
    numbering: Literal["abc", "ABC", "1", "01", "001", "0001", "noID"] | None = None

    @field_validator("name", "parent")
    @classmethod
    def trimmed(cls, value: str | None) -> str | None:
        return value if value is None else documents._trimmed(value)


async def _plan(client, subsets, port, operation):
    port, target, _ = await write._context(client, port)
    tree = await documents._tree(client, port, "LayoutBook")
    nodes = await navigator._view_tree(client, port, "LayoutBook")
    root = next((r for r in nodes if r["depth"] == 0), None)
    if root is None:
        raise ValueError("The Layout Book has no root item.")
    children: dict[str, set[str]] = {}
    for row in nodes:
        if row["type"] == "SubSetItem" and row["parent_guid"]:
            children.setdefault(row["parent_guid"], set()).add(row["name"].casefold())
    seen = set()
    items = []
    for index, subset in enumerate(subsets):
        label = f"Subset {index}"
        if subset.parent is None:
            parent_guid, parent_name = root["guid"], root["name"]
        else:
            parent = documents.subset_row(tree, subset.parent, label)
            parent_guid, parent_name = parent["navigator_guid"], parent["name"]
        key = (parent_guid, subset.name.casefold())
        if subset.name.casefold() in children.get(parent_guid, set()):
            raise ValueError(f"{label}: {parent_name!r} already has a subset {subset.name!r}.")
        if key in seen:
            raise ValueError(f"{label}: {subset.name!r} appears twice under {parent_name!r}.")
        seen.add(key)
        parameters: dict = {"name": subset.name}
        if subset.parent is not None:
            parameters["parentNavigatorItemId"] = {"guid": parent_guid}
        if subset.prefix is not None:
            parameters["ownPrefix"] = subset.prefix
        if subset.numbering is not None:
            parameters["numberingStyle"] = subset.numbering
        items.append(
            {
                "index": index,
                "status": "ready",
                "name": subset.name,
                "parent_name": parent_name,
                "parent_guid": parent_guid,
                "parameters": parameters,
            }
        )
    return {"operation": operation, "target": target, "items": items}


async def _dispatch(client, receipt):
    items, port = receipt["items"], receipt["target"]["port"]
    timeout = receipt["write_timeout_seconds"]
    try:
        raw = await client.tapir(
            port,
            "CreateLayoutSubset",
            {"subsetsData": [i["parameters"] for i in items]},
            timeout=timeout,
        )
    except (TapirError, ArchicadError) as exc:
        for item in items:
            item.update(status="unknown", error=str(exc))
        receipt["warning"] = "Outcome is unknown. Inspect Archicad; do not retry this plan."
        return
    receipt["raw_response"] = raw
    rows = raw.get("navigatorItems")
    if not isinstance(rows, list) or len(rows) != len(items):
        for item in items:
            item.update(status="unknown", error="Unexpected response cardinality.")
        return
    created = []
    for item, row in zip(items, rows, strict=True):
        item["write_response"] = row
        guid = documents._guid(row.get("navigatorItemId")) if isinstance(row, dict) else None
        if guid:
            item.update(status="unverified", navigator_guid=guid)
            created.append(item)
        elif isinstance(row, dict) and "error" in row:
            # Tapir also reports a subset it made but could not find again as an error.
            item.update(status="unknown", error=row["error"])
        else:
            item.update(status="unknown", error="Missing ID or error; inspect Archicad.")
    if not created:
        return
    try:
        nodes = {
            r["guid"]: r for r in await navigator._view_tree(client, port, "LayoutBook", timeout)
        }
    except (ArchicadError, ValueError) as exc:
        receipt["verification_error"] = str(exc)
        return
    for item in created:
        row = nodes.get(item["navigator_guid"])
        item["after"] = row
        problems = ["missing"] if row is None else [
            label for label, ok in (
                ("type", row["type"] == "SubSetItem"),
                ("name", row["name"] == item["name"]),
                ("parent", row["parent_guid"] == item["parent_guid"]),
            ) if not ok
        ]  # fmt: skip
        item["status"] = "verification_failed" if problems else "verified"
        if problems:
            item["mismatches"] = problems


async def create_layout_subsets(
    client: ArchicadClient,
    subsets: list[dict | SubsetCreate],
    port: int | None = None,
    dry_run: bool = True,
    confirmation_token: str | None = None,
) -> dict:
    """Preview/apply up to 20 Layout Book subsets (name, parent subset, prefix,
    numbering)."""
    if not 1 <= len(subsets) <= MAX_SUBSETS:
        raise ValueError(f"Pass between 1 and {MAX_SUBSETS} subsets.")
    validated = [
        s if isinstance(s, SubsetCreate) else SubsetCreate.model_validate(s) for s in subsets
    ]
    return await write._write(
        client,
        validated,
        port,
        dry_run,
        confirmation_token,
        "create_layout_subsets",
        planner_override=_plan,
        dispatcher_override=_dispatch,
    )


class LayoutNumberingChange(write.InputModel):
    layout_guid: str
    mode: Literal["automatic", "custom"]
    custom_id: Text | None = None

    @field_validator("layout_guid")
    @classmethod
    def canonical_guid(cls, value: str) -> str:
        return str(UUID(value)).upper()

    @model_validator(mode="after")
    def check_mode(self):
        if self.mode == "custom":
            if self.custom_id is None or not self.custom_id.strip():
                raise ValueError("Custom numbering needs a nonblank custom_id.")
        elif self.custom_id is not None:
            raise ValueError("Automatic numbering uses the existing Layout Book settings.")
        return self


async def _numbering_settings(client, port, guids, timeout=None):
    result = await client.tapir(
        port,
        "GetLayoutSettings",
        {"layoutDatabaseIds": [{"navigatorItemId": {"guid": guid}} for guid in guids]},
        timeout=timeout,
    )
    rows = result.get("layoutSettings")
    if not isinstance(rows, list) or len(rows) != len(guids):
        raise ValueError("Unexpected GetLayoutSettings response.")
    return rows


async def _numbering_plan(client, changes, port, operation):
    port, target, _ = await write._context(client, port)
    guids = [change.layout_guid for change in changes]
    if len(guids) != len(set(guids)):
        raise ValueError("Each layout may be changed only once.")
    layouts = {
        row["guid"]: row
        for row in await navigator._view_tree(client, port, "LayoutBook")
        if row["type"] == "LayoutItem"
    }
    if missing := set(guids) - layouts.keys():
        raise ValueError(f"Unknown or non-layout Navigator GUIDs: {sorted(missing)}.")
    settings = await _numbering_settings(client, port, guids)
    items = []
    for guid, change, current in zip(guids, changes, settings, strict=True):
        if not isinstance(current, dict) or (
            not isinstance(current.get("customLayoutNumbering"), bool)
            or not isinstance(current.get("customLayoutNumber"), str)
        ):
            raise ValueError(f"Cannot read native layout numbering for {guid}.")
        requested = {"customLayoutNumbering": change.mode == "custom"}
        if change.custom_id is not None:
            requested["customLayoutNumber"] = change.custom_id
        before = {key: current[key] for key in ("customLayoutNumbering", "customLayoutNumber")}
        items.append(
            {
                "name": layouts[guid]["name"],
                "layout_guid": guid,
                "before": before,
                "requested": requested,
                "status": "unchanged" if requested.items() <= before.items() else "ready",
            }
        )
    return {"operation": operation, "target": target, "items": items}


async def _numbering_dispatch(client, receipt):
    items = []
    for item in receipt["items"]:
        if item["status"] == "unchanged":
            item.update(status="verified", after=item["before"], changed=False)
        else:
            items.append(item)
    if not items:
        return
    port, timeout = receipt["target"]["port"], receipt["write_timeout_seconds"]
    payload = [
        {"layoutNavigatorItemId": {"guid": item["layout_guid"]}, **item["requested"]}
        for item in items
    ]
    result = await solids._results(
        client, port, "SetLayoutSettings", {"layoutsData": payload}, timeout
    )
    results = result.get("executionResults") if isinstance(result, dict) else None
    if isinstance(result, dict) and result.get("success") is False:
        for item in items:
            item.update(status="failed", error=result["error"])
        return
    if (
        not isinstance(results, list)
        or len(results) != len(items)
        or any(
            not isinstance(row, dict) or not isinstance(row.get("success"), bool) for row in results
        )
    ):
        for item in items:
            item.update(status="unknown", error=result)
        receipt["warning"] = "Outcome is unknown. Read the layouts before making further changes."
        return
    for item, row in zip(items, results, strict=True):
        item.update(status="unverified" if row["success"] else "failed", write_response=row)
    applied = [item for item in items if item["status"] == "unverified"]
    if not applied:
        return
    try:
        readback = await _numbering_settings(
            client, port, [item["layout_guid"] for item in applied], timeout
        )
    except (ArchicadError, ValueError) as exc:
        receipt["verification_error"] = str(exc)
        return
    for item, row in zip(applied, readback, strict=True):
        item["after"] = row
        if not isinstance(row, dict) or "error" in row:
            continue
        item["mismatches"] = [
            key
            for key, value in item["requested"].items()
            if type(row.get(key)) is not type(value) or row.get(key) != value
        ]
        item["status"] = "verification_failed" if item["mismatches"] else "verified"


async def set_layout_numbering(
    client: ArchicadClient,
    changes: list[dict | LayoutNumberingChange],
    port: int | None = None,
    dry_run: bool = True,
    confirmation_token: str | None = None,
) -> dict:
    """Preview/apply native custom IDs or automatic numbering on existing layouts."""
    if not 1 <= len(changes) <= MAX_SUBSETS:
        raise ValueError(f"Pass between 1 and {MAX_SUBSETS} layout changes.")
    validated = [LayoutNumberingChange.model_validate(change) for change in changes]
    return await write._write(
        client,
        validated,
        port,
        dry_run,
        confirmation_token,
        "set_layout_numbering",
        planner_override=_numbering_plan,
        dispatcher_override=_numbering_dispatch,
        completion_note="No project was saved. Review numbering in the receipt.",
    )
