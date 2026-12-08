"""Elements cut in a section and vertical dimensions inside it, through our add-on (addon/).

Tapir's GetSectionElements only lists what a section database already holds, and it comes
back empty for sections that were never generated. Our add-on opens the database of a
section, elevation or interior elevation by its Project Map item, lists every generated
section element with its model parent and its hotspots in the view's own coordinates, and
creates associative linear dimensions there, with witness points on those section elements
(the Archicad 30 API Development Kit, Element_Test, "Do_CreateAssociativeDimensionsOnSection").

In a section view x runs along the cut and y is the height, so a vertical dimension has the
direction (0, 1) and sits at a horizontal station. A witness point names a model element
(slab, finish slab, wall, ceiling) and "top" or "bottom": the hotspot of that element's
section element at the highest or lowest y, the one nearest the station. The dimension stays
linked to the element, so it follows a change of slab thickness or wall height. Object
points may instead request at="hotspot" with an explicit positive hotspot ID from
GetSectionCutElements. Display
settings come from a Dimension favorite or the Dimension tool defaults. Never saves.
"""

from __future__ import annotations

import math
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from archicad_mcp_aberto.connection import AddOnError, ArchicadClient, ArchicadError, resolve_port
from archicad_mcp_aberto.tools import hotspot_dimensions, read, solids, write

MAX_DIMENSIONS = 50
MAX_PARENTS = 500
TOLERANCE = 0.001  # metres
NOT_GENERATED = (
    "The view has no section elements yet. Open it once in Archicad (open_navigator_item) or "
    "call again with rebuild=true."
)

_addon = hotspot_dimensions._addon


def _guid(value: str) -> str:
    return str(UUID(value)).upper()


def _hotspot(row: dict) -> dict:
    return {
        "x": row.get("x"),
        "y": row.get("y"),
        "in_index": row.get("inIndex"),
        "suppl_un_id": row.get("supplUnId"),
        "node_type": row.get("nodeType"),
        "sub_type": row.get("subType"),
        "neig_id": row.get("neigId"),
    }


def _range(hotspots: list[dict]) -> dict | None:
    points = [
        (h["x"], h["y"])
        for h in hotspots
        if isinstance(h.get("x"), int | float) and isinstance(h.get("y"), int | float)
    ]
    if not points:
        return None
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return {"x_min": min(xs), "x_max": max(xs), "y_min": min(ys), "y_max": max(ys)}


async def _cut(client, port, navigator_guid, parents=None, rebuild=False, timeout=None):
    parameters: dict = {"navigatorItemGuid": navigator_guid, "rebuild": rebuild}
    if parents:
        parameters["parentGuids"] = parents
    response = await _addon(client, port, "GetSectionCutElements", parameters, timeout)
    if not isinstance(response.get("elements"), list):
        raise ValueError("Unexpected GetSectionCutElements response.")
    return response


def _drawn(row: dict) -> dict | None:
    """Extent of what the section element draws (lines first, then polygons), in the view.

    Archicad returns no hotspots for section elements, so this is where a cut element sits.
    """
    box = row.get("lineExtent") or row.get("polygonExtent")
    if not isinstance(box, dict):
        return None
    try:
        return {
            k: float(box[a])
            for k, a in (("x_min", "xMin"), ("x_max", "xMax"), ("y_min", "yMin"), ("y_max", "yMax"))
        }
    except (KeyError, TypeError, ValueError):
        return None


def _group(rows: list[dict]) -> dict[str, dict]:
    """Section elements by model parent, each with its hotspots and their extent."""
    parents: dict[str, dict] = {}
    for row in rows:
        parent = _guid((row.get("parentId") or {}).get("guid", ""))
        hotspots = [_hotspot(h) for h in row.get("hotspots") or []]
        entry = parents.setdefault(
            parent, {"parent_guid": parent, "type": row.get("parentType"), "section_elements": []}
        )
        entry["section_elements"].append(
            {
                "guid": _guid((row.get("sectionElementId") or {}).get("guid", "")),
                "view_extent": _range(hotspots) or _drawn(row),
                "hotspots": hotspots,
            }
        )
    for entry in parents.values():
        extents = [s["view_extent"] for s in entry["section_elements"] if s["view_extent"]]
        entry["view_y_min"] = min((e["y_min"] for e in extents), default=None)
        entry["view_y_max"] = max((e["y_max"] for e in extents), default=None)
    return parents


