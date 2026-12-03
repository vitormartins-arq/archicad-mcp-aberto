"""Guarded deletion of ordinary layouts and verification of their Publisher links."""

from pathlib import Path
from uuid import UUID

from archicad_mcp_aberto.connection import ArchicadError, resolve_port
from archicad_mcp_aberto.connection.client import TAPIR_NAMESPACE
from archicad_mcp_aberto.tools import model_tasks, navigator, project_save, publisher, write

OPERATION = "delete_layouts"
COMMAND = "DeleteNavigatorItems"
MAX_LAYOUTS = 20


def _guid(value):
    guid = UUID(value)
    if not guid.int:
        raise ValueError("Navigator GUID cannot be null.")
    return str(guid).upper()


async def _snapshot(client, port):
    book = await navigator._view_tree(client, port, "LayoutBook")
    sets = await publisher._sets(client, port)
    names = set()
    trees = {}
    for entry in sets:
        name = entry["name"]
        root = _guid(entry["rootGuid"])
        if not name or name in names or root in trees:
            raise ValueError("Publisher set names and root GUIDs must be unique.")
        names.add(name)
        rows = navigator._flatten(await publisher._tree(client, port, "PublisherSets", name))
        if rows[0]["guid"] != root or len({row["guid"] for row in rows}) != len(rows):
            raise ValueError(f"Cannot establish the identity of Publisher set {name!r}.")
        trees[root] = {"set": entry, "items": rows}
    return {"layout_book": book, "publisher": trees}


async def _plan(client, guids, port, operation, parent_guid):
    port = await resolve_port(client, port)
    before_context = await project_save._context(client, port)
    if before_context["untitled"] or before_context["teamwork"]:
        raise ValueError("Layout deletion needs a saved standalone PLN and a verified backup.")
    found = await client.command(
        port,
        "IsAddOnCommandAvailable",
        {"addOnCommandId": {"commandNamespace": TAPIR_NAMESPACE, "commandName": COMMAND}},
    )
    if found.get("isAvailable") is not True:
        raise ValueError("Tapir DeleteNavigatorItems is unavailable.")
    snapshot = await _snapshot(client, port)
    project = await project_save._context(client, port)
    if before_context != project:
        raise ValueError("Project changed during the inventory. Run a fresh preview.")
    by_guid = {row["guid"]: row for row in snapshot["layout_book"]}
    if parent_guid is not None and by_guid.get(parent_guid, {}).get("type") != "SubSetItem":
        raise ValueError("expected_subset_guid must identify an existing Layout Book subset.")
    children = {row["parent_guid"] for row in snapshot["layout_book"]}
    items = {}
    drawing_guids = set()
    for guid in guids:
        row = by_guid.get(guid)
        if row is None or row["type"] != "LayoutItem":
            raise ValueError(f"{guid} is not an ordinary layout.")
        drawings = [row for row in snapshot["layout_book"] if row["parent_guid"] == guid]
        if any(row["type"] != "DrawingItem" or row["guid"] in children for row in drawings):
            raise ValueError(f"Layout {guid} has unexpected Navigator descendants.")
        drawing_guids.update(row["guid"] for row in drawings)
        if parent_guid is not None and row["parent_guid"] != parent_guid:
            raise ValueError(f"{guid} is outside the expected subset.")
        items[guid] = {
            "layout": row,
            "owned_drawings": drawings,
            "publisher_links": [],
            "status": "ready",
        }
    for root, entry in snapshot["publisher"].items():
        folders = {row["parent_guid"] for row in entry["items"]}
        for row in entry["items"]:
            if row["depth"] == 0:
                continue
            source = row.get("source_guid")
            if source is None and row["guid"] not in folders and row["type"] != "FolderItem":
                raise ValueError(f"Publisher item {row['guid']} has no verified source GUID.")
            if row["type"] == "LayoutItem" and by_guid.get(source, {}).get("type") != "LayoutItem":
                raise ValueError(
                    f"Publisher layout {row['guid']} has no matching Layout Book source."
                )
            if source in drawing_guids:
                raise ValueError("A Publisher item links directly to an owned drawing.")
            if source in items:
                if row["guid"] in folders or row["type"] == "FolderItem":
                    raise ValueError("Publisher layout link is not a leaf. Inspect the set.")
                items[source]["publisher_links"].append({"set_guid": root, **row})
    return {
        "operation": operation,
        "target": {"port": port, "project": project},
        "items": list(items.values()),
        "snapshot": snapshot,
    }


