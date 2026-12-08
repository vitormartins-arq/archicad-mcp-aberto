"""See the Archicad window as it is, whatever it shows: plan, section, 3D, layout, schedule.

The API has image calls only for the 3D and rendering windows, and saving a picture only
covers some 2D windows. So this asks Windows for the image of the top-level window of the
instance on the given port, found by its project name in the title. Windows only. Reads only:
nothing is sent to Archicad but the project name query, and the window need not be in front,
but it must not be minimized.
"""

from __future__ import annotations

import ctypes
import math
import struct
import sys
import zlib
from uuid import UUID

from archicad_mcp_aberto.connection import (
    AddOnError,
    ArchicadBusy,
    ArchicadClient,
    ArchicadError,
    CommandNotRegistered,
    resolve_port,
)
from archicad_mcp_aberto.tools import scenes, views, write

PW_RENDERFULLCONTENT = 2
SRCCOPY_BI_RGB = 0
DIB_RGB_COLORS = 0
ARCHICAD_TITLE = "Archicad"
_known_projects: dict[int, str] = {}


def encode_png(width: int, height: int, bgra: bytes) -> bytes:
    """Top-down 32-bit BGRA pixels as an RGB PNG, without an image library."""
    rows = bytearray()
    stride = width * 4
    for y in range(height):
        row = bgra[y * stride : (y + 1) * stride]
        rows.append(0)
        pixels = bytearray(width * 3)
        pixels[0::3] = row[2::4]
        pixels[1::3] = row[1::4]
        pixels[2::3] = row[0::4]
        rows += pixels

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(rows), 6))
        + chunk(b"IEND", b"")
    )


def is_blank(bgra: bytes) -> bool:
    return not bgra or bgra[:4] * (len(bgra) // 4) == bgra


def _windows(project_name: str) -> list[tuple[int, str]]:
    user32 = ctypes.windll.user32
    found: list[tuple[int, str]] = []
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            title = buffer.value
            if ARCHICAD_TITLE in title and project_name in title:
                found.append((hwnd, title))
        return True

    user32.EnumWindows(callback_type(visit), None)
    return found


def _capture(hwnd: int) -> tuple[int, int, bytes]:
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    for function in (gdi32.CreateCompatibleDC, user32.GetWindowDC):
        function.restype = ctypes.c_void_p
    gdi32.CreateCompatibleBitmap.restype = ctypes.c_void_p
    gdi32.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    gdi32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    gdi32.SelectObject.restype = ctypes.c_void_p
    gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
    gdi32.DeleteDC.argtypes = [ctypes.c_void_p]
    gdi32.GetDIBits.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_uint,
        ctypes.c_uint,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_uint,
    ]
    user32.GetWindowDC.argtypes = [ctypes.c_void_p]
    user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user32.PrintWindow.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
    user32.IsIconic.argtypes = [ctypes.c_void_p]
    user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    if user32.IsIconic(hwnd):
        raise ValueError("The Archicad window is minimized: restore it to see it.")
    rect = (ctypes.c_long * 4)()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    width, height = rect[2] - rect[0], rect[3] - rect[1]
    if width <= 0 or height <= 0:
        raise ValueError("The Archicad window has no size.")
    window_dc = user32.GetWindowDC(hwnd)
    memory_dc = gdi32.CreateCompatibleDC(window_dc)
    bitmap = gdi32.CreateCompatibleBitmap(window_dc, width, height)
    previous = gdi32.SelectObject(memory_dc, bitmap)
    try:
        if not user32.PrintWindow(hwnd, memory_dc, PW_RENDERFULLCONTENT):
            raise ValueError("Windows refused to give the image of the Archicad window.")
        # BITMAPINFOHEADER, negative height for top-down rows
        info = struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, SRCCOPY_BI_RGB, 0, 0, 0, 0, 0)
        info_buffer = ctypes.create_string_buffer(info, len(info) + 16)
        pixels = ctypes.create_string_buffer(width * height * 4)
        copied = gdi32.GetDIBits(memory_dc, bitmap, 0, height, pixels, info_buffer, DIB_RGB_COLORS)
        if copied != height:
            raise ValueError("Could not read the image of the Archicad window.")
        return width, height, pixels.raw
    finally:
        gdi32.SelectObject(memory_dc, previous)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory_dc)
        user32.ReleaseDC(hwnd, window_dc)