async def _model_data(client, port, guids: list[str]) -> dict[str, dict]:
    """Story, layer and the 3D box (absolute Z) of each model parent."""
    out: dict[str, dict] = {g: {} for g in guids}
    step = read.MAX_ELEMENTS_PER_CALL  # GetDetailsOfElements takes at most 100 IDs
    for start in range(0, len(guids), step):
        chunk = guids[start : start + step]
        details = await client.tapir(
            port,
            "GetDetailsOfElements",
            {"elements": read.element_ids(chunk), "fields": write.DETAIL_FIELDS},
        )
        rows = details.get("detailsOfElements")
        if isinstance(rows, list) and len(rows) == len(chunk):
            for guid, row in zip(chunk, rows, strict=True):
                if isinstance(row, dict) and "error" not in row:
                    out[guid].update(
                        floor_index=row.get("floorIndex"), layer_index=row.get("layerIndex")
                    )
        boxes = await read.get_bounding_boxes(client, chunk, port, "3d")
        for row in boxes["boundingBoxes"]:
            if "box" in row:
                out[row["guid"]].update(z_min=row["box"]["zMin"], z_max=row["box"]["zMax"])
    return out


async def get_section_cut_elements(
    client: ArchicadClient,
    navigator_guid: str,
    port: int | None = None,
    parent_guids: list[str] | None = None,
    rebuild: bool = False,
    include_hotspots: bool = True,
) -> dict:
    """List what a section, elevation or interior elevation (its Project Map item GUID) cuts
    or shows, by model element: type, story, layer, absolute z_min/z_max from the 3D box, and
    the section elements with their hotspots and extent in the view (y is the height)."""
    navigator_guid = _guid(navigator_guid)
    parents = [_guid(g) for g in parent_guids or []]
    if len(parents) > MAX_PARENTS:
        raise ValueError(f"Pass at most {MAX_PARENTS} parent GUIDs.")
    port = await resolve_port(client, port)
    response = await _cut(client, port, navigator_guid, parents, rebuild)
    grouped = _group(response["elements"])
    model = await _model_data(client, port, list(grouped)) if grouped else {}
    elements = []
    for guid, entry in grouped.items():
        entry.update(model.get(guid, {}))
        if not include_hotspots:
            for section_element in entry["section_elements"]:
                section_element.pop("hotspots")
        elements.append(entry)
    elements.sort(key=lambda e: (str(e["type"]), -(e.get("z_max") or 0.0)))
    result = {
        "port": port,
        "navigator_guid": navigator_guid,
        "name": response.get("name"),
        "rebuilt": response.get("rebuilt", False),
        "section_element_count": response.get("sectionElementCount", 0),
        "truncated": response.get("truncated", False),
        "elements": elements,
    }
    if not response.get("sectionElementCount"):
        result["note"] = NOT_GENERATED
    return result


class SectionPoint(write.InputModel):
    element_guid: str
    at: Literal["top", "bottom", "hotspot"]
    hotspot_id: Annotated[int, Field(gt=0, le=4294967295)] | None = None
    hotspot_index: Annotated[int, Field(gt=0)] | None = None
    near_x: float | None = None

    @field_validator("element_guid")
    @classmethod
    def canonical(cls, value: str) -> str:
        return _guid(value)

    @model_validator(mode="after")
    def hotspot_selector(self) -> SectionPoint:
        has_selector = self.hotspot_id is not None or self.hotspot_index is not None
        if (self.at == "hotspot") != has_selector:
            raise ValueError("at='hotspot' requires a hotspot ID or index.")
        return self


class SectionDimension(write.InputModel):
    station_x: float
    fixed: bool = False
    points: Annotated[list[SectionPoint], Field(min_length=2, max_length=50)]

    @model_validator(mode="after")
    def sound(self) -> SectionDimension:
        if not math.isfinite(self.station_x):
            raise ValueError("station_x must be finite.")
        keys = [(p.element_guid, p.at, p.hotspot_id, p.hotspot_index) for p in self.points]
        if len(set(keys)) != len(keys):
            raise ValueError("A point is repeated.")
        return self


