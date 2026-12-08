"""Find running Archicad instances and pick a target without guessing."""

from __future__ import annotations

import asyncio
from typing import Any

from archicad_mcp_aberto.connection.client import ArchicadClient
from archicad_mcp_aberto.connection.errors import (
    AmbiguousTarget,
    ArchicadBusy,
    ArchicadError,
    ArchicadUnavailable,
    CommandNotRegistered,
    NoInstance,
)


async def _probe(
    client: ArchicadClient, port: int, *, include_product_info: bool = False
) -> dict[str, Any] | None:
    try:
        info = await client.command(port, "GetProductInfo", timeout=client.probe_timeout)
    except ArchicadBusy as exc:
        # Keep busy instances in the list: they exist, they just cannot answer now.
        return {"port": port, "status": "busy", "detail": str(exc)}
    except ArchicadUnavailable:
        return None
    except ArchicadError as exc:
        return {"port": port, "status": "error", "detail": str(exc)}
    if "version" not in info:
        return None
    result = {"port": port, "status": "ready", **info}
    if include_product_info:
        result["_product_info"] = info
    return result


async def tapir_state(client: ArchicadClient, port: int) -> dict[str, Any]:
    """Return {'tapir_loaded': True/False/None, ...}. None means it could not be checked."""
    try:
        version = await client.tapir(port, "GetAddOnVersion")
    except CommandNotRegistered:
        return {"tapir_loaded": False}
    except ArchicadBusy as exc:
        return {"tapir_loaded": None, "detail": str(exc)}
    except ArchicadError as exc:
        return {"tapir_loaded": None, "detail": str(exc)}
    return {"tapir_loaded": True, "tapir_version": version.get("version")}


async def _identify_instance(client: ArchicadClient, item: dict[str, Any]) -> None:
    item.update(await tapir_state(client, item["port"]))
    if not item.get("tapir_loaded"):
        return
    try:
        project = await client.tapir(item["port"], "GetProjectInfo")
    except ArchicadError:
        return
    item["project_name"] = project.get("projectName")
    item["is_untitled"] = project.get("isUntitled")


async def discover(client: ArchicadClient, *, identify: bool = True) -> list[dict[str, Any]]:
    """List reachable instances. With `identify`, add Tapir state and project name.

    Ports are not permanent identities: an instance can close and another can take
    its port. The project name, when Tapir is loaded, is what tells instances apart.
    """
    found = [i for i in await asyncio.gather(*(_probe(client, p) for p in client.ports)) if i]
    if identify:
        await asyncio.gather(
            *(_identify_instance(client, item) for item in found if item["status"] == "ready")
        )
    return found


async def resolve_port_with_product_info(
    client: ArchicadClient, port: int | None
) -> tuple[int, dict[str, Any]]:
    """Resolve and return this operation's fresh product probe, without caching.

    Product information is not a project/session identity. Callers must still
    collect and compare the context required by their operation.
    """
    if port is not None:
        product = await client.command(port, "GetProductInfo", timeout=client.probe_timeout)
        return port, product
    found = [
        item
        for item in await asyncio.gather(
            *(_probe(client, p, include_product_info=True) for p in client.ports)
        )
        if item
    ]
    if not found:
        raise NoInstance("No Archicad instance is reachable. Open a project in Archicad and retry.")
    if len(found) > 1:
        ports = ", ".join(str(i["port"]) for i in found)
        raise AmbiguousTarget(
            f"Several Archicad instances are open (ports {ports}). Ask the user which project "
            "to use (discover_archicad shows the project names) and pass its port."
        )
    if found[0]["status"] == "busy":
        raise ArchicadBusy(found[0]["detail"])
    return found[0]["port"], found[0].get("_product_info", {})


async def resolve_port(client: ArchicadClient, port: int | None) -> int:
    """Use the given port, or the only instance open. Never pick one of several."""
    resolved, _ = await resolve_port_with_product_info(client, port)
    return resolved
