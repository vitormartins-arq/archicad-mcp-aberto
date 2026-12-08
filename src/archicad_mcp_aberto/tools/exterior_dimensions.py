"""Build exterior chains from confirmed physical points and live native hotspots."""

import math
from typing import Annotated, Literal

from pydantic import Field

from archicad_mcp_aberto.tools import hotspot_dimensions as linear
from archicad_mcp_aberto.tools import write

# API_NeigID: wall polygon corners and physical window/door hole points.
WALL_CORNER = 2
OPENING_HOLE = {"Window": 10, "Door": 12}
# API_Base.special distinguishes polygon corners and hole jambs from normal nodes.
SPECIAL_POINT_TYPES = {WALL_CORNER, *OPENING_HOLE.values()}


class ExteriorPoint(linear.Witness):
    """A surveyed wall corner or opening jamb identified on the floor plan."""

    position: linear.Point2D
    kind: Literal["wall_corner", "opening_jamb"]
    in_index: int
    neig_id: int | None = None


class ExteriorChain(write.InputModel):
    points: Annotated[list[ExteriorPoint], Field(min_length=2, max_length=50)]


class ExteriorSide(write.InputModel):
    start: linear.Point2D
    end: linear.Point2D
    outside: Literal["left", "right"]
    offset: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    spacing: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    chains: Annotated[list[ExteriorChain], Field(min_length=1, max_length=4)]


def _verified_point(point, row, hotspots):
    allowed = {"Wall"} if point.kind == "wall_corner" else {"Door", "Window", "Opening"}
    if row.get("type") not in allowed:
        raise ValueError(f"{point.element_guid}: element type does not match {point.kind}.")
    if point.line or point.location is not None or point.special is not None:
        raise ValueError("Exterior chains accept physical point hotspots only.")
    indexed = [h for h in hotspots.get("hotspots", []) if h.get("inIndex") == point.in_index]
    if point.neig_id is not None:
        indexed = [h for h in indexed if h.get("neigId") == point.neig_id]
    matches = [
        h
        for h in indexed
        if all(
            isinstance(h.get(axis), (int, float))
            and math.isfinite(h[axis])
            and abs(h[axis] - getattr(point.position, axis)) <= linear.TOLERANCE
            for axis in ("x", "y")
        )
    ]
    if len(matches) != 1:
        raise ValueError(
            f"{point.element_guid}: hotspot {point.in_index} is missing, ambiguous, or moved."
        )
    return matches[0]


def _chains(sides, elements, hotspots):
    dimensions = []
    for side in sides:
        dx, dy = side.end.x - side.start.x, side.end.y - side.start.y
        length = math.hypot(dx, dy)
        if not math.isfinite(length) or length <= linear.TOLERANCE:
            raise ValueError("Exterior side needs two distinct finite endpoints.")
        x, y = dx / length, dy / length
        nx, ny = (-y, x) if side.outside == "left" else (y, -x)
        for index, chain in enumerate(side.chains):
            projected = []
            for point in chain.points:
                h = _verified_point(
                    point, elements[point.element_guid], hotspots[point.element_guid]
                )
                px, py = h["x"] - side.start.x, h["y"] - side.start.y
                if px * nx + py * ny > linear.TOLERANCE:
                    raise ValueError("Witness lies outside the declared facade line.")
                along = px * x + py * y
                if not -linear.TOLERANCE <= along <= length + linear.TOLERANCE:
                    raise ValueError("Witness is beyond the declared facade endpoints.")
                projected.append(
                    (
                        along,
                        linear.Witness(
                            element_guid=point.element_guid,
                            in_index=point.in_index,
                            special=1 if h.get("neigId") in SPECIAL_POINT_TYPES else None,
                            location=linear.Point2D(x=h["x"], y=h["y"]),
                        ),
                    )
                )
            projected.sort(key=lambda row: row[0])
            if any(
                right[0] - left[0] <= linear.TOLERANCE
                for left, right in zip(projected, projected[1:], strict=False)
            ):
                raise ValueError("Exterior chain has coincident projected witnesses.")
            distance = side.offset + index * side.spacing
            dimensions.append(
                linear.LinearDimension(
                    reference_point=linear.Point2D(
                        x=side.start.x + nx * distance, y=side.start.y + ny * distance
                    ),
                    direction=linear.Point2D(x=x, y=y),
                    witnesses=[point for _, point in projected],
                )
            )
    return dimensions