def crop(width: int, pixels: bytes, region: list[int]) -> tuple[int, int, bytes]:
    """Pixels of region [left, top, right, bottom], clipped to the image."""
    height = len(pixels) // (width * 4)
    left, top = max(region[0], 0), max(region[1], 0)
    right, bottom = min(region[2], width), min(region[3], height)
    if right <= left or bottom <= top:
        raise ValueError("The region is outside the window.")
    rows = bytearray()
    for y in range(top, bottom):
        start = y * width * 4
        rows += pixels[start + left * 4 : start + right * 4]
    return right - left, bottom - top, bytes(rows)


async def open_navigator_item(
    client: ArchicadClient, navigator_item_guid: str, port: int | None = None
) -> dict:
    """Show a story, section, detail, worksheet or layout from the navigator. Changes no element.
    A schedule has no database for this call: open it in Archicad, then look at the window."""
    port = await resolve_port(client, port)
    found = await client.tapir(
        port,
        "GetDatabaseIdFromNavigatorItemId",
        {"navigatorItemIds": [{"navigatorItemId": {"guid": navigator_item_guid}}]},
    )
    row = found["databases"][0]
    if "databaseId" not in row:
        raise ValueError("This navigator item has no window to open from here.")
    await client.tapir(port, "ChangeWindow", {"databaseId": row["databaseId"]})
    return {"port": port, **await client.tapir(port, "GetCurrentWindowType", {})}


async def get_archicad_window_image(
    client: ArchicadClient, port: int | None = None, region: list[int] | None = None
) -> dict:
    """The Archicad window of this port as a PNG, as Windows shows it; region [left, top, right,
    bottom] in pixels of the full window shows only that part."""
    if sys.platform != "win32":
        raise ValueError("Seeing the Archicad window is only available on Windows.")
    try:
        port = await resolve_port(client, port)
    except ArchicadBusy:
        if port is None:
            raise
    # A dialog or tool in use makes Archicad answer "busy", and that is when seeing it helps
    # most, so the last name known for this port serves, or the only window there is.
    try:
        info = await client.tapir(port, "GetProjectInfo", {})
        name = info.get("projectName") or ""
        _known_projects[port] = name
    except ArchicadBusy:
        name = _known_projects.get(port, "")
    windows = _windows(name)
    if not windows:
        raise ValueError(f"No Archicad window with {name!r} in its title was found.")
    if len(windows) > 1:
        titles = [title for _, title in windows]
        raise ValueError(f"More than one window fits this project: {titles}.")
    hwnd, title = windows[0]
    width, height, pixels = _capture(hwnd)
    if is_blank(pixels):
        raise ValueError("The image came back blank; show the Archicad window and try again.")
    if region:
        width, height, pixels = crop(width, pixels, region)
    return {
        "port": port,
        "title": title,
        "width": width,
        "height": height,
        "png": encode_png(width, height, pixels),
    }


async def fit_in_window(
    client: ArchicadClient, element_guids: list[str], port: int | None = None
) -> dict:
    """Zoom the current window to these elements. Changes the view, no element."""
    port = await resolve_port(client, port)
    elements = [{"elementId": {"guid": g}} for g in element_guids]
    await client.tapir(port, "FitInWindow", {"elements": elements})
    return {"port": port, "fitted": len(elements)}


async def window_zoom(
    client: ArchicadClient, zoom: dict | None = None, port: int | None = None
) -> dict:
    """Read the area the current 2D window shows or, given {xMin, yMin, xMax, yMax} in metres,
    show that area: this is how to zoom and pan. Changes the view, no element."""
    port = await resolve_port(client, port)
    try:
        response = await client.own_addon(port, "WindowZoom", {"zoom": zoom} if zoom else {})
    except CommandNotRegistered as exc:
        raise AddOnError(scenes.ADDON_MISSING, exc.code, exc.detail) from exc
    return {"port": port, **response}


async def pan_window(
    client: ArchicadClient, right: float = 0.0, up: float = 0.0, port: int | None = None
) -> dict:
    """Move the 2D window's view by this many metres. Changes the view, no element."""
    current = (await window_zoom(client, None, port))["zoom"]
    moved = {
        "xMin": current["xMin"] + right,
        "xMax": current["xMax"] + right,
        "yMin": current["yMin"] + up,
        "yMax": current["yMax"] + up,
    }
    return await window_zoom(client, moved, port)