# Node codes that tie a witness point to the section element, so it survives a rebuild of
# the view. Without them Archicad stores the point by location and the dimension is
# static (checked live on AC30 3001, WG Formosa section 01, 18/11/2026). Same codes as the
# AC30 DevKit example Element_Test / Do_CreateAssociativeDimensionsOnSection.
HOTS_GENERALEDIT = 2100
HOTS_ZMIN = 16
HOTS_ZMAX = 32


def _node(hotspot: dict, at: str) -> dict | None:
    """Node fields for a hotspot, or None when the hotspot cannot hold an association."""
    node_type = hotspot.get("node_type") or 0
    if node_type == 2102:
        # Archicad's manually dimensioned wall corner in an interior elevation uses
        # a general-edit witness. The hotspot's wall node type/index is discarded on rebuild.
        return {
            "inIndex": 0,
            "nodeType": HOTS_GENERALEDIT,
            "nodeStatus": hotspot.get("sub_type") or 0,
        }
    if node_type:
        # Other typed hotspots already identify their native witness node.
        return {
            "inIndex": hotspot.get("in_index") or 0,
            "nodeType": node_type,
            "nodeStatus": hotspot.get("sub_type") or 0,
        }
    vertex = hotspot.get("suppl_un_id") or 0
    if vertex:
        # Slabs: the hotspot carries the polygon vertex ID; the plane is top or bottom.
        return {
            "supplUnId": vertex,
            "nodeType": HOTS_GENERALEDIT,
            "nodeStatus": HOTS_ZMAX if at == "top" else HOTS_ZMIN,
        }
    return None


def _pick(point: SectionPoint, entry: dict, station: float, label: str) -> dict:
    """The hotspot at the element's top or bottom in the view, nearest the station.

    Hotspots that carry a node are preferred, so the dimension stays associative."""
    candidates = [
        (section_element["guid"], h)
        for section_element in entry["section_elements"]
        for h in section_element.get("hotspots") or []
        if isinstance(h.get("y"), int | float) and isinstance(h.get("x"), int | float)
    ]
    if point.at == "hotspot":
        return _pick_object_hotspot(point, entry, candidates, label)
    if not candidates:
        return _pick_drawn(point, entry, station, label)
    extreme = (max if point.at == "top" else min)(h["y"] for _, h in candidates)
    near = station if point.near_x is None else point.near_x
    level = [(g, h) for g, h in candidates if abs(h["y"] - extreme) <= TOLERANCE]
    linked = [(g, h) for g, h in level if _node(h, point.at)]
    guid, hotspot = min(linked or level, key=lambda c: abs(c[1]["x"] - near))
    node = _node(hotspot, point.at)
    witness = {"sectionElementId": {"guid": guid}, **(node or {})}
    witness["location"] = {"x": hotspot["x"], "y": hotspot["y"]}
    return {
        "element_guid": point.element_guid,
        "element_type": entry.get("type"),
        "at": point.at,
        "section_element_guid": guid,
        "x": hotspot["x"],
        "y": hotspot["y"],
        "associative": node is not None,
        "witness": witness,
    }


def _pick_object_hotspot(point: SectionPoint, entry: dict, candidates: list, label: str) -> dict:
    if entry.get("type") != "Object":
        raise ValueError(f"{label}: exact hotspot selection requires a sectioned Object.")
    hits = {
        (guid, h["x"], h["y"], h.get("in_index"))
        for guid, h in candidates
        if (h.get("suppl_un_id") or None) == point.hotspot_id
        and not h.get("node_type")
        and (point.hotspot_index is None or h.get("in_index") == point.hotspot_index)
    }
    if len(hits) != 1:
        raise ValueError(
            f"{label}: hotspot {point.hotspot_id} must match exactly one native point; "
            f"found {len(hits)} on {point.element_guid}."
        )
    guid, x, y, _ = hits.pop()
    return {
        "element_guid": point.element_guid,
        "element_type": entry["type"],
        "at": point.at,
        "hotspot_id": point.hotspot_id,
        "section_element_guid": guid,
        "x": x,
        "y": y,
        "associative": True,
        "witness": {
            "sectionElementId": {"guid": guid},
            "inIndex": 0,
            "supplUnId": point.hotspot_id or 0,
            "nodeType": 0,
            "nodeStatus": 0,
            "location": {"x": x, "y": y},
        },
    }


