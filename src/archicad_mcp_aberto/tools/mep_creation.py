"""Experimental guarded ventilation creation through native Tapir MEP commands."""

import math
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from archicad_mcp_aberto.connection import ArchicadError, resolve_port
from archicad_mcp_aberto.tools import write
from archicad_mcp_aberto.tools.read import element_ids


class XYZ(write.InputModel):
    x: float
    y: float
    z: float


class VentilationEquipment(write.InputModel):
    component_type: Literal["Equipment", "Accessory", "Terminal"]
    library_part_guid: str
    system_guid: str
    position: XYZ
    direction: XYZ
    rotation: XYZ
    floor_index: int

    @field_validator("library_part_guid", "system_guid")
    @classmethod
    def guid(cls, value):
        return str(UUID(value)).upper()

    @model_validator(mode="after")
    def orientation(self):
        d, r = self.direction.model_dump(), self.rotation.model_dump()
        if any(abs(sum(v * v for v in vector.values()) - 1) > 1e-6 for vector in (d, r)):
            raise ValueError("Orientation vectors must be unit vectors.")
        if abs(sum(d[a] * r[a] for a in d)) > 1e-6:
            raise ValueError("Orientation vectors must be perpendicular.")
        return self


class VentilationRoute(write.InputModel):
    nodes: Annotated[list[XYZ], Field(min_length=2, max_length=20)]
    width: Annotated[float, Field(gt=0, le=5)]
    height: Annotated[float, Field(gt=0, le=5)]
    system_guid: str
    layer_index: Annotated[int, Field(gt=0)]
    floor_index: int

    @field_validator("system_guid")
    @classmethod
    def guid(cls, value):
        return str(UUID(value)).upper()

    @model_validator(mode="after")
    def nonzero_segments(self):
        for a, b in zip(self.nodes, self.nodes[1:], strict=False):
            if math.dist(tuple(a.model_dump().values()), tuple(b.model_dump().values())) < 0.001:
                raise ValueError("Every route segment must be at least 1 mm.")
        return self


async def get_ventilation_creation_state(client, port=None):
    port = await resolve_port(client, port)
    available = {}
    for command in (
        "CreateMEPElements",
        "CreateMEPRoutingElements",
        "GetMEPToolDefaults",
        "GetMEPElementDetails",
        "ConnectMEPElements",
    ):
        response = await client.command(
            port,
            "IsAddOnCommandAvailable",
            {"addOnCommandId": {"commandNamespace": "TapirCommand", "commandName": command}},
        )
        available[command] = response.get("available") is True
    if not all(
        available[k]
        for k in ("CreateMEPElements", "CreateMEPRoutingElements", "ConnectMEPElements")
    ):
        raise ValueError(f"Required native MEP capabilities unavailable: {available}")
    defaults = (
        await client.tapir(port, "GetMEPToolDefaults", {"domains": ["Ventilation"]})
        if available["GetMEPToolDefaults"]
        else None
    )
    return {"port": port, "capabilities": available, "defaults": defaults}


def payload(item):
    if isinstance(item, VentilationEquipment):
        return {
            "type": item.component_type,
            "domain": "Ventilation",
            "position": item.position.model_dump(),
            "orientationDirection": item.direction.model_dump(),
            "orientationRotation": item.rotation.model_dump(),
            "libraryPartId": {"guid": item.library_part_guid},
            "mepSystemId": {"guid": item.system_guid},
            "floorIndex": item.floor_index,
        }
    return {
        "domain": "Ventilation",
        "nodeCoordinates": [p.model_dump() for p in item.nodes],
        "crossSectionShape": "Rectangular",
        "crossSectionWidth": item.width,
        "crossSectionHeight": item.height,
        "mepSystemId": {"guid": item.system_guid},
        "layerIndex": item.layer_index,
        "floorIndex": item.floor_index,
    }


