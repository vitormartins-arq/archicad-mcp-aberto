"""Create and edit curtain walls using verified native commands."""

import math
from copy import deepcopy
from typing import Annotated

from pydantic import Field, model_validator

from archicad_mcp_aberto.connection import ArchicadError
from archicad_mcp_aberto.tools import edit, modify, read, selection, write


class CurtainWallCreate(write._Favored):
    start: write.Point
    end: write.Point
    floor_index: int
    base_level: float
    height: write.Positive
    columns: Annotated[list[write.Positive], Field(min_length=1, max_length=20)]
    return_end: write.Point | None = None
    single_panel_class: Annotated[int, Field(ge=1)] | None = None
    expected_panel_class: Annotated[str, Field(min_length=1)] | None = None


async def _plan(client, entries, port, operation):
    port, target, floors = await write._context(client, port)
    exact = await write._favorite_names(client, port, "CurtainWall", entries)
    items = []
    for index, entry in enumerate(entries):
        if entry.floor_index not in floors or entry.favorite is None:
            raise ValueError("An existing story and Curtain Wall favorite are required.")
        dx, dy = entry.end.x - entry.start.x, entry.end.y - entry.start.y
        distance = math.hypot(dx, dy)
        coordinates = [entry.start.model_dump(), entry.end.model_dump()]
        if entry.return_end is not None:
            rx, ry = entry.return_end.x - entry.end.x, entry.return_end.y - entry.end.y
            length = math.hypot(rx, ry)
            if not length or abs(dx * rx + dy * ry) > 1e-8 * distance * length:
                raise ValueError("The return must form a 90-degree corner.")
            coordinates.append(entry.return_end.model_dump())
        if abs(distance - sum(entry.columns)) > 1e-6:
            raise ValueError("Column widths must sum to the front segment length.")
        parameters = {
            "favoriteName": exact[entry.favorite],
            "coordinates": coordinates,
            "floorIndex": entry.floor_index,
            "zCoordinate": entry.base_level,
            "height": entry.height,
            "primaryPattern": {"sizes": entry.columns, "logic": "FixedSizes"},
            "secondaryPattern": {"sizes": [entry.height], "logic": "FixedSizes"},
        }
        item = {"index": index, "status": "ready", "parameters": parameters}
        if entry.single_panel_class is not None:
            if (
                len(entry.columns) != 1
                or entry.return_end is not None
                or not entry.expected_panel_class
            ):
                raise ValueError(
                    "A single panel class requires a straight one-column wall and a class name."
                )
            parameters["cells"] = [
                {"columnIndex": 0, "rowIndex": 0, "panelClassIndex": entry.single_panel_class}
            ]
            item["expected_panel_class"] = entry.expected_panel_class
        elif entry.expected_panel_class is not None:
            raise ValueError("Supply the panel class index with its expected name.")
        items.append(item)
    return {"operation": operation, "target": target, "items": items}


def _mismatches(item, row):
    p = item["parameters"]
    expected = {
        "type": "CurtainWall",
        "floorIndex": p["floorIndex"],
        "details": {
            "height": p["height"],
            "zCoordinate": p["zCoordinate"],
            "referenceLine": p["coordinates"],
            "primaryPattern": p["primaryPattern"],
            "secondaryPattern": p["secondaryPattern"],
        },
    }
    differences = write._mismatches(expected, row)
    if "cells" in p:
        details = row.get("details", {})
        cells = details.get("cells", [])
        index = p["cells"][0]["panelClassIndex"]
        if len(cells) != 1 or cells[0].get("panelClassIndex") != index:
            differences.append("details.cells")
        if not any(
            c.get("classIndex") == index and c.get("className") == item["expected_panel_class"]
            for c in details.get("panelClasses", [])
        ):
            differences.append("details.panelClasses")
    return differences


async def _dispatch(client, receipt):
    await write._dispatch(client, receipt, _mismatches)


async def create_curtain_walls(client, walls, port=None, dry_run=True, confirmation_token=None):
    if not 1 <= len(walls) <= 20:
        raise ValueError("Pass between 1 and 20 curtain walls.")
    return await write._write(
        client,
        walls,
        port,
        dry_run,
        confirmation_token,
        "create_curtain_walls",
        planner_override=_plan,
        dispatcher_override=_dispatch,
    )


class PanelEdit(modify._Edit):
    owner_guid: str
    panel_class: Annotated[str, Field(min_length=1)]