def _pick_drawn(point: SectionPoint, entry: dict, station: float, label: str) -> dict:
    """Top or bottom of what the element draws in the view, at the station (clamped to it)."""
    near = station if point.near_x is None else point.near_x
    options = []
    for section_element in entry["section_elements"]:
        box = section_element.get("view_extent")
        if box:
            x = min(max(near, box["x_min"]), box["x_max"])
            # In a section y is the absolute height (checked live), so the model's 3D box
            # gives the true top/bottom; the drawn extent is cut by what hides the element.
            z = entry.get("z_max") if point.at == "top" else entry.get("z_min")
            y = (
                z
                if isinstance(z, int | float)
                else (box["y_max"] if point.at == "top" else box["y_min"])
            )
            options.append(
                (abs(x - near), -y if point.at == "top" else y, section_element["guid"], x, y)
            )
    if not options:
        raise ValueError(f"{label}: element {point.element_guid} draws nothing in this view.")
    _, _, guid, x, y = min(options)
    return {
        "element_guid": point.element_guid,
        "element_type": entry.get("type"),
        "at": point.at,
        "section_element_guid": guid,
        "x": x,
        "y": y,
        # No hotspot: the point is placed by location only and the dimension comes out
        # static (it does not follow the element when the view is rebuilt).
        "associative": False,
        "witness": {"sectionElementId": {"guid": guid}, "location": {"x": x, "y": y}},
    }


async def _plan(client, plan_input, port, operation):
    navigator_guid, dimensions, favorite = plan_input
    port, target, _ = await write._context(client, port)
    parents = list(dict.fromkeys(p.element_guid for d in dimensions for p in d.points))
    fixed = dimensions[0].fixed
    if any(dimension.fixed != fixed for dimension in dimensions):
        raise ValueError("Use separate batches for fixed and associative dimensions.")
    database_id = None
    if fixed:
        databases = await client.tapir(
            port,
            "GetDatabaseIdFromNavigatorItemId",
            {"navigatorItemIds": [{"navigatorItemId": {"guid": navigator_guid}}]},
        )
        rows = databases.get("databases") or []
        database_id = (rows[0].get("databaseId") or {}).get("guid") if len(rows) == 1 else None
        if not database_id:
            raise ValueError("Cannot resolve this elevation's database.")
        await _require_active_database(client, port, database_id)
    elif any(p.at == "hotspot" and p.hotspot_id is None for d in dimensions for p in d.points):
        raise ValueError("An index without a hotspot ID is only supported in fixed mode.")
    if len(parents) > MAX_PARENTS:
        raise ValueError(f"Pass at most {MAX_PARENTS} different elements.")
    response = await _cut(client, port, navigator_guid, parents)
    if not response.get("sectionElementCount"):
        raise ValueError(NOT_GENERATED)
    grouped = _group(response["elements"])
    model = await _model_data(client, port, list(grouped)) if grouped else {}
    for guid, entry in grouped.items():
        entry.update(model.get(guid, {}))
    settings = None
    if favorite is not None:
        settings = (await _addon(client, port, "GetDimensionFavorite", {"name": favorite}))[
            "settings"
        ]
    items = []
    for i, dimension in enumerate(dimensions):
        label = f"Dimension {i}"
        points = []
        for point in dimension.points:
            entry = grouped.get(point.element_guid)
            if entry is None:
                raise ValueError(
                    f"{label}: element {point.element_guid} is not cut or seen in this view."
                )
            points.append(_pick(point, entry, dimension.station_x, label))
        points.sort(key=lambda p: p["y"])
        if fixed:
            for point in points:
                point["associative"] = False
                point["witness"] = {"coordinate": {"x": point["x"], "y": point["y"]}}
        for low, high in zip(points, points[1:], strict=False):
            if high["y"] - low["y"] <= TOLERANCE:
                raise ValueError(
                    f"{label}: {low['element_guid']} {low['at']} and {high['element_guid']} "
                    f"{high['at']} are at the same height ({low['y']:.3f})."
                )
        item = {
            "index": i,
            "status": "ready",
            "points": [{k: v for k, v in p.items() if k != "witness"} for p in points],
            "segments_m": [
                round(b["y"] - a["y"], 4) for a, b in zip(points, points[1:], strict=False)
            ],
            "parameters": {
                "referencePoint": {"x": dimension.station_x, "y": points[0]["y"]},
                "direction": {"x": 0.0, "y": 1.0},
                "witnessPoints": [p["witness"] for p in points],
            },
        }
        if favorite is not None:
            item.update(favorite=favorite, favorite_settings=settings)
        items.append(item)
    return {
        "operation": operation,
        "target": target,
        "navigator_guid": navigator_guid,
        "view_name": response.get("name"),
        "fixed_database_id": database_id,
        "items": items,
    }