def _expected(receipt):
    snapshot = receipt["snapshot"]
    targets = {item["layout"]["guid"] for item in receipt["items"]}
    targets.update(row["guid"] for item in receipt["items"] for row in item["owned_drawings"])
    links = {
        (link["set_guid"], link["guid"])
        for item in receipt["items"]
        for link in item["publisher_links"]
    }
    return {
        "layout_book": [row for row in snapshot["layout_book"] if row["guid"] not in targets],
        "publisher": {
            root: {
                **entry,
                "items": [row for row in entry["items"] if (root, row["guid"]) not in links],
            }
            for root, entry in snapshot["publisher"].items()
        },
    }


async def _dispatch(client, receipt, task_token):
    port, project = receipt["target"]["port"], receipt["target"]["project"]
    timeout = receipt["write_timeout_seconds"]
    items = receipt["items"]
    try:
        task = model_tasks._task(client, task_token, port)
        if model_tasks._identity(task["project"]) != model_tasks._identity(project):
            raise ValueError("Backup belongs to another project or session.")
        if project_save._fingerprint(Path(project["projectPath"])) != task["file"]:
            raise ValueError("Working PLN changed on disk after the checkpoint.")
        if project != await project_save._context(client, port):
            raise ValueError("Project changed before dispatch.")
    except (ArchicadError, ValueError, OSError) as exc:
        for item in items:
            item.update(status="failed", not_attempted=True, error=str(exc))
        return

    payload = {
        "navigatorItemIds": [
            {"navigatorItemId": {"guid": item["layout"]["guid"]}} for item in items
        ]
    }
    try:
        response = await client.tapir(port, COMMAND, payload, timeout=timeout)
        results = response.get("executionResults")
    except ArchicadError as exc:
        results = None
        receipt["dispatch_error"] = str(exc)
    complete = isinstance(results, list) and len(results) == len(items)
    for index, item in enumerate(items):
        row = results[index] if complete else None
        item["write_response"] = row
        item["status"] = (
            "unverified"
            if isinstance(row, dict) and row.get("success") is True
            else ("failed" if isinstance(row, dict) and row.get("success") is False else "unknown")
        )
    try:
        actual = await _snapshot(client, port)
        current = await project_save._context(client, port)
        if model_tasks._identity(current) != model_tasks._identity(project):
            raise ValueError("Project changed during verification.")
    except (ArchicadError, ValueError, KeyError, TypeError) as exc:
        receipt["verification_error"] = str(exc)
        return
    expected = _expected(receipt)
    receipt["verification"] = {key: actual[key] == expected[key] for key in expected}
    if not all(receipt["verification"].values()):
        receipt["snapshot_after"] = actual
    for item in items:
        if item["status"] == "unverified":
            item["status"] = (
                "verified" if all(receipt["verification"].values()) else "verification_failed"
            )


async def delete_layouts(
    client,
    layout_guids: list[str],
    port: int | None = None,
    dry_run: bool = True,
    confirmation_token: str | None = None,
    task_token: str | None = None,
    expected_subset_guid: str | None = None,
):
    """Delete only explicit ordinary layouts. Verify native Publisher link cleanup."""
    guids = [_guid(guid) for guid in layout_guids]
    if not 1 <= len(guids) <= MAX_LAYOUTS or len(set(guids)) != len(guids):
        raise ValueError(f"Pass between 1 and {MAX_LAYOUTS} distinct layout GUIDs.")
    parent = _guid(expected_subset_guid) if expected_subset_guid is not None else None
    if not dry_run and not task_token:
        raise ValueError("Apply requires a task_token from a verified begin_model_task.")

    async def plan(client, guids, port, operation):
        return await _plan(client, guids, port, operation, parent)

    async def dispatch(client, receipt):
        await _dispatch(client, receipt, task_token)

    return await write._write(
        client,
        guids,
        port,
        dry_run,
        confirmation_token,
        OPERATION,
        planner_override=plan,
        dispatcher_override=dispatch,
        completion_note="Inspect readback before saving. Never retry a dispatched deletion token.",
    )