class FrameContour(write.InputModel):
    a1: Annotated[float, Field(ge=0)]
    a2: Annotated[float, Field(ge=0)]
    b1: Annotated[float, Field(ge=0)]
    b2: Annotated[float, Field(ge=0)]

    @model_validator(mode="after")
    def ordered(self):
        if self.a1 + self.a2 <= 0 or self.b1 + self.b2 <= 0:
            raise ValueError("Frame contour must have positive width and depth.")
        return self


class FrameEdit(modify._Edit):
    owner_guid: str
    contour: FrameContour
    expect_custom_frame: bool = False


async def _children(client, port, owner_guid, key):
    rows = (
        await client.tapir(
            port,
            "GetSubelementsOfHierarchicalElements",
            {"elements": read.element_ids([owner_guid])},
        )
    ).get("subelements")
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0].get(key), list):
        raise ValueError("Cannot verify curtain wall component membership.")
    return {row["elementId"]["guid"].upper() for row in rows[0][key]}


async def _component_plan(client, entries, port, operation):
    entry = entries[0]
    owner_guid = modify._Edit.canonical_guid(entry.owner_guid)
    port, target, (owner,) = await edit._editable(client, [owner_guid], port)
    if owner["type"] != "CurtainWall":
        raise ValueError("Owner must be a curtain wall.")
    panel = operation == "modify_curtain_wall_panels"
    key = "cWallPanels" if panel else "cWallFrames"
    if entry.guid not in await _children(client, port, owner_guid, key):
        raise ValueError("Component does not belong to the specified curtain wall.")
    response = await client.tapir(
        port,
        "GetDetailsOfElements",
        {"elements": read.element_ids([entry.guid]), "fields": write.DETAIL_FIELDS},
    )
    (before,) = response["detailsOfElements"]
    if before.get("type") != ("CurtainWallPanel" if panel else "CurtainWallFrame"):
        raise ValueError("Cannot read the requested curtain wall component.")
    if panel:
        classes = [
            c
            for c in owner["details"].get("panelClasses", [])
            if c.get("className") == entry.panel_class
        ]
        if len(classes) != 1 or classes[0]["classIndex"] < 1:
            raise ValueError("Select a unique existing panel class by its exact name.")
        expected = {"className": entry.panel_class, "classIndex": classes[0]["classIndex"]}
        parameters = {"panelId": {"guid": entry.guid}, "classIndex": expected["classIndex"]}
    else:
        expected = {**before["details"], "frameContour": entry.contour.model_dump()}
        if entry.expect_custom_frame:
            expected.update(className="", classIndex=-1, type="Custom")
        parameters = {"frameId": {"guid": entry.guid}, "frameContour": expected["frameContour"]}
    item = {
        "index": 0,
        "status": "ready",
        "element_guid": entry.guid,
        "owner_guid": owner_guid,
        "owner_before": owner,
        "children_key": key,
        "before": before,
        "expected": expected,
        "parameters": parameters,
    }
    return {"operation": operation, "target": target, "items": [item]}


async def _verify_component(client, receipt, items):
    (item,) = items
    port = receipt["target"]["port"]
    response = await client.tapir(
        port,
        "GetDetailsOfElements",
        {
            "elements": read.element_ids([item["element_guid"], item["owner_guid"]]),
            "fields": write.DETAIL_FIELDS,
        },
    )
    after, owner_after = response["detailsOfElements"]
    differences = write._mismatches(
        {"type": item["before"]["type"], "details": item["expected"]},
        after,
    )
    differences += write._mismatches(item["owner_before"], owner_after, "owner")
    if item["element_guid"] not in await _children(
        client, port, item["owner_guid"], item["children_key"]
    ):
        differences.append("owner.membership")
    item.update(after=after, status="verification_failed" if differences else "verified")
    if differences:
        item["mismatches"] = differences


async def _component_dispatch(client, receipt):
    panel = receipt["operation"] == "modify_curtain_wall_panels"
    await edit._execute(
        client,
        receipt,
        "ModifyCurtainWallPanels" if panel else "ModifyCurtainWallFrames",
        "panelsWithDetails" if panel else "framesWithDetails",
        _verify_component,
    )


async def modify_component(client, entry, port, dry_run, confirmation_token):
    operation = (
        "modify_curtain_wall_panels"
        if isinstance(entry, PanelEdit)
        else "modify_curtain_wall_frames"
    )
    return await write._write(
        client,
        [entry],
        port,
        dry_run,
        confirmation_token,
        operation,
        planner_override=_component_plan,
        dispatcher_override=_component_dispatch,
    )