def _mismatches(item: dict, row: dict) -> list[str]:
    wanted = item["parameters"]["witnessPoints"]
    found = row.get("witnessPoints")
    if not isinstance(found, list) or len(found) != len(wanted):
        return ["witnessPoints"]
    problems = []
    for n, (want, got) in enumerate(zip(wanted, found, strict=True)):
        guid = str((got.get("elementId") or {}).get("guid", "")).upper()
        if guid != want["sectionElementId"]["guid"]:
            problems.append(f"witnessPoints.{n}.elementId")
        if (
            want.get("nodeType") == 0
            and want.get("supplUnId") is not None
            and (
                got.get("nodeId") != want.get("supplUnId")
                or got.get("nodeType") != want["nodeType"]
            )
        ):
            problems.append(f"witnessPoints.{n}.nativeHotspot")
        at = got.get("location") or {}
        if (
            not isinstance(at.get("y"), int | float)
            or abs(at["y"] - want["location"]["y"]) > TOLERANCE
        ):
            problems.append(f"witnessPoints.{n}.location.y")
    if "favorite_settings" in item:
        settings = row.get("settings") or {}
        for path in hotspot_dimensions.COMPARED_SETTINGS:
            ours = hotspot_dimensions._setting(settings, path)
            theirs = hotspot_dimensions._setting(item["favorite_settings"], path)
            if not hotspot_dimensions._same(ours, theirs):
                problems.append(f"settings.{path}")
    problems.extend(row.get("textDifferences") or [])
    return problems


async def _require_active_database(client, port, database_id):
    window = await client.tapir(port, "GetCurrentWindowType")
    if (window.get("databaseId") or {}).get("guid", "").upper() != database_id.upper():
        raise ValueError("Open the requested elevation before placing fixed dimensions.")


async def _dispatch_fixed(client, receipt, database_id):
    items, port = receipt["items"], receipt["target"]["port"]
    try:
        await _require_active_database(client, port, database_id)
    except (ValueError, ArchicadError) as exc:
        for item in items:
            item.update(status="failed", error=str(exc))
        return

    receipt["undo_scope"] = "The batch is one Undo step in Tapir."
    payload = []
    for item in items:
        parameters = {**item["parameters"], "staticDimension": True}
        if "favorite" in item:
            parameters["favoriteName"] = item["favorite"]
        payload.append(parameters)
    try:
        raw = await client.tapir(
            port,
            "CreateAssociativeDimensions",
            {"dimensionsData": payload},
            timeout=receipt["write_timeout_seconds"],
        )
    except ArchicadError as exc:
        return solids._unknown(receipt, f"CreateAssociativeDimensions: {exc}")
    rows = raw.get("elements")
    if not isinstance(rows, list) or len(rows) != len(items):
        return solids._unknown(receipt, "Unexpected Tapir dimension creation response.")
    for item, row in zip(items, rows, strict=True):
        guid = (row.get("elementId") or {}).get("guid")
        if not guid:
            item.update(status="failed" if "error" in row else "unknown", error=row)
            continue
        item["element_guid"] = guid.upper()
        try:
            readback = await client.tapir(
                port,
                "GetDimensionData",
                {"elements": [{"elementId": {"guid": guid}}]},
            )
        except ArchicadError as exc:
            item.update(status="unknown", error=str(exc))
            continue
        found = (readback.get("dimensionsData") or [{}])[0]
        item["after"] = found
        points = found.get("witnessPoints") or []
        expected = [p["coordinate"] for p in item["parameters"]["witnessPoints"]]
        verified = (
            found.get("staticDimension") is True
            and len(points) == len(expected)
            and all(
                not actual.get("elementId")
                and all(
                    abs((actual.get("coordinate") or {}).get(axis, math.inf) - target[axis])
                    <= TOLERANCE
                    for axis in ("x", "y")
                )
                for actual, target in zip(points, expected, strict=True)
            )
        )
        item["status"] = "verified" if verified else "verification_failed"