async def _saved_view_target(client, port, guid):
    settings = (await views._settings(client, port, [guid]))[0]
    scale = settings.get("drawingScale")
    if "error" in settings or not isinstance(scale, (int, float)) or not 1 <= scale <= 30000:
        raise ValueError("Pass a saved View Map item with a readable drawing scale.")
    found = await client.tapir(
        port,
        "GetDatabaseIdFromNavigatorItemId",
        {"navigatorItemIds": [{"navigatorItemId": {"guid": guid}}]},
    )
    rows = found.get("databases", [])
    database = (rows[0].get("databaseId") or {}).get("guid") if len(rows) == 1 else None
    if not database:
        raise ValueError("The saved view has no readable database.")
    return str(UUID(database)).upper(), scale


async def _active_scale(client, port, database=None):
    window = await client.tapir(port, "GetCurrentWindowType")
    current = (window.get("databaseId") or {}).get("guid", "").upper()
    if database is not None and current != database:
        raise ValueError("The active window does not match the saved view's database.")
    scale = (await client.tapir(port, "GetCurrentWindowDrawingScale")).get("scale")
    if not isinstance(scale, (int, float)) or not math.isfinite(scale) or scale <= 0:
        raise ValueError("Tapir did not return a valid active drawing scale.")
    return {"port": port, **window, "scale": scale}


async def get_active_view_scale(client: ArchicadClient, port: int | None = None) -> dict:
    return await _active_scale(client, await resolve_port(client, port))


async def open_saved_view(client: ArchicadClient, view_guid: str, port: int | None = None) -> dict:
    guid = str(UUID(view_guid)).upper()
    port = await resolve_port(client, port)
    database, saved_scale = await _saved_view_target(client, port, guid)
    response = await client.tapir(port, "ChangeWindow", {"navigatorItemId": {"guid": guid}})
    if response.get("success") is not True:
        raise ValueError(f"Tapir could not open the saved view: {response}")
    active = await _active_scale(client, port, database)
    return {
        **active,
        "view_guid": guid,
        "saved_scale": saved_scale,
        "scale_matches": math.isclose(active["scale"], saved_scale, abs_tol=1e-8),
    }


async def _plan_saved_scale(client, guid, port, operation):
    port, target, _ = await write._context(client, port)
    database, scale = await _saved_view_target(client, port, guid)
    before = await _active_scale(client, port, database)
    if before.get("currentWindowType") not in {
        "FloorPlan",
        "Section",
        "Elevation",
        "InteriorElevation",
        "Detail",
        "Worksheet",
        "3DDocument",
    }:
        raise ValueError("The active window is not a supported model view.")
    return {
        "operation": operation,
        "target": target,
        "items": [
            {
                "index": 0,
                "status": "ready",
                "view_guid": guid,
                "database_guid": database,
                "before": before,
                "parameters": {"scale": scale, "rebuild": True},
            }
        ],
    }


async def _apply_saved_scale(client, receipt):
    item = receipt["items"][0]
    port = receipt["target"]["port"]
    try:
        before = await _active_scale(client, port, item["database_guid"])
    except (ArchicadError, ValueError) as exc:
        item.update(status="failed", error=str(exc))
        return
    if before != item["before"]:
        item.update(status="failed", error="The active window or scale changed since planning.")
        return
    wanted = item["parameters"]["scale"]
    if not math.isclose(before["scale"], wanted, abs_tol=1e-8):
        try:
            result = await client.tapir(
                port,
                "SetCurrentWindowDrawingScale",
                item["parameters"],
                timeout=receipt["write_timeout_seconds"],
            )
        except ArchicadError as exc:
            item.update(status="unknown", error=str(exc))
            return
        if result.get("success") is not True:
            item.update(
                status="failed" if result.get("success") is False else "unknown", error=result
            )
            return
    try:
        after = await _active_scale(client, port, item["database_guid"])
    except (ArchicadError, ValueError) as exc:
        item.update(status="unknown", error=str(exc))
        return
    item.update(
        after=after,
        status="verified"
        if math.isclose(after["scale"], wanted, abs_tol=1e-8)
        else "verification_failed",
    )


async def apply_saved_view_scale(
    client: ArchicadClient,
    view_guid: str,
    port: int | None = None,
    dry_run: bool = True,
    confirmation_token: str | None = None,
) -> dict:
    return await write._write(
        client,
        str(UUID(view_guid)).upper(),
        port,
        dry_run,
        confirmation_token,
        "apply_saved_view_scale",
        planner_override=_plan_saved_scale,
        dispatcher_override=_apply_saved_scale,
    )