CLASS_COMMAND = "CopyCurtainWallPanelClassMaterials"
SURFACE_FIELDS = ("outerSurfaceId", "innerSurfaceId", "edgeSurfaceId")


class ClassMaterialsCopy(modify._Edit):
    source_guid: str
    target_class: Annotated[str, Field(min_length=1)]
    source_class: Annotated[str, Field(min_length=1)]
    closed_beta: bool = False


def _panel_class(wall, name):
    if wall.get("type") != "CurtainWall" or wall.get("hotlinkId"):
        raise ValueError("Both GUIDs must identify local curtain walls.")
    rows = [c for c in wall["details"].get("panelClasses", []) if c.get("className") == name]
    if len(rows) != 1 or rows[0]["classIndex"] < 1:
        raise ValueError("Specify an exact, unique existing panel class.")
    return rows[0]


async def _materials_plan(client, entries, port, operation):
    (entry,) = entries
    source_guid = modify._Edit.canonical_guid(entry.source_guid)
    if entry.guid == source_guid:
        raise ValueError("Use two distinct curtain walls.")
    port, target, (before,) = await edit._editable(client, [entry.guid], port)
    namespace = "LABToolsBetaMCP" if entry.closed_beta else "ArchicadMcpAberto"
    ability = await client.command(
        port,
        "IsAddOnCommandAvailable",
        {"addOnCommandId": {"commandNamespace": namespace, "commandName": CLASS_COMMAND}},
    )
    if ability.get("available") is not True:
        raise ValueError("The loaded companion does not have the curtain wall class pilot.")
    response = await client.tapir(
        port,
        "GetDetailsOfElements",
        {"elements": read.element_ids([source_guid]), "fields": write.DETAIL_FIELDS},
    )
    (source,) = response["detailsOfElements"]
    donor = _panel_class(source, entry.source_class)
    if any(not isinstance(donor.get(key), dict) for key in SURFACE_FIELDS):
        raise ValueError("The source class must report explicit surface overrides on all faces.")
    expected = deepcopy(before)
    recipient = _panel_class(expected, entry.target_class)
    recipient.update({key: donor[key] for key in SURFACE_FIELDS})
    item = {
        "index": 0,
        "status": "ready",
        "element_guid": entry.guid,
        "before": before,
        "source_before": source,
        "expected": expected,
        "groups_before": await selection._groups_of(client, port, [entry.guid]),
        "namespace": namespace,
        "parameters": {
            "targetGuid": entry.guid,
            "sourceGuid": source_guid,
            "targetClass": recipient["classIndex"],
            "sourceClass": donor["classIndex"],
        },
    }
    return {"operation": operation, "target": target, "items": [item]}


async def _materials_dispatch(client, receipt):
    (item,) = receipt["items"]
    port = receipt["target"]["port"]
    timeout = receipt["write_timeout_seconds"]
    try:
        result = await client.own_addon(
            port, CLASS_COMMAND, item["parameters"], timeout=timeout, namespace=item["namespace"]
        )
    except ArchicadError as exc:
        item.update(status="unknown", error=str(exc))
        receipt["warning"] = "Inspect the curtain wall before attempting another edit."
        return
    item.update(status="unverified", write_response=result)
    if result.get("verified") is not True:
        return
    try:
        response = await client.tapir(
            port,
            "GetDetailsOfElements",
            {"elements": read.element_ids([item["element_guid"]]), "fields": write.DETAIL_FIELDS},
            timeout=timeout,
        )
        (after,) = response["detailsOfElements"]
        groups = await selection._groups_of(client, port, [item["element_guid"]], timeout)
        differences = write._mismatches(item["expected"], after)
        if groups != item["groups_before"]:
            differences.append("group membership")
    except (ArchicadError, ValueError, KeyError, TypeError) as exc:
        receipt["verification_error"] = str(exc)
        return
    item.update(after=after, status="verification_failed" if differences else "verified")
    if differences:
        item["mismatches"] = differences


async def copy_class_materials(client, entry, port, dry_run, confirmation_token):
    return await write._write(
        client,
        [entry],
        port,
        dry_run,
        confirmation_token,
        "copy_curtain_wall_panel_class_materials",
        planner_override=_materials_plan,
        dispatcher_override=_materials_dispatch,
    )
