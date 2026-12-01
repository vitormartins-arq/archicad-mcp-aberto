from copy import deepcopy
from uuid import NAMESPACE_DNS, uuid5

import pytest

from archicad_mcp_aberto.tools.lighting_command_audit import (
    alphabetic_code,
    audit_lighting_commands,
)


def row(role, name, command="A", group="g1", drawn="A"):
    return {
        "element_guid": str(uuid5(NAMESPACE_DNS, name)),
        "group_id": group,
        "role": role,
        "command": command,
        "drawn_text": drawn,
        "circuit": "10",
        "product_id": "L01",
    }


@pytest.mark.parametrize(
    "position,expected",
    [(1, "A"), (26, "Z"), (27, "AA"), (28, "AB"), (52, "AZ"), (53, "BA"), (703, "AAA")],
)
def test_spreadsheet_boundaries(position, expected):
    assert alphabetic_code(position) == expected


@pytest.mark.parametrize("value", [0, -1, True, 1.0])
def test_bad_position_refused(value):
    with pytest.raises(ValueError):
        alphabetic_code(value)


@pytest.mark.parametrize("bad", ["01-A", "01A", "02-B", "10-AA", "A1", "a", " A", ""])
def test_numeric_prefixes_and_non_uppercase_rejected(bad):
    result = audit_lighting_commands([row("fixture", "lamp", bad), row("control", "key")])
    assert result["status"] == "invalid"
    assert any(i["code"] == "non_alphabetic_command" for i in result["issues"])


def test_circuit_prefix_in_drawn_text_fails_even_with_correct_command():
    result = audit_lighting_commands([row("fixture", "lamp", drawn="10-A"), row("control", "key")])
    assert result["status"] == "invalid"
    assert any(i["code"] == "non_alphabetic_drawn_text" for i in result["issues"])


def test_technical_fields_and_input_unchanged():
    records = [row("fixture", "lamp"), row("control", "key")]
    before = deepcopy(records)
    result = audit_lighting_commands(records, ["g1"], True)
    assert result["status"] == "conforms_supplied_records"
    assert records == before and records[0]["circuit"] == "10" and records[0]["product_id"] == "L01"
    assert result["changes"] == []


def test_unknown_rendering_does_not_certify_visual_result():
    result = audit_lighting_commands(
        [row("fixture", "lamp", drawn=None), row("control", "key")], ["g1"], True
    )
    assert result["status"] == "needs_review"
    assert any(i["code"] == "drawn_text_unverified" for i in result["issues"])


def test_parallel_intermediate_and_panel_repeat_same_code():
    records = [
        row("fixture", "lamp"),
        row("control", "parallel"),
        row("control", "intermediate"),
        row("panel_slot", "panel"),
    ]
    assert audit_lighting_commands(records, ["g1"], True)["status"] == "conforms_supplied_records"


def test_two_independent_groups_must_not_restart_a():
    records = [
        row("fixture", "lamp1"),
        row("control", "key1"),
        row("fixture", "lamp2", group="g2"),
        row("control", "key2", group="g2"),
    ]
    issues = audit_lighting_commands(records, ["g1", "g2"], True)["issues"]
    assert {i["code"] for i in issues} >= {"independent_groups_share_code", "sequence_mismatch"}


def test_mismatched_key_and_fixture_refused():
    result = audit_lighting_commands(
        [row("fixture", "lamp"), row("control", "key", "B", drawn="B")]
    )
    assert any(i["code"] == "group_command_mismatch" for i in result["issues"])


def test_orphan_fixture_refused_for_complete_scope():
    result = audit_lighting_commands([row("fixture", "lamp")], ["g1"], True)
    assert any(i["code"] == "orphan_group" for i in result["issues"])


def test_partial_scope_cannot_claim_project_conformance():
    result = audit_lighting_commands([row("fixture", "lamp"), row("control", "key")])
    assert result["status"] == "needs_review"


def test_multiple_keys_on_one_object_have_distinct_identity():
    records = [
        row("fixture", "l1"),
        row("fixture", "l2", "B", "g2", "B"),
        {**row("control", "same-object"), "key_id": "key1"},
        {**row("control", "same-object", "B", "g2", "B"), "key_id": "key2"},
    ]
    assert (
        audit_lighting_commands(records, ["g1", "g2"], True)["status"]
        == "conforms_supplied_records"
    )


def test_order_requires_exact_group_coverage():
    with pytest.raises(ValueError):
        audit_lighting_commands([row("fixture", "lamp")], ["unknown"], True)


def test_complete_sequence_crosses_z_to_aa_with_full_key_codes():
    records, order = [], []
    for position in range(1, 28):
        group, command = f"g{position}", alphabetic_code(position)
        order.append(group)
        records.extend(
            [
                row("fixture", f"lamp{position}", command, group, command),
                row("control", f"key{position}", command, group, command),
            ]
        )
    assert audit_lighting_commands(records, order, True)["status"] == "conforms_supplied_records"


def test_mixed_product_types_do_not_split_one_switching_group():
    records = [
        row("fixture", "lamp1"),
        {**row("fixture", "lamp2"), "product_id": "L02"},
        row("control", "key"),
    ]
    assert audit_lighting_commands(records, ["g1"], True)["status"] == "conforms_supplied_records"


@pytest.mark.anyio
async def test_mcp_auditor_registered_as_read_only_without_archicad_access():
    from archicad_mcp_aberto.server import create_server

    tool = next(
        tool
        for tool in await create_server().list_tools()
        if tool.name == "audit_lighting_commands"
    )
    assert tool.annotations.readOnlyHint is True
    assert "records" in tool.inputSchema["required"]
    assert "port" not in tool.inputSchema["properties"]
