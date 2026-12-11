"""Selective native favorite metadata patches; no placed-element intermediates."""

from __future__ import annotations

import asyncio
import hashlib
import tempfile
import time
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4
from weakref import WeakKeyDictionary

from pydantic import model_validator

from archicad_mcp_aberto.connection import ArchicadError, resolve_port
from archicad_mcp_aberto.tools import grids, model_tasks, write
from archicad_mcp_aberto.tools.surface_management import guid

SUPPORTED_TYPES = ("Wall", "Slab", "Object", "Lamp")


class Classification(write.InputModel):
    system_guid: str
    item_guid: str


class FavoritePatch(write.InputModel):
    name: str
    element_type: str = "Wall"
    layer_guid: str | None = None
    classification: Classification | None = None
    structural_function_guid: str | None = None

    @model_validator(mode="after")
    def checked(self):
        if (
            self.element_type not in SUPPORTED_TYPES
            or not self.name.strip()
            or self.name != self.name.strip()
        ):
            raise ValueError(
                "An exact existing favorite name and supported element type are required."
            )
        if not any((self.layer_guid, self.classification, self.structural_function_guid)):
            raise ValueError("Request at least one metadata change.")
        for value in (self.layer_guid, self.structural_function_guid):
            if value is not None:
                guid(value)
        if self.classification:
            guid(self.classification.system_guid)
            guid(self.classification.item_guid)
        return self

    def native(self):
        out = {"name": self.name, "elementType": self.element_type}
        if self.layer_guid:
            out["layerGuid"] = guid(self.layer_guid)
        if self.classification:
            out["classification"] = {
                "systemGuid": guid(self.classification.system_guid),
                "itemGuid": guid(self.classification.item_guid),
            }
        if self.structural_function_guid:
            out["structuralFunctionGuid"] = guid(self.structural_function_guid)
        return out


@dataclass
class State:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    previews: dict = field(default_factory=dict)


_states: WeakKeyDictionary = WeakKeyDictionary()


async def get_favorite_metadata(client, name, element_type="Wall", port=None):
    if element_type not in SUPPORTED_TYPES or not isinstance(name, str) or not name.strip():
        raise ValueError("An exact existing favorite name and supported element type are required.")
    port = await resolve_port(client, port)
    state = await grids._addon(
        client, port, "GetFavoriteMetadata", {"name": name, "elementType": element_type}
    )
    if state.get("name") != name or state.get("elementType") != element_type:
        raise ValueError("Native favorite identity mismatch.")
    if not isinstance(state.get("context"), dict) or "sessionId" not in state["context"]:
        raise ValueError("Missing native project context.")
    for key in ("classifications", "categories", "folder"):
        if not isinstance(state.get(key), list):
            raise ValueError("Incomplete native favorite metadata.")
    guid(state["layerGuid"])
    return {"port": port, **state}


async def export_favorite(client, name: str, element_type: str, port: int) -> dict:
    """Export one exact favorite without changing project settings."""
    before = await get_favorite_metadata(client, name, element_type, port)
    directory = Path(tempfile.mkdtemp(prefix="archicad-favorite-")).resolve()
    result = await grids._addon(
        client,
        port,
        "ExportFavorite",
        {
            "name": name,
            "elementType": element_type,
            "directory": str(directory),
            "expectedState": {key: value for key, value in before.items() if key != "port"},
        },
    )
    if result.get("exported") is not True or result.get("directory") != str(directory):
        raise ValueError("Archicad did not confirm the favorite export.")
    files = []
    for path in sorted(directory.rglob("*")):
        if path.is_symlink() or not path.resolve().is_relative_to(directory):
            raise ValueError("Unexpected linked file in favorite export.")
        if path.is_file():
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            files.append({"path": str(path), "sha256": digest, "bytes": path.stat().st_size})
    if not files or any(item["bytes"] == 0 for item in files):
        raise ValueError("Favorite export did not yield complete files.")
    return {"favorite": before, "directory": str(directory), "files": files}


def metadata(state):
    return {k: v for k, v in state.items() if k not in {"port", "context"}}


