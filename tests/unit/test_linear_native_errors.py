"""Keep native failure diagnostics intact in queryable linear-dimension receipts."""

import pytest

from archicad_mcp_aberto.connection import AddOnError
from archicad_mcp_aberto.tools import hotspot_dimensions as h


@pytest.mark.anyio
async def test_rollback_stage_witnesses_and_style_are_not_discarded(monkeypatch):
    error = {
        "code": -2130313112,
        "message": "Linear dimension batch rolled back",
        "stage": "verify_witness_reference",
        "itemIndex": 0,
        "batchRolledBack": True,
        "diagnostics": {"witnessIndex": 2, "expected": {"inIndex": 1}, "actual": {"inIndex": 0}},
        "itemResponses": {"elements": []},
    }

    async def fail(*args):
        raise AddOnError("Native failure", error["code"], error)

    monkeypatch.setattr(h, "_addon", fail)
    receipt = {
        "items": [{"parameters": {}}],
        "target": {"port": 19725},
        "write_timeout_seconds": 120,
    }
    await h._dispatch(object(), receipt)
    assert receipt["native_error"] == error
    assert receipt["items"][0]["native_error"] == error
    assert receipt["items"][0]["status"] == "failed"