async def _dispatch(client, receipt):
    await linear._dispatch(client, receipt)
    for item in receipt["items"]:
        if item["status"] != "verified":
            continue
        actual = item["after"]["witnessPoints"]
        wanted = item["parameters"]["witnessPoints"]
        for index, (before, after) in enumerate(zip(wanted, actual, strict=True)):
            if "special" in before and after.get("special") != before["special"]:
                item["status"] = "verification_failed"
                item.setdefault("mismatches", []).append(f"witnessPoints.{index}.special")
            location = after.get("location") or {}
            if any(
                not isinstance(location.get(axis), (int, float))
                or abs(location[axis] - before["location"][axis]) > linear.TOLERANCE
                for axis in ("x", "y")
            ):
                item["status"] = "verification_failed"
                item.setdefault("mismatches", []).append(f"witnessPoints.{index}.location")


def _on(value, expected):
    return abs(value - expected) <= linear.TOLERANCE


def _auto_sides(elements, hotspots, offset, spacing):
    walls = {g: r["details"] for g, r in elements.items() if r["type"] == "Wall"}
    if len(walls) != 4 or any(
        r.get("geometryType") != "Straight" or r.get("arcAngle") for r in walls.values()
    ):
        raise ValueError("Automatic detection requires four straight walls forming a rectangle.")
    endpoints = [r[key] for r in walls.values() for key in ("begCoordinate", "endCoordinate")]
    bounds = {a: (min(p[a] for p in endpoints), max(p[a] for p in endpoints)) for a in "xy"}
    if any(high - low <= linear.TOLERANCE for low, high in bounds.values()):
        raise ValueError("The perimeter has no rectangular interior.")

    sides = []
    owners = set()
    for along, across, low, outside in (
        ("x", "y", True, "right"),
        ("x", "y", False, "left"),
        ("y", "x", True, "left"),
        ("y", "x", False, "right"),
    ):
        at = bounds[across][0 if low else 1]
        start, end = bounds[along]
        boundary = []
        for guid, wall in walls.items():
            a, b = wall["begCoordinate"], wall["endCoordinate"]
            lo, hi = sorted((a[along], b[along]))
            if _on(a[across], at) and _on(b[across], at) and _on(lo, start) and _on(hi, end):
                boundary.append(guid)
        if len(boundary) != 1 or boundary[0] in owners:
            raise ValueError("The wall reference lines do not close as one rectangle.")
        guid = boundary[0]
        owners.add(guid)
        corners = [h for h in hotspots[guid]["hotspots"] if h["neigId"] == WALL_CORNER]
        if len(corners) != 4:
            raise ValueError(f"{guid}: expected four native wall polygon corners.")
        outer = (min if low else max)(h[across] for h in corners)
        face = sorted((h for h in corners if _on(h[across], outer)), key=lambda h: h[along])
        if len(face) != 2:
            raise ValueError(f"{guid}: the outer face is ambiguous.")
        points = [_point(guid, h, "wall_corner") for h in face]
        for opening, row in elements.items():
            if row["type"] == "Wall":
                continue
            parent = (row.get("details", {}).get("ownerElementId") or {}).get("guid")
            if not parent or parent.upper() not in walls:
                raise ValueError(f"{opening}: opening owner is outside the supported perimeter.")
            if parent.upper() != guid:
                continue
            hole = OPENING_HOLE.get(row["type"])
            if hole is None:
                raise ValueError(f"{opening}: unsupported opening type.")
            jambs = sorted(
                (
                    h
                    for h in hotspots[opening]["hotspots"]
                    if h["neigId"] == hole and _on(h[across], outer)
                ),
                key=lambda h: h[along],
            )
            if len(jambs) < 2 or not (
                face[0][along] < jambs[0][along] < jambs[-1][along] < face[-1][along]
            ):
                raise ValueError(
                    f"{opening}: cannot identify both physical jambs on the outer face."
                )
            points.extend(_point(opening, h, "opening_jamb") for h in (jambs[0], jambs[-1]))
        sides.append(
            ExteriorSide(
                start=points[0].position,
                end=points[1].position,
                outside=outside,
                offset=offset,
                spacing=spacing,
                chains=[ExteriorChain(points=points)],
            )
        )
    return sides