async def _dispatch(client, receipt):
    if database_id := receipt.get("fixed_database_id"):
        return await _dispatch_fixed(client, receipt, database_id)
    items, port = receipt["items"], receipt["target"]["port"]
    receipt["undo_scope"] = "The whole batch is one Undo step (Create Section Dimensions)."
    parameters = {
        "navigatorItemGuid": receipt["navigator_guid"],
        "dimensions": [i["parameters"] for i in items],
    }
    if "favorite" in items[0]:
        parameters["favorite"] = items[0]["favorite"]
    try:
        raw = await _addon(
            client, port, "CreateSectionDimensions", parameters, receipt["write_timeout_seconds"]
        )
    except AddOnError as exc:
        for item in items:
            item.update(status="failed", error=exc.detail or str(exc))
        return
    except ArchicadError as exc:
        return solids._unknown(receipt, f"CreateSectionDimensions: {exc}")
    rows = raw.get("elements")
    if not isinstance(rows, list) or len(rows) != len(items):
        return solids._unknown(receipt, "Unexpected CreateSectionDimensions response.")
    for item, row in zip(items, rows, strict=True):
        item["after"] = row
        if not isinstance(row, dict) or "error" in row:
            item.update(status="failed", error=row.get("error") if isinstance(row, dict) else row)
            continue
        guid = (row.get("elementId") or {}).get("guid")
        if not isinstance(guid, str):
            item.update(status="unknown", error="Missing ID or error; inspect Archicad.")
            continue
        problems = _mismatches(item, row)
        item.update(
            element_guid=guid.upper(), status="verification_failed" if problems else "verified"
        )
        if problems:
            item["mismatches"] = problems


async def create_section_dimensions(
    client: ArchicadClient,
    navigator_guid: str,
    dimensions: list[dict | SectionDimension],
    favorite: str | None = None,
    port: int | None = None,
    dry_run: bool = True,
    confirmation_token: str | None = None,
) -> dict:
    """Preview/apply up to 50 vertical associative dimensions inside one section, elevation
    or interior elevation (its Project Map item GUID). Each sits at station_x and measures
    points on model elements the view cuts. For top/bottom, near_x is optional. For an
    Object hotspot, pass at="hotspot", hotspot_id from get_section_cut_elements and,
    if needed, hotspot_index to disambiguate. Use fixed=true on every chain in the batch
    to place static witness coordinates from the measured view, without model links.
    In fixed mode an unambiguous hotspot_index alone can select a point. One
    Dimension favorite or the tool defaults. One Undo step; never saves."""
    if not 1 <= len(dimensions) <= MAX_DIMENSIONS:
        raise ValueError(f"Pass between 1 and {MAX_DIMENSIONS} dimensions.")
    validated = [
        d if isinstance(d, SectionDimension) else SectionDimension.model_validate(d)
        for d in dimensions
    ]
    return await write._write(
        client,
        (_guid(navigator_guid), validated, favorite),
        port,
        dry_run,
        confirmation_token,
        "create_section_dimensions",
        planner_override=_plan,
        dispatcher_override=_dispatch,
    )