def verified(before, after, patch):
    if any(after[k] != before[k] for k in ("name", "elementType", "folder")):
        return False
    if guid(after["layerGuid"]) != guid(patch.get("layerGuid", before["layerGuid"])):
        return False
    pairs = {guid(p["systemGuid"]): guid(p["itemGuid"]) for p in before["classifications"]}
    if "classification" in patch:
        c = patch["classification"]
        pairs[guid(c["systemGuid"])] = guid(c["itemGuid"])
    actual_pairs = {guid(p["systemGuid"]): guid(p["itemGuid"]) for p in after["classifications"]}
    categories = {guid(c["categoryGuid"]): guid(c["valueGuid"]) for c in before["categories"]}
    actual_categories = {guid(c["categoryGuid"]): guid(c["valueGuid"]) for c in after["categories"]}
    if "structuralFunctionGuid" in patch:
        structural = [c for c in after["categories"] if c["categoryId"] == 1]
        if len(structural) != 1:
            return False
        categories[guid(structural[0]["categoryGuid"])] = guid(patch["structuralFunctionGuid"])
    return pairs == actual_pairs and categories == actual_categories


async def edit_favorite_metadata(client, request, port=None, dry_run=True, confirmation_token=None):
    patch = FavoritePatch.model_validate(request).native()
    if client.session_id is None:
        raise RuntimeError("Client must be entered.")
    state = _states.setdefault(client, State())
    async with state.lock:
        before = await get_favorite_metadata(client, patch["name"], patch["elementType"], port)
        validation = await grids._addon(
            client,
            before["port"],
            "PatchFavoriteMetadata",
            {
                **patch,
                "dryRun": True,
                "expectedState": {k: v for k, v in before.items() if k != "port"},
            },
        )
        if validation.get("ready") is not True:
            raise ValueError("Native favorite patch validation did not pass.")
        plan = {
            "operation": "edit_favorite_metadata",
            "target": {"port": before["port"], "project": before["context"]},
            "items": [{"index": 0, "status": "ready", "before": before, "patch": patch}],
        }
        now = time.monotonic()
        state.previews = {k: v for k, v in state.previews.items() if v[0] > now}
        if dry_run:
            if len(state.previews) >= 16:
                raise ValueError("Too many pending favorite previews.")
            token = str(uuid4())
            state.previews[token] = (now + write.PREVIEW_SECONDS, deepcopy(plan))
            return {**plan, "dry_run": True, "confirmation_token": token}
        if port is None:
            raise ValueError("Explicit port required.")
        previous = state.previews.pop(confirmation_token, None)
        if previous is None or previous[1] != plan:
            raise ValueError("Expired, consumed or changed preview; prepare again.")
        receipt = {**plan, "receipt_id": str(uuid4()), "status": "prepared"}
        write._journal(receipt, "prepared")
        backup_plan = await model_tasks.begin_model_task(client, port)
        backup = await model_tasks.begin_model_task(
            client, port, False, backup_plan["confirmation_token"]
        )
        receipt["checkpoint"] = backup
        if backup["status"] != "verified":
            raise ValueError("Verified backup required; no favorite patch dispatched.")
        fresh = await get_favorite_metadata(client, patch["name"], patch["elementType"], port)
        if metadata(fresh) != metadata(before) or model_tasks._identity(
            fresh["context"]
        ) != model_tasks._identity(before["context"]):
            raise ValueError("Favorite or project changed during backup; no patch dispatched.")
        item = receipt["items"][0]
        item["status"] = "unknown"
        write._journal(receipt, "dispatching")
        try:
            item["native_result"] = await grids._addon(
                client,
                port,
                "PatchFavoriteMetadata",
                {
                    **patch,
                    "dryRun": False,
                    "expectedState": {k: v for k, v in fresh.items() if k != "port"},
                },
                write.write_timeout(),
            )
            after = await get_favorite_metadata(client, patch["name"], patch["elementType"], port)
            item["after"] = after
            same = model_tasks._identity(after["context"]) == model_tasks._identity(
                before["context"]
            )
            item["status"] = (
                "verified" if same and verified(before, after, patch) else "verification_failed"
            )
            if item["status"] == "verified":
                save_plan = await model_tasks.finish_model_task(client, backup["task_token"], port)
                receipt["save"] = await model_tasks.finish_model_task(
                    client, backup["task_token"], port, False, save_plan["confirmation_token"]
                )
        except (ArchicadError, ValueError, KeyError) as exc:
            item.update(status="unknown", error=str(exc))
        receipt["status"] = (
            "verified"
            if item["status"] == "verified" and receipt.get("save", {}).get("status") == "verified"
            else "needs_review"
        )
        receipt["note"] = (
            "Favorite metadata only; no temporary element. No automatic Undo claim. "
            "Read back unknown results before retrying."
        )
        receipt["receipt_path"] = write._journal(receipt, "result")
        return receipt
