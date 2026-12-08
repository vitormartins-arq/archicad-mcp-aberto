"""Preview and verify section/elevation marker presentation changes through Tapir."""

from typing import Literal
from uuid import UUID

from pydantic import Field

from archicad_mcp_aberto.connection import ArchicadError
from archicad_mcp_aberto.tools import write
from archicad_mcp_aberto.tools.read import element_ids


class MarkerStyle(write.InputModel):
    guid: UUID = Field(strict=False)
    markerSize: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    textSize: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    linePenIndex: int | None = Field(default=None, ge=1, le=255)
    textPenIndex: int | None = Field(default=None, ge=1, le=255)
    lineTypeId: UUID | None = Field(default=None, strict=False)
    continuous: bool | None = None
    showLineAtBeginning: bool | None = None
    showLineAtMiddle: bool | None = None
    showLineAtEnd: bool | None = None
    modelUncutSurfaceFillType: (
        Literal["PenColor", "MaterialColorShaded", "MaterialColorNonShaded"] | None
    ) = None
    useUncutSurfaceFill: bool | None = None
    useUncutSurfaceFillInDistantArea: bool | None = None
    markedDistantArea: bool | None = None
    storyHandleAppearance: Literal["None", "DisplayOnly", "All"] | None = None
    storyHandleLeftMarkerOffset: float | None = Field(default=None, allow_inf_nan=False)
    storyHandleRightMarkerOffset: float | None = Field(default=None, allow_inf_nan=False)


async def _read(client, port, guids):
    result = await client.tapir(
        port, "GetSectionsAndElevationsDetails", {"elements": element_ids(guids)}
    )
    rows = result.get("detailsOfElements")
    if not isinstance(rows, list) or len(rows) != len(guids):
        raise ValueError("Unexpected section/elevation details response.")
    return rows


async def _plan(client, edits, port, operation):
    port, target, _ = await write._context(client, port)
    guids = [str(edit.guid).upper() for edit in edits]
    if len(set(guids)) != len(guids):
        raise ValueError("Pass each marker GUID once.")
    items = []
    for guid, edit, before in zip(guids, edits, await _read(client, port, guids), strict=True):
        if not isinstance(before, dict) or "error" in before or "name" not in before:
            raise ValueError(f"Cannot read section/elevation {guid}: {before}")
        changes = edit.model_dump(exclude_none=True, exclude={"guid"})
        if edit.lineTypeId is not None:
            changes["lineTypeId"] = {"guid": str(edit.lineTypeId).upper()}
        if not changes:
            raise ValueError(f"No style changes for {guid}.")
        items.append(
            {
                "element_guid": guid,
                "status": "ready",
                "before": before,
                "parameters": {"elementId": {"guid": guid}, "details": changes},
            }
        )
    return {"operation": operation, "target": target, "items": items}


async def _dispatch(client, receipt):
    port, items = receipt["target"]["port"], receipt["items"]
    try:
        result = await client.tapir(
            port,
            "SetSectionsAndElevationsDetails",
            {"elementsWithDetails": [item["parameters"] for item in items]},
            timeout=receipt["write_timeout_seconds"],
        )
    except ArchicadError as exc:
        for item in items:
            item.update(status="unknown", error=str(exc))
        return
    rows = result.get("executionResults")
    if not isinstance(rows, list) or len(rows) != len(items):
        for item in items:
            item.update(
                status="unknown", error="Unexpected execution results. Inspect before retry."
            )
        return
    for item, row in zip(items, rows, strict=True):
        if isinstance(row, dict) and row.get("success") is False:
            item.update(status="failed", error=row.get("error"))
        elif isinstance(row, dict) and row.get("success") is True:
            item["status"] = "unverified"
        else:
            item.update(status="unknown", error="Missing native result for marker.")
    verified_candidates = [item for item in items if item["status"] == "unverified"]
    if not verified_candidates:
        return
    try:
        after = await _read(client, port, [item["element_guid"] for item in verified_candidates])
    except (ArchicadError, ValueError) as exc:
        receipt["verification_error"] = str(exc)
        return
    for item, row in zip(verified_candidates, after, strict=True):
        item["after"] = row
        if not isinstance(row, dict) or "error" in row:
            continue
        changes = item["parameters"]["details"]
        expected = {**item["before"], **changes}
        differences = [
            key
            for key, value in expected.items()
            if row.get(key) != value and key not in {"isWindowOpened", "isActive"}
        ]
        item.update(status="verification_failed" if differences else "verified")
        if differences:
            item["mismatches"] = differences


async def set_section_elevation_marker_style(
    client, edits, port=None, dry_run=True, confirmation_token=None
):
    if not 1 <= len(edits) <= 50:
        raise ValueError("Pass between 1 and 50 section/elevation markers.")
    validated = [MarkerStyle.model_validate(edit) for edit in edits]
    return await write._write(
        client,
        validated,
        port,
        dry_run,
        confirmation_token,
        "set_section_elevation_marker_style",
        planner_override=_plan,
        dispatcher_override=_dispatch,
    )