async def _plan(client, items, port, operation, task_token=None):
    port, target, stories = await write._context(client, port)
    if target["project"].get("isUntitled") is not True:
        raise ValueError(
            "Experimental MEP creation is restricted to disposable untitled validation."
        )
    state = await get_ventilation_creation_state(client, port)
    if (
        not state["capabilities"]["GetMEPToolDefaults"]
        or not state["capabilities"]["GetMEPElementDetails"]
    ):
        raise ValueError(
            "Installed Tapir lacks the explicit-library/story creation contract and native "
            "verification readers required by this candidate. No MEP write dispatched. "
            "Do not fall back to tool defaults."
        )
    # Snapshot actual defaults and MEP inventory: never silently switch tools or retry a write.
    inventory = await client.tapir(port, "GetMEPElements", {"domains": ["Ventilation"]})
    if not isinstance(inventory.get("elements"), list):
        raise ValueError("Incomplete MEP inventory.")
    story_indices = {s["index"] for s in target["stories"]}
    if any(i.floor_index not in story_indices for i in items):
        raise ValueError("Home story does not exist.")
    return {
        "operation": operation,
        "target": target,
        "mep_state": state,
        "inventory": inventory,
        "items": [
            {"index": n, "status": "ready", "parameters": payload(i)} for n, i in enumerate(items)
        ],
    }


async def _dispatch(client, receipt):
    port, items = receipt["target"]["port"], receipt["items"]
    route = receipt["operation"] == "create_ventilation_routes"
    command = "CreateMEPRoutingElements" if route else "CreateMEPElements"
    key = "routingElementsData" if route else "elementsData"
    try:
        raw = await client.tapir(
            port,
            command,
            {key: [i["parameters"] for i in items]},
            timeout=receipt["write_timeout_seconds"],
        )
    except ArchicadError as exc:
        for item in items:
            item.update(status="unknown", error=str(exc))
        return
    receipt["raw_response"] = raw
    rows = raw.get("elements")
    if not isinstance(rows, list) or len(rows) != len(items):
        for item in items:
            item.update(status="unknown", error="Unexpected MEP creation response cardinality.")
        return
    for item, row in zip(items, rows, strict=True):
        item["write_response"] = row
        if "error" in row:
            item.update(status="failed", error=row["error"])
            continue
        guid = row.get("elementId", {}).get("guid")
        if not guid:
            item.update(status="unknown", error="Missing created MEP GUID.")
            continue
        item.update(status="unverified", element_guid=guid)
        try:
            ids = element_ids([guid])
            if receipt["mep_state"]["capabilities"]["GetMEPElementDetails"]:
                details = await client.tapir(port, "GetMEPElementDetails", {"elements": ids})
            else:
                details = await client.tapir(
                    port,
                    "GetDetailsOfElements",
                    {"elements": ids, "fields": ["type", "floorIndex", "layerIndex", "details"]},
                )
            ports = await client.tapir(port, "GetMEPPorts", {"elements": ids})
            item["after"] = {"details": details, "ports": ports}
            if route:
                item["after"]["route"] = await client.tapir(
                    port, "GetMEPRoutingElements", {"elements": ids}
                )
            # Candidate retains unverified until exact placement, system and ports are checked.
        except (ArchicadError, ValueError) as exc:
            item["verification_error"] = str(exc)


async def _create(client, items, port, dry_run, confirmation_token, task_token, operation, model):
    if not 1 <= len(items) <= 10:
        raise ValueError("Pass 1..10 MEP items.")
    validated = [i if isinstance(i, model) else model.model_validate(i) for i in items]

    async def planner(c, v, p, o):
        return await _plan(c, v, p, o, task_token)

    return await write._write(
        client,
        validated,
        port,
        dry_run,
        confirmation_token,
        operation,
        planner_override=planner,
        dispatcher_override=_dispatch,
    )


async def create_ventilation_equipment(
    client, equipment, port=None, dry_run=True, confirmation_token=None, task_token=None
):
    return await _create(
        client,
        equipment,
        port,
        dry_run,
        confirmation_token,
        task_token,
        "create_ventilation_equipment",
        VentilationEquipment,
    )


async def create_ventilation_routes(
    client, routes, port=None, dry_run=True, confirmation_token=None, task_token=None
):
    return await _create(
        client,
        routes,
        port,
        dry_run,
        confirmation_token,
        task_token,
        "create_ventilation_routes",
        VentilationRoute,
    )
