import asyncio
from unittest.mock import AsyncMock

from archicad_mcp_aberto.tools import section_marker_style as style


def test_marker_style_verifies_readback_and_detects_name_change():
    guid = "2CFCF9A5-1603-4868-8C4F-F939F46D86A8"
    for after_name, status in [("Original", "verified"), ("Changed", "verification_failed")]:
        client = AsyncMock()
        client.tapir.side_effect = [
            {"executionResults": [{"success": True}]},
            {"detailsOfElements": [{"name": after_name, "id": "F01", "markerSize": 8}]},
        ]
        item = {
            "element_guid": guid,
            "before": {"name": "Original", "id": "F01", "markerSize": 5},
            "parameters": {"elementId": {"guid": guid}, "details": {"markerSize": 8}},
        }
        asyncio.run(
            style._dispatch(
                client, {"target": {"port": 19724}, "items": [item], "write_timeout_seconds": 10}
            )
        )
        assert item["status"] == status
        assert client.tapir.await_args_list[0].args[2] == {
            "elementsWithDetails": [item["parameters"]]
        }
        assert client.tapir.await_args_list[1].args[2] == {
            "elements": [{"elementId": {"guid": guid}}]
        }


def test_marker_style_accepts_json_uuid_strings():
    guid = "2CFCF9A5-1603-4868-8C4F-F939F46D86A8"
    line_type = "3CCE9397-BA72-4A86-911D-A59E54D17654"
    edit = style.MarkerStyle.model_validate({"guid": guid, "lineTypeId": line_type})
    assert str(edit.guid).upper() == guid
    assert str(edit.lineTypeId).upper() == line_type
