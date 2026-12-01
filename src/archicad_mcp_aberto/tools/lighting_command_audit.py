"""Read-only audit of supplied LAB lighting command/key and drawn-text evidence.

This module never connects to Archicad or claims to extract rendered text.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CommandRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    element_guid: str
    key_id: str | None = None
    group_id: str = Field(min_length=1)
    role: Literal["fixture", "control", "panel_slot"]
    command: str
    drawn_text: str | None = None
    circuit: str | None = None
    product_id: str | None = None

    @field_validator("element_guid")
    @classmethod
    def nonnull_guid(cls, value):
        result = UUID(value)
        if not result.int:
            raise ValueError("Null element GUID refused.")
        return str(result).upper()


def alphabetic_code(position: int) -> str:
    """One-based spreadsheet column sequence, without a zone/circuit prefix."""
    if type(position) is not int or position < 1:
        raise ValueError("Use a positive one-based group position.")
    code = ""
    while position:
        position, remainder = divmod(position - 1, 26)
        code = chr(65 + remainder) + code
    return code


def audit_lighting_commands(
    records: list[dict | CommandRecord],
    group_order: list[str] | None = None,
    complete_scope: bool = False,
) -> dict:
    """Validate supplied evidence only. No writes, inference, OCR or project certification."""
    if not 1 <= len(records) <= 5000:
        raise ValueError("Supply 1–5000 fixture/control/panel-slot records.")
    rows = [CommandRecord.model_validate(row) for row in records]
    issues = []

    def issue(code, level="error", **details):
        issues.append({"code": code, "level": level, **details})

    groups = defaultdict(list)
    codes = defaultdict(set)
    seen = set()
    for index, row in enumerate(rows):
        identity = (row.element_guid, row.role, row.key_id)
        if identity in seen:
            issue("duplicate_record", index=index)
        seen.add(identity)
        groups[row.group_id].append((index, row))
        valid = re.fullmatch(r"[A-Z]+", row.command) is not None
        if not valid:
            issue("non_alphabetic_command", index=index, actual=row.command)
        else:
            codes[row.command].add(row.group_id)
        if row.drawn_text is None:
            issue("drawn_text_unverified", "review", index=index)
        elif not re.fullmatch(r"[A-Z]+", row.drawn_text):
            issue("non_alphabetic_drawn_text", index=index, actual=row.drawn_text)
        elif row.drawn_text != row.command:
            issue("drawn_text_command_mismatch", index=index, actual=row.drawn_text)

    for command, ids in codes.items():
        if len(ids) > 1:
            issue("independent_groups_share_code", command=command, groups=sorted(ids))
    for group, members in groups.items():
        commands = {row.command for _, row in members}
        if len(commands) > 1:
            issue("group_command_mismatch", group=group, commands=sorted(commands))
        has_fixture = any(row.role == "fixture" for _, row in members)
        has_control = any(row.role in {"control", "panel_slot"} for _, row in members)
        if not has_fixture or not has_control:
            issue(
                "orphan_group" if complete_scope else "group_correspondence_unverified",
                "error" if complete_scope else "review",
                group=group,
                missing="fixture" if not has_fixture else "control_or_panel_slot",
            )

    if group_order is None:
        issue("sequence_order_unverified", "review")
    else:
        if len(group_order) != len(set(group_order)) or set(group_order) != set(groups):
            raise ValueError("Group order must contain each supplied actual group exactly once.")
        for index, group in enumerate(group_order, 1):
            expected = alphabetic_code(index)
            for record_index, row in groups[group]:
                if row.command != expected:
                    issue("sequence_mismatch", index=record_index, group=group, expected=expected)
    if not complete_scope:
        issue("incomplete_scope", "review")
    errors = sum(item["level"] == "error" for item in issues)
    reviews = sum(item["level"] == "review" for item in issues)
    return {
        "status": "invalid"
        if errors
        else "needs_review"
        if reviews
        else "conforms_supplied_records",
        "records": len(rows),
        "groups": len(groups),
        "errors": errors,
        "reviews": reviews,
        "issues": issues,
        "changes": [],
        "limitations": [
            "Only supplied group/key identities and drawn-text evidence were audited.",
            "No Archicad connection, image/OCR extraction, GDL change or model write occurred.",
            "A conforming input audit is not certification of a project or its rendered plan.",
        ],
    }