def _point(guid, hotspot, kind):
    return ExteriorPoint(
        element_guid=guid,
        in_index=hotspot["inIndex"],
        neig_id=hotspot["neigId"],
        kind=kind,
        position=linear.Point2D(x=hotspot["x"], y=hotspot["y"]),
    )


async def create_exterior_dimensions(
    client,
    sides,
    favorite,
    port=None,
    dry_run=True,
    confirmation_token=None,
    *,
    offset=0.5,
    spacing=0.2,
):
    """Preview or apply associative chains from user-confirmed corners and jambs."""
    if sides is not None and not 1 <= len(sides) <= 4:
        raise ValueError("Pass 1 to 4 exterior sides.")
    if not favorite.strip():
        raise ValueError("Pass the exact Dimension favorite for the project.")
    if sides is not None:
        sides = [
            s if isinstance(s, ExteriorSide) else ExteriorSide.model_validate(s) for s in sides
        ]
    specified = list(
        dict.fromkeys(p.element_guid for s in sides or [] for c in s.chains for p in c.points)
    )
    if len(specified) > linear.MAX_ELEMENTS:
        raise ValueError(f"Pass at most {linear.MAX_ELEMENTS} witness elements.")

    async def planner(client, sides, port, operation):
        guids = specified
        automatic = sides is None
        if automatic:
            port = await linear.resolve_port(client, port)
            guids = []
            for kind in ("Wall", "Window", "Door", "Opening"):
                listed = await client.tapir(port, "GetElementsByType", {"elementType": kind})
                if not isinstance(listed.get("elements"), list):
                    raise ValueError(f"Cannot verify the {kind} inventory.")
                guids.extend(e["elementId"]["guid"].upper() for e in listed["elements"])
            guids = sorted(set(guids))
            if not 4 <= len(guids) <= linear.MAX_ELEMENTS:
                raise ValueError("Automatic detection needs a supported perimeter inventory.")
        port, target, rows = await linear._measured_elements(client, guids, port)
        window = await client.tapir(port, "GetCurrentWindowType")
        if window.get("currentWindowType") != "FloorPlan":
            raise ValueError("The target must be in a confirmed Floor Plan window.")
        floors = {row.get("floorIndex") for row in rows}
        if len(floors) != 1 or type(next(iter(floors))) is not int:
            raise ValueError("All exterior witnesses must belong to one known story.")
        elements = dict(zip(guids, rows, strict=True))
        result = await linear._addon(
            client, port, "GetElementHotspots", {"elements": linear._ids(guids)}
        )
        hotspots = dict(
            zip(guids, linear._rows(result, len(guids), "GetElementHotspots"), strict=True)
        )
        if automatic:
            sides = _auto_sides(elements, hotspots, offset, spacing)
        plan = await linear._plan(
            client,
            (_chains(sides, elements, hotspots), favorite, set()),
            port,
            operation,
            measured=(port, target, elements, hotspots),
            strict=True,
        )
        plan["exterior_sides"] = [side.model_dump() for side in sides]
        if "databaseId" in window:
            plan["target"]["floor_plan_database"] = window["databaseId"]
        return plan

    return await write._write(
        client,
        sides,
        port,
        dry_run,
        confirmation_token,
        "create_linear_dimensions",
        planner_override=planner,
        dispatcher_override=_dispatch,
    )
