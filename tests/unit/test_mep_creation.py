"""Candidate contracts and fail-closed behavior; not live MEP acceptance."""

import pytest

from archicad_mcp_aberto.tools import mep_creation as m

G = "D0100F43-BE6B-4C5A-8E63-8A7CD9652954"
S = "693C6BDD-2DD4-7542-99BA-C6958B02FBE5"


def equipment(**changes):
    return dict(
        component_type="Equipment",
        library_part_guid=G,
        system_guid=S,
        position=dict(x=1.0, y=2.0, z=3.0),
        direction=dict(x=1.0, y=0.0, z=0.0),
        rotation=dict(x=0.0, y=1.0, z=0.0),
        floor_index=0,
        **changes,
    )


def test_equipment_requires_explicit_native_library_and_system():
    item = m.VentilationEquipment.model_validate(equipment())
    p = m.payload(item)
    assert p["libraryPartId"] == {"guid": G}
    assert p["mepSystemId"] == {"guid": S}
    assert p["floorIndex"] == 0 and p["type"] == "Equipment"


@pytest.mark.parametrize(
    "vector",
    [
        dict(x=0.0, y=0.0, z=0.0),
        dict(x=1.0, y=1.0, z=0.0),
        dict(x=0.0, y=1.0, z=0.0),
        dict(x=float("nan"), y=0.0, z=0.0),
    ],
)
def test_invalid_orientation_refused(vector):
    data = equipment()
    data["direction"] = vector
    with pytest.raises(ValueError):
        m.VentilationEquipment.model_validate(data)


def test_zero_length_route_refused():
    with pytest.raises(ValueError, match="1 mm"):
        m.VentilationRoute.model_validate(
            dict(
                nodes=[dict(x=0.0, y=0.0, z=3.0)] * 2,
                width=0.2,
                height=0.2,
                system_guid=S,
                layer_index=6,
                floor_index=0,
            )
        )


@pytest.mark.anyio
async def test_old_installed_capabilities_refuse_before_any_creation(monkeypatch):
    async def context(*args):
        return 19725, {"project": {"isUntitled": True}}, []

    async def state(*args):
        return {"capabilities": {"GetMEPToolDefaults": False, "GetMEPElementDetails": False}}

    monkeypatch.setattr(m.write, "_context", context)
    monkeypatch.setattr(m, "get_ventilation_creation_state", state)
    with pytest.raises(ValueError, match="No MEP write dispatched"):
        await m._plan(
            object(),
            [m.VentilationEquipment.model_validate(equipment())],
            19725,
            "create_ventilation_equipment",
        )


@pytest.mark.anyio
async def test_candidate_refuses_real_project_before_capability_or_creation(monkeypatch):
    async def context(*args):
        return 19725, {"project": {"isUntitled": False}}, []

    monkeypatch.setattr(m.write, "_context", context)
    with pytest.raises(ValueError, match="disposable"):
        await m._plan(object(), [], 19725, "create_ventilation_equipment")
