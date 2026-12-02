"""A fake Archicad that answers like the JSON API, for tests without Archicad.

Each FakeArchicad stands for one running instance on one port. `fake_transport`
routes requests by port; ports with no instance refuse the connection, like a
real machine.
"""

from __future__ import annotations

import json
import math
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import httpx

CREATE_WALLS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "ac30_tapir170_create_walls.json").read_text(
        encoding="utf-8"
    )
)


# Official documentation/source-derived format; not a live capture.
BUILDING_MATERIALS_FIXTURE = json.loads(
    (
        Path(__file__).parents[1] / "fixtures" / "tapir170_building_materials_documented.json"
    ).read_text(encoding="utf-8")
)

# Documentation/source-derived; explicitly not a live response capture.
CREATE_SLABS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_create_slabs_documented.json").read_text(
        encoding="utf-8"
    )
)


# Documentation-derived JSON API format, not a live capture.
BOUNDING_BOXES_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "json_api_bounding_boxes_documented.json").read_text(
        encoding="utf-8"
    )
)


# Live GetDetailsOfElements capture: AC30 build 3001 BRA, Windows, Tapir 1.7.0.
CREATE_COLUMNS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_create_columns_documented.json").read_text(
        encoding="utf-8"
    )
)


# Window/Door details captured live (AC30 build 3001 BRA, Tapir 1.7.0); see the fixture.
CREATE_OPENINGS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_create_openings_documented.json").read_text(
        encoding="utf-8"
    )
)


# Tapir 1.7.0 source-derived Modify* results; explicitly not a live capture.
MODIFY_ELEMENTS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_modify_elements_documented.json").read_text(
        encoding="utf-8"
    )
)
# command -> (element type it edits, list key)
MODIFY_COMMANDS = {
    "ModifySlabs": ("Slab", "slabsWithDetails"),
    "ModifyColumns": ("Column", "columnsWithDetails"),
    "ModifyBeams": ("Beam", "beamsWithDetails"),
    "ModifyWindows": ("Window", "windowsWithDetails"),
    "ModifyDoors": ("Door", "doorsWithDetails"),
    "ModifyObjects": ("Object", "objectsWithDetails"),
    "ModifyLamps": ("Lamp", "lampsWithDetails"),  # same code as ModifyObjects in Tapir 1.7.0
    "ModifyRoofs": ("Roof", "roofsWithDetails"),
    "ModifyTexts": ("Text", "textsWithDetails"),
    "ModifyLabels": ("Label", "labelsWithDetails"),
    "ModifyMeshes": ("Mesh", "meshesData"),
    "ModifyMorphs": ("Morph", "morphsWithDetails"),
}
# Message from the Tapir 1.7.0 source (ModifyMorphs); the code is synthetic.
MORPH_MODIFY_FAILURE = {
    "success": False,
    "error": {"code": -2130313112, "message": "Failed to modify morph."},
}


# Official classification commands, from the archicad 30.3000 package; not live.
CLASSIFICATIONS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "ac30_classifications_documented.json").read_text(
        encoding="utf-8"
    )
)
# 2D drafting (lines, polylines, arcs, circles, hatches), from the Tapir 1.7.0 source.
DRAFTING_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_drafting_documented.json").read_text(
        encoding="utf-8"
    )
)
# name -> (element type, list key)
LAYERS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_layers_create_documented.json").read_text(
        encoding="utf-8"
    )
)


SELECTION_FIXTURE = json.loads(
    (
        Path(__file__).parents[1] / "fixtures" / "tapir170_selection_groups_documented.json"
    ).read_text(encoding="utf-8")
)


PROJECT_INFO_FIXTURE = json.loads(
    (
        Path(__file__).parents[1] / "fixtures" / "tapir170_project_info_favorites_documented.json"
    ).read_text(encoding="utf-8")
)

# LockElements, UnlockElements and UpdateZones; source-derived, not live captured.
LOCKS_ZONES_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_locks_zones_documented.json").read_text(
        encoding="utf-8"
    )
)
# GetAllProperties, CreatePropertyGroups, CreatePropertyDefinitions; not live captured.
PROPERTY_DEFINITIONS_FIXTURE = json.loads(
    (
        Path(__file__).parents[1] / "fixtures" / "tapir170_property_definitions_documented.json"
    ).read_text(encoding="utf-8")
)
DESIGN_OPTIONS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_design_options_documented.json").read_text(
        encoding="utf-8"
    )
)
# Navigator trees and new worksheets, details and layouts; not live captured.
DOCUMENTS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_documents_documented.json").read_text(
        encoding="utf-8"
    )
)
# Tapir type -> (propertyCollectionType, propertyValueType, propertyMeasureType), as
# PropertyTypeDictionary in PropertyCommands.cpp sets them.
PROPERTY_TYPES = {
    "number": ("Single", "Real", "Default"),
    "integer": ("Single", "Integer", "Default"),
    "string": ("Single", "String", "Default"),
    "boolean": ("Single", "Boolean", "Default"),
    "length": ("Single", "Real", "Length"),
    "area": ("Single", "Real", "Area"),
    "volume": ("Single", "Real", "Volume"),
    "angle": ("Single", "Real", "Angle"),
    "numberList": ("List", "Real", "Default"),
    "integerList": ("List", "Integer", "Default"),
    "stringList": ("List", "String", "Default"),
    "booleanList": ("List", "Boolean", "Default"),
    "lengthList": ("List", "Real", "Length"),
    "areaList": ("List", "Real", "Area"),
    "volumeList": ("List", "Real", "Volume"),
    "angleList": ("List", "Real", "Angle"),
    "singleEnum": ("SingleChoiceEnumeration", "String", "Default"),
    "multiEnum": ("MultipleChoiceEnumeration", "String", "Default"),
}


def layer_guid(index: int) -> str:
    return f"44444444-4444-4444-8444-{index:012d}"


# GetSurfaces fields (Tapir 1.7.0 source, AttributeCommands.cpp); the values are synthetic.
SURFACE_NUMBERS = (
    "ambientReflection", "diffuseReflection", "specularReflection", "transparency", "shine",
    "transparencyAttenuation", "emissionAttenuation",
)  # fmt: skip
SURFACE_COLORS = ("surfaceColor", "specularColor", "emissionColor")
SURFACE_DEFAULT = {
    "materialType": "Matte",
    "ambientReflection": 50.0, "diffuseReflection": 80.0, "specularReflection": 10.0,
    "transparency": 0.0, "shine": 1600.0, "transparencyAttenuation": 0.0,
    "emissionAttenuation": 0.0,
    "surfaceColor": {"red": 1.0, "green": 1.0, "blue": 1.0},
    "specularColor": {"red": 1.0, "green": 1.0, "blue": 1.0},
    "emissionColor": {"red": 0.0, "green": 0.0, "blue": 0.0},
    "texture": {"name": "", "rotationAngle": 0.0, "xSize": 1.0, "ySize": 1.0,
                "FillRectangle": False, "FitPicture": False, "mirrorX": False,
                "mirrorY": False, "useAlphaChannel": False,
                "alphaChannelChangesTransparency": False,
                "alphaChannelChangesSurfaceColor": False,
                "alphaChannelChangesAmbientColor": False,
                "alphaChannelChangesSpecularColor": False,
                "alphaChannelChangesDiffuseColor": False},
}  # fmt: skip


def surface_guid(index: int) -> str:
    return f"45454545-4545-4545-8545-{index:012d}"


def combination_guid(index: int) -> str:
    return f"47474747-4747-4747-8747-{index:012d}"


def folder_guid(index: int) -> str:
    return f"48484848-4848-4848-8848-{index:012d}"


# Layer folders as API.GetAttributeFolderStructure returns them (official AC30 schema from
# the archicad 30.3000 package; not live captured).
def _folder(index: int, name: str, *subfolders: dict) -> dict:
    tree: dict = {"attributeFolderId": {"guid": folder_guid(index)}, "name": name}
    tree["attributes"] = []
    if subfolders:
        tree["subfolders"] = [{"attributeFolder": f} for f in subfolders]
    return tree


LAYER_FOLDERS = _folder(
    0,
    "Camadas",
    _folder(1, "ANOTAÇÃO"),
    _folder(2, "ARQUITETURA", _folder(3, "ANT - Antigo")),
    _folder(4, "ESTRUTURA"),
)


# Rename commands of rename_items, from the Tapir 1.7.0 source; not live captured.
RENAME_COMMANDS = {
    "RenameNavigatorItem",
    "RenameFavorites",
    "UpdateClassificationSystems",
    "UpdateClassificationItems",
    "UpdatePropertyGroups",
    "UpdatePropertyDefinitions",
}
RENAME_OVERWRITES = (
    "CreateLayers",
    "CreateBuildingMaterials",
    "CreateSurfaces",
    "CreateLayerCombinations",
)


DRAFTING_COMMANDS = {
    "CreateLineElements": ("Line", "linesData"),
    "CreatePolylines": ("PolyLine", "polylinesData"),
    "CreateSplines": ("Spline", "splinesData"),
    "CreateHotspots": ("Hotspot", "hotspotsData"),
    "CreateArcs": ("Arc", "arcsData"),
    "CreateCircles": ("Circle", "circlesData"),
    "CreateHatches": ("Hatch", "hatchesData"),
}
# CreateLabels and the Label details, from the Tapir 1.7.0 source; not live.
LABELS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_create_labels_documented.json").read_text(
        encoding="utf-8"
    )
)


# CreateRoofs/CreateTexts and their details, from the Tapir 1.7.0 source; not live.
ROOFS_TEXTS_FIXTURE = json.loads(
    (
        Path(__file__).parents[1] / "fixtures" / "tapir170_create_roofs_texts_documented.json"
    ).read_text(encoding="utf-8")
)
HOTLINKS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_hotlinks_documented.json").read_text(
        encoding="utf-8"
    )
)
ATTRIBUTE_DETAILS_FIXTURE = json.loads(
    (
        Path(__file__).parents[1] / "fixtures" / "tapir170_attribute_details_documented.json"
    ).read_text(encoding="utf-8")
)


def ok(result: Any) -> dict:
    return {"succeeded": True, "result": result}


def fail(code: int, message: str) -> dict:
    return {"succeeded": False, "error": {"code": code, "message": message}}


# Not live: the GetGridElementDefaults shape of addon/Sources/GridCommands.cpp, with a
# made-up parameter list (no grid default was read from a real Archicad yet).
GRID_DEFAULTS = {
    "elementId": {"guid": "00000000-0000-0000-0000-000000000000"},
    "variation": "GREL",
    "floorIndex": 0,
    "layerIndex": 1,
    "pos": {"x": 0.0, "y": 0.0},
    "angle": 0.0,
    "length": 1.0,
    "xRatio": 1.0,
    "yRatio": 1.0,
    "useXYFixSize": False,
    "level": 0.0,
    "libInd": 12,
    "libraryPartName": "Grid Element",
    "parameters": [
        {"name": "A", "displayName": "Width", "type": "Length", "value": 1.0},
        {"name": "AC_Length", "displayName": "Length", "type": "Length", "value": 1.0},
        {"name": "AC_MarkerText", "displayName": "Marker Text", "type": "String", "value": "1"},
        {"name": "AC_BubbleBoth", "displayName": "Both Ends", "type": "Boolean", "value": 0.0},
        {"name": "AC_BubbleSize", "displayName": "Bubble Size", "type": "Length", "value": 0.01},
        {
            "name": "AC_Points",
            "displayName": "Points",
            "type": "Length",
            "dimension1": 2,
            "dimension2": 2,
        },
        {"name": "AC_Pen", "displayName": "Pen", "type": "Dictionary"},
    ],
}


DEFAULT_HOTSPOTS = {
    "floorIndex": 0,
    "hotspots": [
        {"neigId": 13, "inIndex": 1, "x": 0.0, "y": 0.0, "z": 0.0},
        {"neigId": 13, "inIndex": 2, "x": 1.0, "y": 0.0, "z": 0.0},
    ],
}


@dataclass
class FakeArchicad:
    port: int
    version: int = 29
    build: int = 3000
    language: str = "BRA"
    project_name: str = "Projeto teste"
    tapir_version: str | None = "1.7.0"
    busy: bool = False
    elements: dict[str, str] = field(default_factory=dict)  # guid -> type
    selection: list[str] = field(default_factory=list)
    properties: dict[str, str] = field(default_factory=dict)  # guid -> name
    property_definitions: dict[str, dict] = field(default_factory=dict)
    stories: list[dict] = field(
        default_factory=lambda: [{"index": 0, "name": "Térreo", "level": 0.0}]
    )
    details: dict[str, dict] = field(default_factory=dict)
    create_errors: dict[int, dict] = field(default_factory=dict)
    lose_create_response: bool = False
    building_materials: dict[str, dict] = field(default_factory=dict)
    # Composites in the GetComposites shape (Tapir 1.7.0 source); synthetic, not live.
    composites: dict[str, dict] = field(
        default_factory=lambda: {
            "C0C0C0C0-0000-4000-8000-000000000001": {
                "attributeId": {"guid": "C0C0C0C0-0000-4000-8000-000000000001"},
                "index": 3,
                "name": "Alvenaria 14cm com Reboco",
                "useWith": ["Wall"],
                "skins": [
                    {"type": "Finish", "framePen": 1, "thickness": 0.02},
                    {"type": "Core", "framePen": 1, "thickness": 0.1},
                    {"type": "Finish", "framePen": 1, "thickness": 0.02},
                ],
            },
            "C0C0C0C0-0000-4000-8000-000000000002": {
                "attributeId": {"guid": "C0C0C0C0-0000-4000-8000-000000000002"},
                "index": 4,
                "name": "Laje Composta 20",
                "useWith": ["Slab"],
                "skins": [{"type": "Core", "framePen": 1, "thickness": 0.2}],
            },
        }
    )
    surfaces: dict[int, str] = field(
        default_factory=lambda: {1: "Pintura Branca", 2: "Concreto Aparente"}
    )
    surface_details: dict[str, dict] = field(default_factory=dict)  # GUID -> GetSurfaces row
    operation_profiles: dict[str, dict] = field(default_factory=dict)
    mep_systems: dict[str, str] = field(default_factory=dict)
    surface_type_ignored: bool = False
    # Line types in the GetAttributesByType shape (Tapir 1.7.0 source); synthetic.
    line_types: list[dict] = field(
        default_factory=lambda: [
            {"attributeId": {"guid": "11E11E11-0000-4000-8000-000000000002"}, "index": 2,
             "name": "Tracejada"},
            {"attributeId": {"guid": "11E11E11-0000-4000-8000-000000000001"}, "index": 1,
             "name": "Linha Contínua"},
        ]
    )  # fmt: skip
    # Design options, mutable copies of the documented fixture (Tapir 1.7.0 source).
    do_sets: list[dict] = field(default_factory=lambda: deepcopy(DESIGN_OPTIONS_FIXTURE["sets"]))
    do_options: list[dict] = field(
        default_factory=lambda: deepcopy(DESIGN_OPTIONS_FIXTURE["options"])
    )
    do_combinations: list[dict] = field(
        default_factory=lambda: deepcopy(DESIGN_OPTIONS_FIXTURE["combinations"])
    )
    # Hotlink nodes in the GetHotlinks shape (Tapir 1.7.0 ProjectCommands.cpp); synthetic.
    hotlink_nodes: list[dict] = field(default_factory=list)
    # list_hotlinks tests: answer GetHotlinks from the source-derived fixture instead.
    hotlinks_fixture: bool = False
    missing_hotlink_files: set[str] = field(default_factory=set)
    # Solid operations and trims (Tapir 1.7.0 SolidElementOperationCommands.cpp).
    solid_links: dict[tuple[str, str], dict] = field(default_factory=dict)  # (target, op)
    element_trims: dict[tuple[str, str], str] = field(default_factory=dict)  # (elem, roof)
    solid_link_flags_ignored: bool = False  # links created without the flags
    trim_refused: bool = False
    remove_ignored: bool = False  # Remove* answers success but keeps the link or trim
    # element guid -> design option guid (GetDesignOptionForElements / MoveElements...).
    do_members: dict[str, str] = field(
        default_factory=lambda: {
            element: option
            for option, elements in DESIGN_OPTIONS_FIXTURE["elements_by_option"].items()
            for element in elements
        }
    )
    move_to_option_ignored: bool = False  # answers success without relinking
    design_option_errors: dict[str, dict] = field(default_factory=dict)  # name -> error row
    combination_drops_options: bool = False  # Tapir ignores SetActiveOptionsInCombination
    # SetStories (Tapir 1.7.0 ProjectCommands.cpp): refuse it, or keep a story off level.
    set_stories_error: dict | None = None
    set_stories_level_drift: float = 0.0
    # CreateDrawings: layout database guid -> Drawing guids on it (Tapir 1.7.0 source).
    layout_drawings: dict[str, list[str]] = field(default_factory=dict)
    updated_drawings: list[str] = field(default_factory=list)
    update_drawings_refused: bool = False
    drawing_lost: bool = False  # CreateDrawings answers a GUID the layout does not list
    # CreateComposites: Archicad keeps this skin thickness instead (verification test).
    composite_thickness_stored: float | None = None
    classification_data: dict = field(default_factory=lambda: deepcopy(CLASSIFICATIONS_FIXTURE))
    # Renames (rename_items): refuse items by position, answer success without renaming,
    # or lose the answer after renaming.
    rename_errors: dict[int, dict] = field(default_factory=dict)
    rename_ignored: bool = False
    lose_rename_response: bool = False
    # Archicad refuses the whole rename call (succeeded: false), as for a schema error.
    rename_call_refused: bool = False
    # index -> {"name", "layers": {layer index: state overrides}}; GetLayerCombinations and
    # CreateLayerCombinations from the Tapir 1.7.0 source, not live captured.
    layer_combinations: dict[int, dict] = field(
        default_factory=lambda: {
            1: {"name": "0ª ETAPA | (3D) ARCHICAD", "layers": {}},
            2: {"name": "1ª ETAPA | CADASTRO", "layers": {1: {"isHidden": True}}},
        }
    )
    # Simulate an Archicad that resets layer states when a combination is renamed.
    combination_reset_on_rename: bool = False
    attribute_folders: dict[str, dict] = field(
        default_factory=lambda: {"Layer": deepcopy(LAYER_FOLDERS)}
    )
    layers: dict[int, str | None] = field(default_factory=lambda: {1: "Walls"})
    # layer index -> {"isHidden", "isLocked", "isWireframe", "intersectionGroupNr"}
    layer_flags: dict[int, dict] = field(default_factory=dict)
    layer_create_errors: dict[int, dict] = field(default_factory=dict)
    layer_move_errors: dict[int, dict] = field(default_factory=dict)
    layer_move_ignored: bool = False
    lose_layer_response: bool = False
    # group guid -> member element guids; highlight is the last HighlightElements request.
    groups: dict[str, list[str]] = field(default_factory=dict)
    group_create_errors: dict[int, dict] = field(default_factory=dict)
    lose_group_response: bool = False
    select_refused: set[str] = field(default_factory=set)
    highlight: dict | None = None
    project_info: list[dict] = field(
        default_factory=lambda: deepcopy(PROJECT_INFO_FIXTURE["fields"])
    )
    project_info_refused: set[str] = field(default_factory=set)
    project_info_ignored: bool = False
    lose_project_info_response: bool = False
    # element guid -> favorite names applied, in order
    applied_favorites: dict[str, list[str]] = field(default_factory=dict)
    favorite_layers: dict[str, int] = field(default_factory=dict)  # favorite -> layer index
    lose_favorite_response: bool = False
    # LockElements/UnlockElements: refuse the whole batch, answer success without
    # changing anything, or lose the answer after acting.
    property_groups: list[dict] = field(
        default_factory=lambda: deepcopy(PROPERTY_DEFINITIONS_FIXTURE["propertyGroups"])
    )
    custom_properties: list[dict] = field(
        default_factory=lambda: deepcopy(PROPERTY_DEFINITIONS_FIXTURE["properties"])
    )
    property_group_errors: dict[int, dict] = field(default_factory=dict)
    property_create_errors: dict[int, dict] = field(default_factory=dict)
    property_drops_availability: bool = False  # store without availability (mismatch test)
    lose_property_definition_response: bool = False
    navigator_move_ignored: bool = False
    navigator_trees: dict[str, dict] = field(
        default_factory=lambda: deepcopy(DOCUMENTS_FIXTURE["trees"])
    )
    # navigator item guid -> database guid
    nav_databases: dict[str, str] = field(
        default_factory=lambda: dict(DOCUMENTS_FIXTURE["databases"])
    )
    document_errors: dict[int, dict] = field(default_factory=dict)
    document_stored_name: str | None = None  # store this name instead (mismatch test)
    lose_document_response: bool = False
    lock_refused: bool = False
    lock_ignored: bool = False
    lose_lock_response: bool = False
    # UpdateZones requests received, and how the next one answers.
    zone_updates: list[dict] = field(default_factory=list)
    zone_update_refused: bool = False
    lose_zone_update_response: bool = False
    lose_slab_response: bool = False
    lose_zone_response: bool = False
    lose_beam_response: bool = False
    lose_column_response: bool = False
    lose_object_response: bool = False
    lose_opening_response: bool = False
    favorites: dict[str, list[str]] = field(
        default_factory=lambda: deepcopy({"Window": ["Janela padrão"], "Door": ["Porta padrão"]})
    )
    # favoriteName on CreateWalls/Slabs/Columns/Beams (Tapir 1.7.0 source: the favorite
    # is applied to the tool defaults, then the given fields override it). Not live.
    # name -> {"defaults": payload fields it sets, "details": detail fields it sets}.
    favorite_settings: dict[str, dict] = field(default_factory=dict)
    # Library part names CreateObjects can find; any other name fails that item.
    library_inventory: list[dict] | None = None
    library_skipped_count: int = 0
    library_parts: set[str] = field(default_factory=lambda: {"Mesa Retangular 30"})
    lamp_parts: set[str] = field(default_factory=lambda: {"Pendente 01"})  # Lamp parts
    # Zone categories in the GetZoneCategories shape (Tapir 1.7.0 source); synthetic.
    zone_categories: dict[str, dict] = field(
        default_factory=lambda: {
            "5C5C5C5C-0000-4000-8000-000000000001": {
                "attributeId": {"guid": "5C5C5C5C-0000-4000-8000-000000000001"},
                "index": "1",
                "name": "Área",
                "categoryCode": "AR",
                "color": {"red": 1.0, "green": 1.0, "blue": 1.0},
                "stampName": "Carimbo de Zona 30",
            }
        }
    )
    profiles: dict[str, dict] = field(
        default_factory=lambda: {
            "56565656-5656-4656-8656-000000000001": {
                "attributeId": {"guid": "56565656-5656-4656-8656-000000000001"},
                "index": "1",
                "name": "Rectangular 20x40",
                "wallType": True,
                "beamType": True,
                "coluType": True,
                "handrailType": False,
                "otherGDLObjectType": False,
            }
        }
    )
    zone_category_code_stored: str | None = None  # Archicad keeps this code instead
    lose_delete_response: bool = False
    delete_ignored: bool = False
    delete_errors: dict[int, dict] = field(default_factory=dict)
    locked_elements: set[str] = field(default_factory=set)
    modify_wall_errors: dict[int, dict] = field(default_factory=dict)
    modify_wall_ignored: bool = False
    lose_modify_wall_response: bool = False
    # ModifySlabs/Columns/Beams/Windows/Doors/Objects
    modify_errors: dict[int, dict] = field(default_factory=dict)
    modify_ignored: bool = False
    lose_modify_response: bool = False
    lose_roof_response: bool = False
    # Roof tool default; a Composite default keeps its own thickness (0.30 m live, 13/10).
    roof_default_structure: str = "Basic"
    lose_text_response: bool = False
    lose_label_response: bool = False
    lose_drafting_response: bool = False
    # Shift every created 2D box by this much in x (verification tests).
    drafting_coordinate_shift: float = 0.0
    # Archicad stores what it is given unless told otherwise (verification tests).
    text_stored_as: str | None = None
    # (element guid, system guid) -> item guid; a missing pair is unclassified.
    classifications: dict[tuple[str, str], str] = field(default_factory=dict)
    classification_set_errors: dict[int, dict] = field(default_factory=dict)
    classification_ignored: bool = False
    lose_classification_response: bool = False
    classification_children_dropped: bool = False  # nested items silently not made
    gdl_parameters: dict[str, list] = field(default_factory=dict)
    gdl_errors: dict[int, dict] = field(default_factory=dict)
    gdl_ignored: bool = False
    lose_gdl_response: bool = False
    # Window/Door marker parameters, guid -> rows (Tapir 1.7.1+ source; not live captured).
    marker_parameters: dict[str, list] = field(default_factory=dict)
    lose_marker_response: bool = False
    marker_refused: set[str] = field(default_factory=set)  # SetMarker fails for these
    # Stand-in for a parameter script: f(guid, rows) runs after each GDL write/script run.
    gdl_script: Any = None
    run_script_calls: list[list[str]] = field(default_factory=list)
    lose_rotate_response: bool = False
    rotate_errors: dict[int, dict] = field(default_factory=dict)
    rotate_ignored: bool = False
    lose_move_response: bool = False
    move_errors: dict[int, dict] = field(default_factory=dict)
    move_ignored: bool = False  # report success without moving (verification test)
    # (element guid, property guid) -> {"type", "status", "value"}; default is a text "x".
    property_values: dict[tuple[str, str], dict] = field(default_factory=dict)
    read_only_properties: set[str] = field(default_factory=set)
    property_set_errors: dict[int, dict] = field(default_factory=dict)
    property_set_ignored: bool = False
    cut_fills: dict[str, list] = field(default_factory=dict)  # guid -> polygons
    bounding_boxes_2d: dict[str, dict] = field(default_factory=dict)
    bounding_boxes_3d: dict[str, dict] = field(default_factory=dict)
    stair_box_drop: float = 0.0  # metres the created stair's 3D box sits below its base
    hosted_openings: dict[str, list[str]] = field(default_factory=dict)
    calls: list[str] = field(default_factory=list)
    command_requests: list[dict] = field(default_factory=list)
    tapir_calls: list[str] = field(default_factory=list)
    tapir_requests: list[dict] = field(default_factory=list)

    # IssueCommands.cpp tag 1.7.0; source-derived, not captured live.
    issues: dict[str, dict] = field(
        default_factory=lambda: {
            r["issueId"]["guid"]: deepcopy(r) for r in ISSUES_FIXTURE["get_issues"]["issues"]
        }
    )
    issue_attachments: dict[str, set[str]] = field(default_factory=dict)
    issue_errors: dict[str, dict[int, dict]] = field(default_factory=dict)
    issue_ignored: set[str] = field(default_factory=set)
    lose_issue_response_at: int | None = None

    publisher_sets: dict[str, dict] = field(
        default_factory=lambda: deepcopy(NAVIGATOR_FIXTURE["publisher_sets"])
    )

    lose_mesh_response: bool = False
    mesh_base_shift: float = 0.0
    morph_box_shift: float = 0.0
    morph_open_body: bool = False
    dimension_floor_shift: int = 0
    dimension_witness_shift: float = 0.0  # Archicad reports witness points moved in x
    dimension_data: dict[str, dict] = field(default_factory=dict)  # GetDimensionData rows
    project_resources_fixture: bool = False  # GetDimensionData from the documented fixture
    element_structure_fixture: bool = False  # GetElementTrims/GetSolidElementLinks fixture
    opening_unhosted: bool = False
    connected_error: bool = False

    view_settings: dict[str, dict] = field(
        default_factory=lambda: deepcopy(VIEW_SETTINGS_FIXTURE["views"])
    )
    view_settings_errors: dict[int, dict] = field(default_factory=dict)
    view_settings_ignored: bool = False
    view_settings_reset_pen_set: bool = False
    view_settings_change_layers: bool = False
    lose_view_settings_response: bool = False

    layer_settings_errors: dict[int, dict] = field(default_factory=dict)
    layer_settings_ignored: bool = False
    lose_layer_settings_response: bool = False
    layer_combination_read_errors: dict[int, dict] = field(default_factory=dict)
    section_stored_name: str | None = None  # Project Map shows this name instead
    section_wrong_floor: bool = False
    lose_section_response: bool = False
    updated_favorites: list[dict] = field(default_factory=list)
    # CreateFavoritesFromElements: names Archicad refuses, and a name listed back instead.
    favorite_create_refused: set[str] = field(default_factory=set)
    favorite_stored_name: str | None = None
    created_favorites: list[dict] = field(default_factory=list)
    lose_favorite_create_response: bool = False
    # Attribute property values as display text, keyed by (attribute guid, property guid).
    attribute_property_values: dict[tuple[str, str], str] = field(default_factory=dict)
    attribute_property_refused: set[str] = field(default_factory=set)  # values refused
    attribute_property_stored: str | None = None  # Archicad keeps this text instead
    lose_attribute_property_response: bool = False
    # Keynote tree in GetKeynoteTree shape (Tapir 1.7.0 source; not live captured).
    keynotes: dict = field(default_factory=lambda: {"foldersInRoot": [], "itemsInRoot": []})
    keynote_stored_title: str | None = None  # Archicad keeps this title instead
    lose_keynote_response: bool = False
    shown_story: int = 0  # the story Archicad shows; keynote labels land there
    keynote_label_shift: float = 0.0  # Archicad moves new keynote labels by this in x

    issue_comments: dict[str, list[dict]] = field(default_factory=dict)

    # Built-in property ids for API.GetPropertyIds, by nonLocalizedName.
    builtin_property_ids: dict[str, str] = field(default_factory=dict)
    # (group, name) -> GUID for GetPropertyIds with UserDefined localizedName.
    user_property_ids: dict[tuple[str, str], str] = field(default_factory=dict)
    # Our own add-on (addon/, namespace ArchicadMcpAberto). Response shapes follow the
    # add-on source and the live runs of 21-22/10/2026 on Archicad 30 build 3001.
    own_addon_loaded: bool = True
    # get_attribute_details tests: answer the eight detail commands from one fixture row.
    attribute_details_fixture: bool = False
    own_addon_calls: list[str] = field(default_factory=list)
    own_addon_requests: list[dict] = field(default_factory=list)
    own_addon_errors: set[str] = field(default_factory=set)  # commands that fail
    # Shapes of addon/Sources/DimensionCommands.cpp; not a live capture.
    element_hotspots: dict[str, dict] = field(default_factory=dict)
    dimension_favorites: dict[str, dict] = field(default_factory=lambda: {"COTA": {}})
    dimension_text_differences: list[str] = field(default_factory=list)
    dimension_settings_override: dict = field(default_factory=dict)
    dimension_moves_witness: str | None = None
    dimension_drops_witness: bool = False
    created_dimensions: dict[str, dict] = field(default_factory=dict)
    # GetSectionCutElements rows per Project Map item GUID; shapes of DimensionCommands.cpp.
    section_cuts: dict[str, list[dict]] = field(default_factory=dict)
    section_cut_needs_rebuild: bool = False
    section_dimension_shift: float = 0.0  # Archicad moves read-back witness points by this in y
    saved_story_views: list[dict] = field(default_factory=list)
    story_view_ignored: set[str] = field(default_factory=set)  # SaveStoryView keys dropped
    grid_elements: dict[str, dict] = field(default_factory=dict)  # guid -> GetGridElements row
    grid_ignored: set[str] = field(default_factory=set)  # parameters CreateGridElements drops
    grid_create_errors: dict[int, dict] = field(default_factory=dict)  # item -> error
    camera_3d: dict = field(
        default_factory=lambda: {
            "isPerspective": True,
            "linkedToCamera": False,
            "camera": {"x": 0.0, "y": -10.0, "z": 1.6},
            "target": {"x": 0.0, "y": 0.0, "z": 1.6},
            "viewCone": math.radians(60),
            "rollAngle": 0.0,
            "distance": 10.0,
            "azimuth": math.pi / 2,
            "twoPointPerspective": False,
        }
    )
    cut_3d: dict = field(default_factory=lambda: {"enabled": False, "planes": []})
    saved_3d_views: list[dict] = field(default_factory=list)
    saved_cameras: list[dict] = field(default_factory=list)
    project_map_names: dict[str, str] = field(default_factory=dict)  # item guid -> name

    def __post_init__(self):
        # Preserve the existing ProjectMap/LayoutBook fake and add the two other maps.
        for map_id, tree in NAVIGATOR_FIXTURE["trees"].items():
            self.navigator_trees.setdefault(map_id, deepcopy(tree))

    def handle(self, body: dict) -> dict:
        command = body.get("command", "")
        params = body.get("parameters", {})
        self.calls.append(command)
        self.command_requests.append(deepcopy(body))
        if self.busy:
            return fail(4001, "Invalid program status (ongoing user input)")
        if command == "API.IsAddOnCommandAvailable":
            probe = params.get("addOnCommandId", {})
            return ok(
                {
                    "isAvailable": self.own_addon_loaded
                    and probe.get("commandNamespace") == "ArchicadMcpAberto"
                    and probe.get("commandName") in {"RenameAttributes", "Get3DCamera"}
                }
            )
        if command == "API.GetAttributesByType" and params["attributeType"] == "OperationProfile":
            return ok(
                {"attributeIds": [{"attributeId": {"guid": g}} for g in self.operation_profiles]}
            )
        if command == "API.GetOperationProfileAttributes":
            return ok(
                {
                    "attributes": [
                        {"operationProfileAttribute": deepcopy(self.operation_profiles[g])}
                        if (g := row["attributeId"]["guid"]) in self.operation_profiles
                        else {"error": {"code": -1, "message": "Unknown operation profile"}}
                        for row in params["attributeIds"]
                    ]
                }
            )
        if command == "API.GetProductInfo":
            return ok(
                {"version": self.version, "buildNumber": self.build, "languageCode": self.language}
            )
        if command == "API.GetAttributeFolderStructure":
            tree = self.attribute_folders.get(params["attributeType"])
            if tree is None:
                return fail(-2130313112, "No folders for this attribute type")
            return ok({"attributeFolder": deepcopy(tree)})
        if command == "API.RenameAttributeFolders":
            results = []
            for position, row in enumerate(params["attributeFolderParametersList"]):
                guid = row["attributeFolderId"]["guid"]
                stack = list(self.attribute_folders.values())
                folder = None
                while stack and folder is None:
                    node = stack.pop()
                    if node["attributeFolderId"]["guid"] == guid:
                        folder = node
                    stack += [c["attributeFolder"] for c in node.get("subfolders", [])]
                if position in self.rename_errors or folder is None:
                    error = self.rename_errors.get(position, {"code": -1, "message": "Failed."})
                    results.append({"success": False, "error": deepcopy(error)})
                    continue
                if not self.rename_ignored:
                    folder["name"] = row["newName"]
                results.append({"success": True})
            return ok({"executionResults": results})
        if command in {"API.Get2DBoundingBoxes", "API.Get3DBoundingBoxes"}:
            dimension = "2D" if command == "API.Get2DBoundingBoxes" else "3D"
            configured = self.bounding_boxes_2d if dimension == "2D" else self.bounding_boxes_3d
            default = BOUNDING_BOXES_FIXTURE[dimension.lower()][f"boundingBoxes{dimension}"][0]
            out = []
            for element in params["elements"]:
                guid = element["elementId"]["guid"]
                row = configured.get(
                    guid, default if guid in self.elements else BOUNDING_BOXES_FIXTURE["error"]
                )
                out.append(deepcopy(row))
            return ok({f"boundingBoxes{dimension}": out})
        if command == "API.GetAllElements":
            return ok({"elements": [self._id(g) for g in self.elements]})
        if command == "API.GetElementsByType":
            kind = params["elementType"]
            return ok({"elements": [self._id(g) for g, t in self.elements.items() if t == kind]})
        if command == "API.GetSelectedElements":
            return ok({"elements": [self._id(g) for g in self.selection]})
        if command == "API.GetAllPropertyIds":
            return ok({"propertyIds": [{"propertyId": {"guid": g}} for g in self.properties]})
        if command == "API.GetDetailsOfProperties":
            out = []
            for p in params["properties"]:
                g = p["propertyId"]["guid"]
                if g not in self.properties:
                    # Error row shape assumed from the JSON API docs; not live captured.
                    out.append({"error": {"code": 4006, "message": "Property not found"}})
                    continue
                # Key layout seen live on AC30 build 3001 (propertyId.guid, not "guid").
                definition = {"propertyId": {"guid": g}, "name": self.properties[g]}
                definition.update(deepcopy(self.property_definitions.get(g, {})))
                if g in self.read_only_properties:
                    definition["isEditable"] = False
                out.append({"propertyDefinition": definition})
            return ok({"propertyDefinitions": out})
        if command == "API.GetPropertyValuesOfElements":
            rows = []
            for e in params["elements"]:
                g = e["elementId"]["guid"]
                if g not in self.elements:
                    rows.append({"error": {"code": 4002, "message": "Element not found"}})
                else:
                    rows.append(
                        {
                            "propertyValues": [
                                {
                                    "propertyValue": deepcopy(
                                        self.property_values.get(
                                            (g, p["propertyId"]["guid"]),
                                            {"type": "string", "status": "normal", "value": "x"},
                                        )
                                    )
                                }
                                for p in params["properties"]
                            ]
                        }
                    )
            return ok({"propertyValuesForElements": rows})
        if command == "API.SetPropertyValuesOfElements":
            # Shape from the official JSON API documentation; not a live capture.
            results = []
            for index, entry in enumerate(params["elementPropertyValues"]):
                g, p = entry["elementId"]["guid"], entry["propertyId"]["guid"]
                if index in self.property_set_errors:
                    results.append(deepcopy(self.property_set_errors[index]))
                elif g not in self.elements:
                    error = {"code": 4002, "message": "Element not found"}
                    results.append({"success": False, "error": error})
                else:
                    if not self.property_set_ignored:
                        self.property_values[(g, p)] = deepcopy(entry["propertyValue"])
                    results.append({"success": True})
            return ok({"executionResults": results})
        if command == "API.GetAllClassificationSystems":
            return ok(deepcopy(self.classification_data["systems"]))
        if command == "API.GetAllClassificationsInSystem":
            tree = self.classification_data["items"].get(params["classificationSystemId"]["guid"])
            if tree is None:
                return fail(4013, "Classification system not found")
            return ok(deepcopy(tree))
        if command == "API.GetClassificationsOfElements":
            rows = []
            for e in params["elements"]:
                g = e["elementId"]["guid"]
                if g not in self.elements:
                    rows.append(deepcopy(CLASSIFICATIONS_FIXTURE["element_error"]))
                    continue
                ids = []
                for s in params["classificationSystemIds"]:
                    system = s["classificationSystemId"]["guid"]
                    identifier = {"classificationSystemId": {"guid": system}}
                    if (g, system) in self.classifications:
                        identifier["classificationItemId"] = {
                            "guid": self.classifications[(g, system)]
                        }
                    ids.append({"classificationId": identifier})
                rows.append({"classificationIds": ids})
            return ok({"elementClassifications": rows})
        if command == "API.SetClassificationsOfElements":
            results = []
            for index, entry in enumerate(params["elementClassifications"]):
                g = entry["elementId"]["guid"]
                identifier = entry["classificationId"]
                system = identifier["classificationSystemId"]["guid"]
                if index in self.classification_set_errors:
                    results.append(deepcopy(self.classification_set_errors[index]))
                elif g not in self.elements:
                    results.append(
                        {"success": False, **deepcopy(CLASSIFICATIONS_FIXTURE["element_error"])}
                    )
                else:
                    if not self.classification_ignored:
                        if "classificationItemId" in identifier:
                            item = identifier["classificationItemId"]["guid"]
                            self.classifications[(g, system)] = item
                        else:
                            self.classifications.pop((g, system), None)
                    results.append({"success": True})
            return ok({"executionResults": results})
        if command == "API.GetPropertyIds":
            # Shape from the official JSON API documentation; built-in names seen live.
            rows = []
            for p in params["properties"]:
                if p.get("type") == "UserDefined":
                    guid = self.user_property_ids.get(tuple(p.get("localizedName", [])))
                else:
                    guid = self.builtin_property_ids.get(p.get("nonLocalizedName", ""))
                if guid is None:
                    rows.append({"error": {"code": 4006, "message": "Property not found"}})
                else:
                    rows.append({"propertyId": {"guid": guid}})
            return ok({"properties": rows})
        if command == "API.ExecuteAddOnCommand":
            if params["addOnCommandId"]["commandNamespace"] == "ArchicadMcpAberto":
                return self._own_addon(params)
            return self._tapir(params)
        return fail(4000, f"Unknown command {command}")

    def _keynote_item(self, guid: str) -> dict | None:
        stack = [self.keynotes]
        while stack:
            node = stack.pop()
            for row in node.get("items", node.get("itemsInRoot", [])):
                if row["keynoteItemId"]["guid"].upper() == guid.upper():
                    return row
            stack.extend(node.get("subFolders", node.get("foldersInRoot", [])))
        return None

    def _keynote_folder(self, guid: str | None) -> dict | None:
        """The folder row with this GUID, the root for None, or None when missing."""
        if guid is None:
            return self.keynotes
        stack = list(self.keynotes["foldersInRoot"])
        while stack:
            row = stack.pop()
            if row["keynoteFolderId"]["guid"] == guid:
                return row
            stack.extend(row["subFolders"])
        return None

    def _nav_items(self, map_id: str) -> list[dict]:
        out, stack = [], [self.navigator_trees[map_id]]
        while stack:
            node = stack.pop()
            out.append(node)
            stack += [c["navigatorItem"] for c in reversed(node.get("children", []))]
        return out  # depth first, in tree order

    def _create_documents(self, name: str, args: dict) -> list[dict]:
        key, kind, map_id = {
            "CreateWorksheets": ("worksheetsData", "WorksheetDrawingItem", "ProjectMap"),
            "CreateDetails": ("detailsData", "DetailDrawingItem", "ProjectMap"),
            "CreateLayout": ("layoutsData", "LayoutItem", "LayoutBook"),
        }[name]
        out = []
        for position, data in enumerate(args[key]):
            if position in self.document_errors:
                out.append(deepcopy(self.document_errors[position]))
                continue
            if name == "CreateLayout":
                # The MCP always names the master by navigator ID, never by name.
                assert "masterLayoutName" not in data
                master = data["masterNavigatorItemId"]["guid"]
                masters = [
                    n["navigatorItemId"]["guid"]
                    for n in self._nav_items("LayoutBook")
                    if n["type"] == "MasterLayoutItem"
                ]
                if master not in masters:
                    out.append(deepcopy(DOCUMENTS_FIXTURE["layout_failed"]))
                    continue
            nav, database = str(uuid4()).upper(), str(uuid4()).upper()
            parent = self.navigator_trees[map_id]
            if "parentNavigatorItemId" in data:
                wanted = data["parentNavigatorItemId"]["guid"]
                parent = next(
                    n for n in self._nav_items_of(parent) if n["navigatorItemId"]["guid"] == wanted
                )
            parent.setdefault("children", []).append(
                {
                    "navigatorItem": {
                        "navigatorItemId": {"guid": nav},
                        "type": kind,
                        "name": self.document_stored_name
                        or data.get("name", data.get("layoutName")),
                        "prefix": "",
                        "uiId": data.get("referenceId", ""),
                        "customUiId": False,
                        "customName": False,
                        "isIndependent": name != "CreateLayout",
                    }
                }
            )
            self.nav_databases[nav] = database
            out.append({"databaseId": {"guid": database}})
        return out

    def _create_property(self, definition: dict) -> dict:
        # Like Tapir 1.7.0: the schema requires these keys; a missing group fails the item.
        assert {"name", "description", "type", "isEditable", "availability", "group"} <= set(
            definition
        )
        group_guid = definition["group"]["propertyGroupId"]["guid"]
        group = next(
            (g for g in self.property_groups if g["propertyGroupId"]["guid"] == group_guid), None
        )
        if group is None:
            return deepcopy(PROPERTY_DEFINITIONS_FIXTURE["property_failed"])
        collection, value_type, measure = PROPERTY_TYPES[definition["type"]]
        options = [
            {
                "enumValue": {
                    "displayValue": e["enumValue"]["displayValue"],
                    "guid": str(uuid4()).upper(),
                }
            }
            for e in definition.get("possibleEnumValues", [])
        ]
        guid = str(uuid4()).upper()
        row = {
            "propertyId": {"guid": guid},
            "propertyType": "Custom",
            "propertyGroupName": group["name"],
            "propertyName": definition["name"],
            "propertyCollectionType": collection,
            "propertyValueType": value_type,
            "propertyMeasureType": measure,
            "propertyIsEditable": definition["isEditable"],
            "isExpressionBased": False,
            "propertyGroupId": {"guid": group_guid},
            "propertyDescription": definition["description"],
            "availability": []
            if self.property_drops_availability
            else deepcopy(definition["availability"]),
        }
        if options:
            row["possibleEnumValues"] = options
        default = definition.get("defaultValue", {}).get("basicDefaultValue")
        if default:
            value = default["value"]
            if definition["type"] in ("singleEnum", "multiEnum"):
                ids = value if isinstance(value, list) else [{"enumValueId": value}]
                names = [i["enumValueId"]["displayValue"] for i in ids]
                chosen = [o for o in options if o["enumValue"]["displayValue"] in names]
                row["defaultEnumValueIds"] = [{"guid": o["enumValue"]["guid"]} for o in chosen]
                row["defaultValueDisplay"] = "; ".join(names)
            else:
                row["defaultValueDisplay"] = str(value)
        self.custom_properties.append(row)
        return {"propertyId": {"guid": guid}}

    def _on_locked_layer(self, guid: str) -> bool:
        layer = self.details.get(guid, {}).get("layerIndex")
        return self.layer_flags.get(layer, {}).get("isLocked") is True

    def _issues(self, name: str, args: dict) -> dict:
        if name == "GetIssues":
            return ok({"addOnCommandResponse": {"issues": list(deepcopy(self.issues).values())}})
        guid = args.get("issueId", {}).get("guid")
        if name == "GetElementsAttachedToIssue":
            if guid not in self.issues:
                return ok(
                    {
                        "addOnCommandResponse": {
                            "error": {
                                "code": -1,
                                "message": "Failed to retrieve attached elements.",
                            }
                        }
                    }
                )
            assert args["type"] == "Highlight"
            return ok(
                {
                    "addOnCommandResponse": {
                        "elements": [
                            self._id(g) for g in sorted(self.issue_attachments.get(guid, set()))
                        ]
                    }
                }
            )
        position = self.tapir_calls.count(name) - 1
        error = self.issue_errors.get(name, {}).get(position)
        if error is not None:
            return ok({"addOnCommandResponse": deepcopy(error)})
        if name == "CreateIssue":
            new_guid = str(uuid4()).upper()
            if name not in self.issue_ignored:
                row = deepcopy(ISSUES_FIXTURE["get_issues"]["issues"][0])
                row.update(
                    issueId={"guid": new_guid}, name=args["name"], tagText=args.get("tagText", "")
                )
                self.issues[new_guid] = row
            return ok({"addOnCommandResponse": {"issueId": {"guid": new_guid}}})
        assert name == "AttachElementsToIssue" and args["type"] == "Highlight"
        guids = [r["elementId"]["guid"] for r in args["elements"]]
        if guid not in self.issues or any(g not in self.elements for g in guids):
            return ok({"addOnCommandResponse": deepcopy(ISSUES_FIXTURE["attach_error"])})
        if name not in self.issue_ignored:
            self.issue_attachments.setdefault(guid, set()).update(guids)
        return ok({"addOnCommandResponse": deepcopy(ISSUES_FIXTURE["attach_elements"])})

    def _grid(self, name: str, args: dict) -> dict:
        # Not live: shaped from addon/Sources/GridCommands.cpp (Tapir's port).
        if name == "GetGridElementDefaults":
            return deepcopy(GRID_DEFAULTS)
        if name == "GetGridElements":
            rows = deepcopy(list(self.grid_elements.values()))
            if not args.get("includeParameters"):
                for row in rows:
                    row.pop("parameters", None)
            return {"gridElements": rows}
        elements = []
        for index, item in enumerate(args["gridElements"]):
            if index in self.grid_create_errors:
                elements.append({"error": deepcopy(self.grid_create_errors[index])})
                continue
            beg, end = item["begCoordinate"], item["endCoordinate"]
            dx, dy = end["x"] - beg["x"], end["y"] - beg["y"]
            row = deepcopy(GRID_DEFAULTS)
            guid = str(uuid4()).upper()
            row.update(
                elementId={"guid": guid},
                pos={"x": beg["x"], "y": beg["y"]},
                angle=math.atan2(dy, dx),
                length=math.hypot(dx, dy),
                floorIndex=item.get("floorIndex", row["floorIndex"]),
            )
            if item.get("layerIndex", 0) > 0:
                row["layerIndex"] = item["layerIndex"]
            values = {p["name"]: p["value"] for p in item.get("parameters", [])}
            for param in row["parameters"]:
                if param["name"] == "AC_Length":
                    param["value"] = row["length"]
                elif param["name"] in values and param["name"] not in self.grid_ignored:
                    value = values[param["name"]]
                    param["value"] = float(value) if isinstance(value, bool) else value
            self.grid_elements[guid] = row
            elements.append({"elementId": {"guid": guid}})
        return {"elements": elements, "warnings": []}

    def _dimension(self, name: str, args: dict) -> dict:
        if name == "GetElementHotspots":
            rows = []
            for element in args["elements"]:
                guid = element["elementId"]["guid"].upper()
                row = self.element_hotspots.get(guid, DEFAULT_HOTSPOTS)
                rows.append({"elementId": {"guid": guid}, **deepcopy(row)})
            return {"elements": rows}
        if name == "GetDimensions":
            rows = []
            for element in args["elements"]:
                guid = element["elementId"]["guid"].upper()
                created = deepcopy(self.created_dimensions.get(guid, {}))
                if self.dimension_drops_witness and created:
                    created["witnessPoints"].pop()
                rows.append({"witnessPoints": [], **created, "elementId": element["elementId"]})
            return {"elements": rows}
        if name == "GetDimensionFavorite":
            settings = self.dimension_favorites.get(args["name"])
            if settings is None:
                return {"error": {"code": -1, "message": "No favorite with this exact name."}}
            return {"name": args["name"], "settings": deepcopy(settings)}
        favorite = self.dimension_favorites.get(args.get("favorite"), {})
        rows = []
        for dimension in args["dimensions"]:
            guid = f"00000000-0000-4000-8000-{len(self.created_dimensions):012d}"
            row = {
                "elementId": {"guid": guid},
                "floorIndex": dimension["floorIndex"],
                "settings": {
                    **deepcopy(favorite),
                    "static": False,
                    **self.dimension_settings_override,
                },
                "direction": deepcopy(dimension["direction"]),
                "witnessPoints": deepcopy(dimension["witnessPoints"]),
                "textDifferences": list(self.dimension_text_differences),
            }
            self.created_dimensions[guid] = row
            self.elements[guid] = "Dimension"
            rows.append(row)
        if self.dimension_moves_witness:
            self.details[self.dimension_moves_witness]["details"]["moved"] = True
        return {"elements": rows}

    def _section(self, name: str, args: dict) -> dict:
        nav = args["navigatorItemGuid"].upper()
        if nav not in self.section_cuts:
            return {"error": {"code": -2130313112, "message": "No Project Map item."}}
        rows = self.section_cuts[nav]
        if name == "GetSectionCutElements":
            rebuilt = self.section_cut_needs_rebuild and args.get("rebuild", False)
            if self.section_cut_needs_rebuild and not rebuilt:
                rows = []
            wanted = {g.upper() for g in args.get("parentGuids", [])}
            listed = [
                deepcopy(r) for r in rows if not wanted or r["parentId"]["guid"].upper() in wanted
            ]
            return {
                "name": "CORTE AA",
                "rebuilt": rebuilt,
                "sectionElementCount": len(rows),
                "elements": listed,
                "truncated": False,
            }
        favorite = self.dimension_favorites.get(args.get("favorite"), {})
        out = []
        for dimension in args["dimensions"]:
            guid = f"00000000-0000-4000-9000-{len(self.created_dimensions):012d}"
            witnesses = [
                {
                    "elementId": deepcopy(w["sectionElementId"]),
                    "inIndex": w.get("inIndex", 0),
                    "location": {
                        "x": w["location"]["x"],
                        "y": w["location"]["y"] + self.section_dimension_shift,
                    },
                }
                for w in dimension["witnessPoints"]
            ]
            row = {
                "elementId": {"guid": guid},
                "floorIndex": 0,
                "settings": {**deepcopy(favorite), **self.dimension_settings_override},
                "direction": deepcopy(dimension["direction"]),
                "witnessPoints": witnesses,
                "textDifferences": list(self.dimension_text_differences),
            }
            self.created_dimensions[guid] = row
            out.append(row)
        for row in out:
            row["postCommitReadback"] = True
        return {"name": "CORTE AA", "elements": out, "transactionCommitted": True,
                "databaseContextVerified": True, "databaseRestored": True,
                "databaseGuid": nav, "requestedDatabaseGuid": nav}

    def _own_addon(self, params: dict) -> dict:
        if not self.own_addon_loaded:
            return fail(4010, "Add-On command is not registered")
        name = params["addOnCommandId"]["commandName"]
        args = params.get("addOnCommandParameters", {})
        self.own_addon_calls.append(name)
        self.own_addon_requests.append({"command": name, "parameters": deepcopy(args)})
        if name in self.own_addon_errors:
            error = {"code": -2130312312, "message": f"{name} failed."}
            return ok({"addOnCommandResponse": {"error": error}})
        if name == "RenameAttributes" and args.get("attributeType") == "OperationProfile":
            rows = []
            for item in args["renames"]:
                guid, new = item["guid"], item["newName"]
                profile = self.operation_profiles.get(guid)
                row = {"guid": guid, "oldName": profile["name"] if profile else "", "newName": new}
                row["success"] = (
                    profile is not None
                    and bool(new.strip())
                    and not any(
                        g != guid and other["name"].casefold() == new.casefold()
                        for g, other in self.operation_profiles.items()
                    )
                )
                if row["success"]:
                    profile["name"] = new
                else:
                    row["error"] = {"code": -1, "message": "Invalid operation profile or name"}
                rows.append(row)
            return ok({"addOnCommandResponse": {"results": rows}})
        if name == "RenameAttributes" and args.get("attributeType") == "MEPSystem":
            rows = []
            for item in args["renames"]:
                guid, new = item["guid"], item["newName"]
                row = {"guid": guid, "oldName": self.mep_systems.get(guid, ""), "newName": new}
                row["success"] = (
                    guid in self.mep_systems
                    and bool(new.strip())
                    and not any(
                        g != guid and n.casefold() == new.casefold()
                        for g, n in self.mep_systems.items()
                    )
                )
                if row["success"]:
                    self.mep_systems[guid] = new
                else:
                    row["error"] = {"code": -1, "message": "Invalid MEP system or name"}
                rows.append(row)
            return ok({"addOnCommandResponse": {"results": rows}})
        if name == "RenameAttributes" and args.get("attributeType") == "Surface":
            rows = []
            for item in args["renames"]:
                guid, new = item["guid"], item["newName"]
                idx = next((i for i in self.surfaces if surface_guid(i) == guid), None)
                old = self.surfaces.get(idx, "")
                row = {"guid": guid, "oldName": old, "newName": new, "success": False}
                if (
                    idx is None
                    or not new.strip()
                    or any(
                        i != idx and n.casefold() == new.casefold()
                        for i, n in self.surfaces.items()
                    )
                ):
                    row["error"] = {"code": -1, "message": "Invalid surface or name"}
                else:
                    self.surfaces[idx] = new
                    row["success"] = True
                rows.append(row)
            return ok({"addOnCommandResponse": {"results": rows}})
        if name in {
            "GetElementHotspots",
            "GetDimensionFavorite",
            "GetDimensions",
            "CreateLinearDimensions",
        }:
            return ok({"addOnCommandResponse": self._dimension(name, args)})
        if name in {"GetSectionCutElements", "CreateSectionDimensions"}:
            return ok({"addOnCommandResponse": self._section(name, args)})
        if name == "GetPlanWindowImage":
            return ok({"addOnCommandResponse": {"image": "iVBORw0KGgo="}})
        if name == "Get3DCamera":
            return ok({"addOnCommandResponse": deepcopy(self.camera_3d)})
        if name == "Set3DCamera":
            if "perspective" in args:
                p = args["perspective"]
                was = self.camera_3d
                cone = p.get("viewCone", was.get("viewCone") or math.radians(60))
                self.camera_3d = {
                    "isPerspective": True,
                    "linkedToCamera": False,
                    "camera": deepcopy(p.get("camera", was.get("camera"))),
                    "target": deepcopy(p.get("target", was.get("target"))),
                    "viewCone": cone,
                    "rollAngle": 0.0,
                    "distance": 10.0,
                    "azimuth": 0.0,
                    "twoPointPerspective": p.get("twoPointPerspective", False),
                }
            else:
                p = args["parallel"]
                self.camera_3d = {
                    "isPerspective": False,
                    "linkedToCamera": False,
                    "azimuth": p.get("azimuth", self.camera_3d.get("azimuth", 0.0)),
                    "projectionMode": p.get("projectionMode", 3),
                }
            return ok({"addOnCommandResponse": deepcopy(self.camera_3d)})
        if name == "Get3DCutPlanes":
            return ok({"addOnCommandResponse": deepcopy(self.cut_3d)})
        if name == "Set3DCutPlanes":
            self.cut_3d["enabled"] = args["enabled"]
            if "planes" in args:
                self.cut_3d["planes"] = [{"cutPen": 0, **deepcopy(p)} for p in args["planes"]]
            return ok({"addOnCommandResponse": deepcopy(self.cut_3d)})
        if name == "Show3DAll":
            return ok({"addOnCommandResponse": {}})
        if name == "SaveStoryView":
            # Not live: shaped from addon/Sources/PlanViewCommands.cpp.
            if args["storyIndex"] not in {s["index"] for s in self.stories}:
                error = {"code": -2130313112, "message": "Story is not in the Project Map."}
                return ok({"addOnCommandResponse": {"error": error}})
            view = {"saveZoom": "zoom" not in self.story_view_ignored, "saveDrawingScale": False,
                    "saveLayers": False}  # fmt: skip
            if view["saveZoom"]:
                view["zoom"] = deepcopy(args["zoom"])
            if "drawingScale" in args and "drawingScale" not in self.story_view_ignored:
                view.update(saveDrawingScale=True, drawingScale=args["drawingScale"])
            if "layerCombination" in args:
                view.update(saveLayers=True, layerCombination=args["layerCombination"])
            guid = str(uuid4()).upper()
            self.saved_story_views.append({"viewGuid": guid, **deepcopy(args)})
            return ok({"addOnCommandResponse": {"viewGuid": guid, "name": args["name"],
                       "storyIndex": args["storyIndex"], "view": view}})  # fmt: skip
        if name in {"GetGridElementDefaults", "GetGridElements", "CreateGridElements"}:
            return ok({"addOnCommandResponse": self._grid(name, args)})
        if name == "Get3DWindowImage":
            # A tiny stand-in, not a real 3D window grab.
            image = "/9j/AA==" if args.get("format", "png") == "jpg" else "iVBORw0KGgo="
            return ok({"addOnCommandResponse": {"image": image}})
        if name == "GetCameraViews":
            # Shape of addon/Sources/CameraViewCommands.cpp; not a live capture.
            if args.get("map") == "ProjectMap":
                rows = [
                    {
                        "viewGuid": g,
                        "name": n,
                        "cameraGuid": g,
                        "pathName": "00 BIMx - Apresentação",
                    }
                    for g, n in self.project_map_names.items()
                ]
            else:
                rows = [{"viewGuid": c["viewGuid"], "name": c["name"]} for c in self.saved_cameras]
            return ok({"addOnCommandResponse": {"views": rows}})
        if name == "SaveCameraView":
            if not self.camera_3d["isPerspective"]:
                error = {"code": -1, "message": "A camera needs a perspective."}
                return ok({"addOnCommandResponse": {"error": error}})
            guid = str(uuid4()).upper()
            self.saved_cameras.append(
                {
                    "viewGuid": guid,
                    "name": args["name"],
                    "folderPath": list(args.get("folderPath", [])),
                    "pathName": args["pathName"],
                    "viewMap": args.get("viewMap", True),
                    "camera": deepcopy(self.camera_3d),
                }
            )
            # Shape of addon/Sources/CameraViewCommands.cpp; not a live capture.
            response = {
                "viewGuid": guid
                if args.get("viewMap", True)
                else "00000000-0000-0000-0000-000000000000",
                "cameraGuid": str(uuid4()).upper(),
                "name": args["name"],
            }
            return ok({"addOnCommandResponse": response})
        if name == "Save3DView":
            guid = str(uuid4()).upper()
            self.saved_3d_views.append(
                {
                    "viewGuid": guid,
                    "name": args["name"],
                    "folderPath": list(args.get("folderPath", [])),
                    "camera": deepcopy(self.camera_3d),
                    "cut": deepcopy(self.cut_3d),
                }
            )
            return ok(
                {
                    "addOnCommandResponse": {
                        "viewGuid": guid,
                        "name": args["name"],
                        "isPerspective": self.camera_3d["isPerspective"],
                    }
                }
            )
        return fail(4010, "Add-On command is not registered")

    def _tapir(self, params: dict) -> dict:
        if self.tapir_version is None:
            return fail(4010, "Add-On command is not registered")
        name = params["addOnCommandId"]["commandName"]
        args = params.get("addOnCommandParameters", {})
        self.tapir_calls.append(name)
        self.tapir_requests.append({"command": name, "parameters": deepcopy(args)})
        if name == "CreateDrawings":
            # Shapes from the Tapir 1.7.0 source (DocumentCreationCommands.cpp); not live.
            placeable = {"StoryItem", "ScheduleItem", "WorksheetDrawingItem"}
            nodes = {
                n["navigatorItemId"]["guid"]: n
                for tree in self.navigator_trees.values()
                for n in self._nav_items_of(tree)
            }
            out = []
            for index, data in enumerate(args["drawingsData"]):
                assert set(data) <= {"navigatorItemId", "layoutDatabaseId", "position", "name",
                                     "angle"}  # fmt: skip
                source = nodes.get(data["navigatorItemId"]["guid"])
                database = data["layoutDatabaseId"]["guid"]
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                elif source is None or source["type"] not in placeable:
                    message = "navigatorItemId is not a view or viewpoint that can be placed."
                    out.append({"error": {"code": -2130313112, "message": message}})
                elif database not in self.nav_databases.values():
                    out.append({"error": {"code": -1, "message": "Failed to activate the "
                                "layout database."}})  # fmt: skip
                else:
                    guid = str(uuid4()).upper()
                    if not self.drawing_lost:
                        self.layout_drawings.setdefault(database, []).append(guid)
                    out.append({"elementId": {"guid": guid}})
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "UpdateDrawings":
            # Tapir 1.7.0 source (NavigatorCommands.cpp): one ExecutionResult; not live.
            placed = {g for guids in self.layout_drawings.values() for g in guids}
            missing = any(e["elementId"]["guid"] not in placed for e in args["elements"])
            if missing or self.update_drawings_refused:
                return ok({"addOnCommandResponse": {"success": False, "error": {
                    "code": -2130313112, "message": "Failed to update drawings."}}})  # fmt: skip
            self.updated_drawings += [e["elementId"]["guid"] for e in args["elements"]]
            return ok({"addOnCommandResponse": {"success": True}})
        if name == "GetElementsByType" and args.get("elementType") == "Dimension":
            rows = [{"elementId": {"guid": g}} for g in self.created_dimensions]
            return ok({"addOnCommandResponse": {"elements": rows}})
        if name == "GetElementsByType" and "databases" in args:
            assert args["elementType"] == "Drawing" and len(args["databases"]) == 1
            database = args["databases"][0]["databaseId"]["guid"]
            known = database in self.nav_databases.values()
            result = {"success": True} if known else {
                "success": False, "error": {"code": -1, "message": "Bad database."}}  # fmt: skip
            rows = [{"elementId": {"guid": g}} for g in self.layout_drawings.get(database, [])]
            return ok({"addOnCommandResponse": {"elements": rows,
                       "executionResultForDatabases": [result]}})  # fmt: skip
        if name == "GetHotlinks" and self.hotlinks_fixture:
            return ok({"addOnCommandResponse": deepcopy(HOTLINKS_FIXTURE["response"])})
        if self.attribute_details_fixture and name in ATTRIBUTE_DETAILS_FIXTURE["rows"]:
            row = ATTRIBUTE_DETAILS_FIXTURE["rows"][name]
            key = {
                "GetComposites": "composites",
                "GetProfiles": "profiles",
                "GetSurfaces": "surfaces",
                "GetBuildingMaterialPhysicalProperties": "properties",
                "GetZoneCategories": "zoneCategories",
                "GetPenTables": "penTables",
                "GetLines": "lines",
                "GetFills": "fills",
            }[name]
            requested = [item["attributeId"]["guid"] for item in args["attributeIds"]]
            rows = [
                deepcopy(row)
                if guid == ATTRIBUTE_DETAILS_FIXTURE["guid"]
                else {"error": {"code": -2, "message": "Attribute not found"}}
                for guid in requested
            ]
            return ok({"addOnCommandResponse": {key: rows}})
        if (
            self.attribute_details_fixture
            and name == "GetAttributesByType"
            and args["attributeType"]
            in {
                "Composite",
                "Profile",
                "ZoneCategory",
                "PenTable",
                "Line",
            }
        ):
            return ok(
                {
                    "addOnCommandResponse": {
                        "attributes": [
                            {
                                "attributeId": {"guid": ATTRIBUTE_DETAILS_FIXTURE["guid"]},
                                "index": 1,
                                "name": args["attributeType"],
                            }
                        ]
                    }
                }
            )
        if name in {
            "GetIFCTypeOfElements",
            "GetIFCIdsOfElements",
            "GetIFCPropertiesOfElements",
            "GetElementsByIFCIds",
        }:
            fixture = json.loads(
                (Path(__file__).parents[1] / "fixtures" / "tapir170_ifc_documented.json").read_text(
                    encoding="utf-8"
                )
            )
            if name == "GetElementsByIFCIds":
                rows = [
                    {
                        "ifcId": value,
                        "elements": [{"elementId": {"guid": fixture["element_guid"]}}]
                        if value == fixture["ifc_id"]
                        else [],
                    }
                    for value in args["ifcIds"]
                ]
                return ok({"addOnCommandResponse": {"elementsByIFCIds": rows}})
            keys = {
                "GetIFCTypeOfElements": "elementIFCTypes",
                "GetIFCIdsOfElements": "elementIFCIds",
                "GetIFCPropertiesOfElements": "elementIFCProperties",
            }
            key = keys[name]
            rows = [
                deepcopy(fixture[key])
                if row["elementId"]["guid"] == fixture["element_guid"]
                else {"error": {"code": -2, "message": "Element not found"}}
                for row in args["elements"]
            ]
            return ok({"addOnCommandResponse": {key: rows}})
        if name in {"GetGeoLocation", "GetCalculationUnits", "GetLayoutSettings"}:
            fixture = json.loads(
                (
                    Path(__file__).parents[1]
                    / "fixtures"
                    / "tapir170_project_location_documented.json"
                ).read_text(encoding="utf-8")
            )
            if name == "GetGeoLocation":
                return ok({"addOnCommandResponse": deepcopy(fixture["geolocation"])})
            if name == "GetCalculationUnits":
                return ok({"addOnCommandResponse": deepcopy(fixture["calculationUnits"])})
            rows = [
                deepcopy(fixture["layoutSettings"])
                if row["databaseId"]["guid"] == fixture["layout_guid"]
                else {"error": {"code": -2, "message": "Layout not found"}}
                for row in args["layoutDatabaseIds"]
            ]
            return ok({"addOnCommandResponse": {"layoutSettings": rows}})
        if name in {"GetModelViewOptions", "GetLibraries", "GetSpecialFolders"} or (
            name == "GetDimensionData" and self.project_resources_fixture
        ):
            fixture = json.loads(
                (
                    Path(__file__).parents[1]
                    / "fixtures"
                    / "tapir170_project_resources_documented.json"
                ).read_text(encoding="utf-8")
            )
            if name == "GetDimensionData":
                rows = [
                    deepcopy(fixture["dimension"])
                    if r["elementId"]["guid"] == fixture["guid"]
                    else {"error": {"code": -2, "message": "Dimension not found"}}
                    for r in args["elements"]
                ]
                key = "dimensionsData"
            elif name == "GetModelViewOptions":
                key, rows = "modelViewOptions", fixture["modelViewOptions"]
            elif name == "GetLibraries":
                key, rows = "libraries", fixture["libraries"]
            else:
                key, rows = (
                    "folderPaths",
                    [deepcopy(fixture["folder"]) for _ in args["folderTypes"]],
                )
            return ok({"addOnCommandResponse": {key: deepcopy(rows)}})
        if name in {"GetElementPreviewImage", "GetRoomImage", "GetFavoritePreviewImage"}:
            fixture = json.loads(
                (
                    Path(__file__).parents[1]
                    / "fixtures"
                    / "tapir170_preview_images_documented.json"
                ).read_text(encoding="utf-8")
            )
            key = "roomImage" if name == "GetRoomImage" else "previewImage"
            return ok({"addOnCommandResponse": {key: fixture["png"]}})
        if name in {"GetZoneBoundaries", "GetRelationsOfElements"}:
            fixture = json.loads(
                (
                    Path(__file__).parents[1]
                    / "fixtures"
                    / "tapir170_zone_boundaries_documented.json"
                ).read_text(encoding="utf-8")
            )
            source = args.get("zones", args.get("elements", []))
            key = "zoneBoundariesOfZones" if name == "GetZoneBoundaries" else "relations"
            value = fixture["boundaries"] if name == "GetZoneBoundaries" else fixture["relations"]
            rows = [
                deepcopy(value)
                if row["elementId"]["guid"] == fixture["zone_guid"]
                else {"error": {"code": -2, "message": "Zone not found"}}
                for row in source
            ]
            return ok({"addOnCommandResponse": {key: rows}})
        if name.startswith("GetMEP"):
            fixture = json.loads(
                (Path(__file__).parents[1] / "fixtures" / "tapir170_mep_documented.json").read_text(
                    encoding="utf-8"
                )
            )
            mapping = {
                "GetMEPSystems": ("mepSystems", [fixture["system"]]),
                "GetMEPDistributionSystems": ("distributionSystems", [fixture["distribution"]]),
                "GetMEPElements": ("elements", [fixture["element"]]),
                "GetMEPPreferenceTables": ("tables", fixture["tables"]),
            }
            if name == "GetMEPRoutingElements":
                key, rows = "routingElements", [fixture["routing"] for _ in args["elements"]]
            elif name == "GetMEPPorts":
                key, rows = "elementPorts", [fixture["ports"] for _ in args["elements"]]
            else:
                key, rows = mapping[name]
            return ok({"addOnCommandResponse": {key: deepcopy(rows)}})
        if (
            name == "GetAttributesByType"
            and args["attributeType"] == "MEPSystem"
            and self.mep_systems
        ):
            return ok(
                {
                    "addOnCommandResponse": {
                        "attributes": [
                            {"attributeId": {"guid": g}, "index": i, "name": n}
                            for i, (g, n) in enumerate(self.mep_systems.items(), 1)
                        ]
                    }
                }
            )
        if name == "GetAttributesByType" and args["attributeType"] == "MEPSystem":
            fixture = json.loads(
                (Path(__file__).parents[1] / "fixtures" / "tapir170_mep_documented.json").read_text(
                    encoding="utf-8"
                )
            )
            return ok(
                {
                    "addOnCommandResponse": {
                        "attributes": [
                            {
                                "attributeId": {"guid": fixture["system_guid"]},
                                "index": 1,
                                "name": "Domestic Water",
                            }
                        ]
                    }
                }
            )
        if name == "GetCollisions":
            fixture = json.loads(
                (
                    Path(__file__).parents[1] / "fixtures" / "tapir170_collisions_documented.json"
                ).read_text(encoding="utf-8")
            )
            return ok({"addOnCommandResponse": {"collisions": [deepcopy(fixture["collision"])]}})
        if name in {
            "GetDocumentRevisions",
            "GetRevisionIssues",
            "GetRevisionChanges",
            "GetRevisionChangesOfElements",
            "GetCurrentRevisionChangesOfLayouts",
        }:
            fixture = json.loads(
                (
                    Path(__file__).parents[1] / "fixtures" / "tapir170_revisions_documented.json"
                ).read_text(encoding="utf-8")
            )
            if name == "GetDocumentRevisions":
                key, rows = "documentRevisions", fixture["documentRevisions"]
            elif name == "GetRevisionIssues":
                key, rows = "revisionIssues", fixture["revisionIssues"]
            elif name == "GetRevisionChanges":
                key, rows = "revisionChanges", fixture["revisionChanges"]
            else:
                source_key = (
                    "elements" if name == "GetRevisionChangesOfElements" else "layoutDatabaseIds"
                )
                id_key = "elementId" if name == "GetRevisionChangesOfElements" else "databaseId"
                key = (
                    "revisionChangesOfElements"
                    if name == "GetRevisionChangesOfElements"
                    else "currentRevisionChangesOfLayouts"
                )
                rows = [
                    {"revisionChanges": deepcopy(fixture["revisionChanges"])}
                    if row[id_key]["guid"] != "DDDDDDDD-DDDD-DDDD-DDDD-DDDDDDDDDDDD"
                    else {"error": {"code": -2, "message": "Entity not found"}}
                    for row in args[source_key]
                ]
            return ok({"addOnCommandResponse": {key: deepcopy(rows)}})
        if name in {"GetSubelementsOfHierarchicalElements", "GetSectionElements"} or (
            self.element_structure_fixture and name in {"GetElementTrims", "GetSolidElementLinks"}
        ):
            fixture = json.loads(
                (
                    Path(__file__).parents[1]
                    / "fixtures"
                    / "tapir170_element_structure_documented.json"
                ).read_text(encoding="utf-8")
            )
            if name == "GetSectionElements":
                return ok(
                    {
                        "addOnCommandResponse": {
                            "sectionElements": deepcopy(fixture["sectionElements"])
                        }
                    }
                )
            key = {
                "GetSubelementsOfHierarchicalElements": "subelements",
                "GetElementTrims": "elementTrims",
                "GetSolidElementLinks": "solidLinks",
            }[name]
            rows = [
                deepcopy(fixture[key])
                if row["elementId"]["guid"] == fixture["guid"]
                else {"error": {"code": -2, "message": "Element not found"}}
                for row in args["elements"]
            ]
            return ok({"addOnCommandResponse": {key: rows}})
        if name == "GetDesignOptionSets":
            return ok({"addOnCommandResponse": {"designOptionSets": deepcopy(self.do_sets)}})
        if name == "GetDesignOptions":
            return ok({"addOnCommandResponse": {"designOptions": deepcopy(self.do_options)}})
        if name == "GetDesignOptionCombinations":
            return ok(
                {
                    "addOnCommandResponse": {
                        "designOptionCombinations": deepcopy(self.do_combinations)
                    }
                }
            )
        if name == "GetHotlinks":
            return ok({"addOnCommandResponse": {"hotlinks": deepcopy(self.hotlink_nodes)}})
        if name == "CreateHotlinkNodes":
            rows = []
            for data in args["hotlinkNodes"]:
                path = data["sourceLocation"]
                known = next((n for n in self.hotlink_nodes
                              if n["location"].casefold() == path.casefold()), None)  # fmt: skip
                if known is not None:
                    rows.append(
                        {"hotlinkNodeId": deepcopy(known["hotlinkNodeId"]), "existing": True}
                    )
                elif path in self.missing_hotlink_files:
                    message = "Failed to create the hotlink node from " + path
                    rows.append({"error": {"code": -2130313112, "message": message}})
                else:
                    guid = str(uuid4()).upper()
                    name = data.get("name") or path.replace("\\", "/").rsplit("/", 1)[-1]
                    self.hotlink_nodes.append({"location": path, "hotlinkNodeId": {"guid": guid},
                                               "name": name, "type": "Module"})  # fmt: skip
                    rows.append({"hotlinkNodeId": {"guid": guid}, "existing": False})
            return ok({"addOnCommandResponse": {"hotlinkNodes": rows}})
        if name == "CreateHotlinkInstances":
            rows = []
            nodes = {n["hotlinkNodeId"]["guid"] for n in self.hotlink_nodes}
            for data in args["hotlinkInstances"]:
                assert {"hotlinkNodeId", "origin"} <= set(data)
                if data["hotlinkNodeId"]["guid"] not in nodes:
                    message = "hotlinkNodeId is not a hotlink node"
                    rows.append({"error": {"code": -2130313111, "message": message}})
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Hotlink"
                self.details[guid] = {"type": "Hotlink", "floorIndex": data.get("floorIndex", 0)}
                rows.append({"elementId": {"guid": guid}})
            return ok({"addOnCommandResponse": {"elements": rows}})
        if name == "CreateSolidElementLinks":
            results = []
            for link in args["solidLinks"]:
                target, operator = link["targetId"]["guid"], link["operatorId"]["guid"]
                if target not in self.elements or operator not in self.elements:
                    error = {"code": -2130313112, "message": "Failed to create the link."}
                    results.append({"success": False, "error": error})
                    continue
                flags = {"inheritOperatorAttributes": False, "skipPolygonHoles": False}
                if not self.solid_link_flags_ignored:
                    flags = dict(link.get("linkFlags", flags))
                operation = link.get("operation", "Subtraction")
                self.solid_links[(target, operator)] = {"operation": operation, "linkFlags": flags}
                results.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": results}})
        if name == "RemoveSolidElementLinks":
            # Shapes from the Tapir 1.7.0 source (SolidElementOperationCommands.cpp); not live.
            results = []
            for link in args["solidLinks"]:
                key = (link["targetId"]["guid"], link["operatorId"]["guid"])
                if key not in self.solid_links:
                    message = "Failed to remove solid element link."
                    results.append({"success": False, "error": {"code": -2130312312,
                                    "message": message}})  # fmt: skip
                    continue
                if not self.remove_ignored:
                    del self.solid_links[key]
                results.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": results}})
        if name == "RemoveElementTrims":
            results = []
            for pair in args["elementPairs"]:
                key = (pair["elementId"]["guid"], pair["trimmingElementId"]["guid"])
                if key not in self.element_trims:
                    results.append({"success": False, "error": {"code": -2130312312,
                                    "message": "Failed to remove the trim."}})  # fmt: skip
                    continue
                if not self.remove_ignored:
                    del self.element_trims[key]
                results.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": results}})
        if name == "GetSolidElementLinks":
            rows = []
            for element in args["elements"]:
                guid = element["elementId"]["guid"]
                rows.append({
                    "solidLinksWithTheGivenTarget": [
                        {"operatorId": {"guid": o}, **deepcopy(v)}
                        for (t, o), v in self.solid_links.items() if t == guid],
                    "solidLinksWithTheGivenOperator": [
                        {"targetId": {"guid": t}, **deepcopy(v)}
                        for (t, o), v in self.solid_links.items() if o == guid],
                })  # fmt: skip
            return ok({"addOnCommandResponse": {"solidLinks": rows}})
        if name == "TrimElements":
            guids = [e["elementId"]["guid"] for e in args["elements"]]
            roof = args["trimmingElement"]["guid"]
            if self.trim_refused or self.elements.get(roof) not in ("Roof", "Shell"):
                message = "Failed to trim the elements."
                return ok({"addOnCommandResponse": {"success": False,
                           "error": {"code": -2130313112, "message": message}}})  # fmt: skip
            for guid in guids:
                self.element_trims[(guid, roof)] = args.get("trimType", "KeepInside")
            return ok({"addOnCommandResponse": {"success": True}})
        if name == "GetElementTrims":
            rows = []
            for element in args["elements"]:
                guid = element["elementId"]["guid"]
                if guid not in self.elements:
                    rows.append({"error": {"code": -2130313112, "message": "Not found."}})
                    continue
                rows.append({
                    "trimmedBy": [{"elementId": {"guid": r}, "trimType": t}
                                  for (e, r), t in self.element_trims.items() if e == guid],
                    "trims": [{"elementId": {"guid": e}}
                              for (e, r) in self.element_trims if r == guid],
                })  # fmt: skip
            return ok({"addOnCommandResponse": {"elementTrims": rows}})
        if name == "CreateDesignOptionSets":
            # Shapes from the Tapir 1.7.0 source (DesignOptionCommands.cpp); not live.
            results = []
            for set_name in args["designOptionSets"]:
                if set_name in self.design_option_errors:
                    results.append({"success": False, "error": self.design_option_errors[set_name]})
                    continue
                guid = str(uuid4()).upper()
                self.do_sets.append({"designOptionSetId": {"guid": guid}, "name": set_name,
                                     "designOptions": []})  # fmt: skip
                results.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": results}})
        if name == "CreateDesignOptions":
            rows = []
            for data in args["designOptions"]:
                assert set(data) == {"name", "id", "ownerSetName"}
                owner = next((x for x in self.do_sets if x["name"] == data["ownerSetName"]), None)
                if data["name"] in self.design_option_errors:
                    rows.append({"error": self.design_option_errors[data["name"]]})
                elif owner is None:
                    message = "Not found design option set with the given 'ownerSetName'"
                    rows.append({"error": {"code": -2130313112, "message": message}})
                else:
                    guid = str(uuid4()).upper()
                    self.do_options.append({"designOptionId": {"guid": guid}, **data})
                    owner["designOptions"].append({"designOptionId": {"guid": guid}})
                    rows.append({"designOptionId": {"guid": guid}})
            return ok({"addOnCommandResponse": {"designOptionIdsOrErrors": rows}})
        if name == "CreateDesignOptionCombinations":
            rows = []
            known = {r["designOptionId"]["guid"] for r in self.do_options}
            for data in args["designOptionCombinations"]:
                active = [a["designOptionId"]["guid"] for a in data["activeDesignOptions"]]
                missing = [g for g in active if g not in known]
                if missing:
                    message = (
                        f"Not found design option with the given 'designOptionId' {missing[0]}"
                    )
                    rows.append({"error": {"code": -2130313112, "message": message}})
                    continue
                guid = str(uuid4()).upper()
                kept = [] if self.combination_drops_options else active
                active_rows = [{"designOptionId": {"guid": g}} for g in kept]
                self.do_combinations.append({"designOptionCombinationId": {"guid": guid},
                                             "name": data["name"],
                                             "activeDesignOptions": active_rows})  # fmt: skip
                rows.append({"designOptionCombinationId": {"guid": guid}})
            return ok({"addOnCommandResponse": {"designOptionCombinationIdsOrErrors": rows}})
        if name == "GetElementsOfDesignOptions":
            rows = []
            for item in args["designOptions"]:
                guid = item["designOptionId"]["guid"]
                if guid not in {r["designOptionId"]["guid"] for r in self.do_options}:
                    rows.append({"error": {"code": -2, "message": "Not found design option"}})
                else:
                    members = [e for e, o in self.do_members.items() if o == guid]
                    rows.append(
                        {
                            "designOptionId": {"guid": guid},
                            "elements": [self._id(g) for g in members],
                        }
                    )
            return ok({"addOnCommandResponse": {"elementsOfDesignOptions": rows}})
        if name == "GetDesignOptionForElements":
            options = {r["designOptionId"]["guid"]: r for r in self.do_options}
            rows = []
            for item in args["elements"]:
                guid = item["elementId"]["guid"]
                if guid not in self.elements:
                    rows.append({"elementId": {"guid": guid}, "type": "NotExistingElement"})
                elif guid in self.do_members:
                    rows.append(
                        {
                            "elementId": {"guid": guid},
                            "type": "LinkedToDesignOption",
                            "designOption": deepcopy(options[self.do_members[guid]]),
                        }
                    )
                else:
                    rows.append({"elementId": {"guid": guid}, "type": "NotLinkedToAnyDesignOption"})
            return ok({"addOnCommandResponse": {"designOptionForElements": rows}})
        if name == "MoveElementsToDesignOptions":
            # Shapes from the Tapir 1.7.0 source (DesignOptionCommands.cpp); not live.
            results = []
            known = {r["designOptionId"]["guid"] for r in self.do_options}
            for pair in args["elementDesignOptionPairs"]:
                element = pair["elementId"]["guid"]
                option = pair["designOptionId"]["guid"]
                null = option == "00000000-0000-0000-0000-000000000000"
                if not null and option not in known:
                    results.append({"success": False, "error": {"code": -2130313110,
                                    "message": "Not found design option"}})  # fmt: skip
                    continue
                if not self.move_to_option_ignored:
                    if null:
                        self.do_members.pop(element, None)
                    else:
                        self.do_members[element] = option
                results.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": results}})
        if name == "MoveNavigatorItem":
            # Tapir 1.7.0 source (NavigatorCommands.cpp): one ExecutionResult; not live.
            guid = args["navigatorItemIdToMove"]["guid"]
            parent_guid = args["parentNavigatorItemId"]["guid"]
            for tree in self.navigator_trees.values():
                holder = next((n for n in self._nav_items_of(tree) if any(
                    c["navigatorItem"]["navigatorItemId"]["guid"] == guid
                    for c in n.get("children", []))), None)  # fmt: skip
                parent = _view_map_node(tree, parent_guid)
                if holder is not None and parent is not None:
                    break
            else:
                message = "Failed to move navigator item."
                return ok({"addOnCommandResponse": {"success": False, "error": {
                    "code": -2130313112, "message": message}}})  # fmt: skip
            if not self.navigator_move_ignored:
                wrapper = next(
                    c for c in holder["children"]
                    if c["navigatorItem"]["navigatorItemId"]["guid"] == guid
                )  # fmt: skip
                holder["children"].remove(wrapper)
                parent.setdefault("children", []).insert(0, wrapper)
            return ok({"addOnCommandResponse": {"success": True}})
        if name == "CreateClassificationSystems":
            # Tapir 1.7.0 source (ClassificationCommands.cpp); not live. A system without
            # items gets no result, and an error in a child item is not reported.
            results = []

            def build(rows, depth):
                out = []
                for row in rows:
                    children = row.get("children", [])
                    if self.classification_children_dropped:
                        children = []
                    item = {"classificationItemId": {"guid": str(uuid4()).upper()},
                            **{k: row[k] for k in ("id", "name", "description")}}  # fmt: skip
                    if children:
                        item["children"] = build(children, depth + 1)
                    out.append({"classificationItem": item})
                return out

            for entry in args["classificationSystemsWithItems"]:
                data = entry["classificationSystem"]
                guid = str(uuid4()).upper()
                self.classification_data["systems"]["classificationSystems"].append(
                    {"classificationSystemId": {"guid": guid}, **deepcopy(data)}
                )
                self.classification_data["items"][guid] = {"classificationItems": []}
                if not entry["classificationItems"]:
                    continue
                tree = build(entry["classificationItems"], 0)
                self.classification_data["items"][guid]["classificationItems"] = tree
                results.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": results}})
        if name == "CreateClassificationItems":
            results = []
            for entry in args["newClassificationItems"]:
                system = entry["classificationSystemId"]["guid"]
                parent_guid = entry["parentClassificationItemId"]["guid"]
                roots = self.classification_data["items"][system]["classificationItems"]
                parent = _classification_creation_parent(roots, parent_guid)
                assert parent is not None
                row = {
                    "classificationItemId": {"guid": str(uuid4()).upper()},
                    **deepcopy(entry["classificationItemDetails"]),
                }
                parent.setdefault("children", []).append({"classificationItem": row})
                # Source intentionally appends NO successful result.
            return ok({"addOnCommandResponse": {"executionResults": results}})
        if name in ("CreateViewMapFolder", "CloneProjectMapItemToViewMap"):
            view_root = self.navigator_trees["PublicViewMap"]
            data = args if name == "CreateViewMapFolder" else args["viewsData"][0]
            parent = _view_map_node(view_root, data["parentNavigatorItemId"]["guid"])
            assert parent is not None
            # Live AC30 build 3001 BRA / Tapir 1.7.0, 2026-10-15:
            # the synthetic PublicViewMap root is not an insertion parent.
            if parent is view_root and name == "CreateViewMapFolder":
                return ok(
                    {
                        "addOnCommandResponse": deepcopy(
                            VIEW_MAP_ROOT_LIVE_FIXTURE["create_under_synthetic_root"]
                        )
                    }
                )
            if name == "CreateViewMapFolder":
                node = deepcopy(VIEW_MAP_FIXTURE["folder"])
                node["name"] = args["folderName"]
            else:
                source = _view_map_node(
                    self.navigator_trees["ProjectMap"], data["navigatorItemId"]["guid"]
                )
                assert source is not None
                node = deepcopy(source)
                node.pop("children", None)
                # NavigatorItemToObjectState emits the native sourceGuid when present.
                node["sourceNavigatorItemId"] = deepcopy(data["navigatorItemId"])
            guid = str(uuid4()).upper()
            node["navigatorItemId"] = {"guid": guid}
            parent.setdefault("children", []).append({"navigatorItem": node})
            result = {"navigatorItemId": {"guid": guid}}
            if name == "CloneProjectMapItemToViewMap":
                result = {"navigatorItems": [result]}
            return ok({"addOnCommandResponse": result})
        if name in ("GetCommentsFromIssue", "AddCommentToIssue"):
            guid = args["issueId"]["guid"]
            if name == "GetCommentsFromIssue":
                return ok(
                    {
                        "addOnCommandResponse": {
                            "comments": deepcopy(self.issue_comments.get(guid, []))
                        }
                    }
                )
            if guid not in self.issues:
                return ok({"addOnCommandResponse": deepcopy(COMMENTS_FIXTURE["failed"])})
            row = deepcopy(COMMENTS_FIXTURE["comment"])
            row.update(
                guid=str(uuid4()).upper(), text=args["text"], author=args.get("author", "API")
            )
            self.issue_comments.setdefault(guid, []).append(row)
            return ok({"addOnCommandResponse": deepcopy(COMMENTS_FIXTURE["success"])})
        if name in (
            "GetIssues",
            "CreateIssue",
            "AttachElementsToIssue",
            "GetElementsAttachedToIssue",
        ):
            return self._issues(name, args)

        if name == "GetAddOnVersion":
            return ok({"addOnCommandResponse": {"version": self.tapir_version}})
        if name == "GetProjectInfo":
            return ok(
                {
                    "addOnCommandResponse": {
                        "isUntitled": not self.project_name,
                        "isTeamwork": False,
                        "projectName": self.project_name,
                    }
                }
            )
        if name == "GetAttributesByType" and args["attributeType"] == "Layer":
            # Official Tapir schema in tapir170_layers_documented.json; not live captured.
            fixture = json.loads(
                (
                    Path(__file__).parents[1] / "fixtures" / "tapir170_layers_documented.json"
                ).read_text(encoding="utf-8")
            )
            rows = [
                {
                    **deepcopy(fixture["attributes"][0]),
                    "attributeId": {"guid": layer_guid(index)},
                    "index": index,
                    "name": name,
                }
                for index, name in self.layers.items()
            ]
            return ok({"addOnCommandResponse": {"attributes": rows}})
        if name == "GetProjectInfoFields":
            return ok({"addOnCommandResponse": {"fields": deepcopy(self.project_info)}})
        if name == "SetProjectInfoField":
            key = args["projectInfoId"]
            row = next((r for r in self.project_info if r["projectInfoId"] == key), None)
            if row is None or key in self.project_info_refused:
                error = deepcopy(PROJECT_INFO_FIXTURE["set_error"])
                return ok({"addOnCommandResponse": {"error": error}})
            if not self.project_info_ignored:
                row["projectInfoValue"] = args["projectInfoValue"]
            return ok({"addOnCommandResponse": {}})
        if name == "ApplyFavoritesToElements":
            assert set(args) == {"favoritesToApply"}
            out = []
            for row in args["favoritesToApply"]:
                guid, favorite = row["elementId"]["guid"], row["favorite"]
                kind = self.elements.get(guid)
                if kind is None:
                    out.append(deepcopy(PROJECT_INFO_FIXTURE["apply_no_favorite"]))
                elif favorite not in self.favorites.get(kind, []):
                    known = any(favorite in names for names in self.favorites.values())
                    fixture = "apply_type_mismatch" if known else "apply_no_favorite"
                    out.append(deepcopy(PROJECT_INFO_FIXTURE[fixture]))
                else:
                    self.applied_favorites.setdefault(guid, []).append(favorite)
                    if favorite in self.favorite_layers and guid in self.details:
                        self.details[guid]["layerIndex"] = self.favorite_layers[favorite]
                    out.append(deepcopy(PROJECT_INFO_FIXTURE["apply_ok"]))
            return ok({"addOnCommandResponse": {"executionResults": out}})
        if name == "GetKeynoteTree":
            # Shapes from the Tapir 1.7.0 source (KeynoteCommands.cpp); not live captured.
            return ok({"addOnCommandResponse": deepcopy(self.keynotes)})
        if name in ("CreateKeynoteFolders", "CreateKeynoteItems"):
            folder = name == "CreateKeynoteFolders"
            key, answer = (
                ("foldersData", "keynoteFolderIdsOrErrors")
                if folder
                else (
                    "itemsData",
                    "keynoteItemIdsOrErrors",
                )
            )
            assert set(args) == {key}
            out = []
            for index, data in enumerate(args[key]):
                allowed = {"parentFolderId", "key", "title"}
                assert set(data) <= (allowed if folder else allowed | {"description", "reference"})
                parent = self._keynote_folder(data.get("parentFolderId", {}).get("guid"))
                if index in self.create_errors or parent is None:
                    message = "Failed to find the parent folder."
                    error = {"code": -2130313112, "message": message}
                    out.append(deepcopy(self.create_errors.get(index, {"error": error})))
                    continue
                guid = str(uuid4()).upper()
                title = self.keynote_stored_title or data.get("title", "")
                row = {"key": data["key"], "title": title, "reference": data.get("reference", "")}
                row["uiText"] = f"{data['key']} {title}".strip()
                if folder:
                    row = {"keynoteFolderId": {"guid": guid}, **row, "subFolders": [], "items": []}
                    parent["subFolders" if "subFolders" in parent else "foldersInRoot"].append(row)
                else:
                    row = {"keynoteItemId": {"guid": guid}, **row}
                    row["description"] = data.get("description", "")
                    parent["items" if "items" in parent else "itemsInRoot"].append(row)
                out.append({"keynoteFolderId" if folder else "keynoteItemId": {"guid": guid}})
            return ok({"addOnCommandResponse": {answer: out}})
        if name == "GetPropertyValuesOfAttributes":
            # Shapes from the Tapir 1.7.0 source (PropertyCommands.cpp); not live captured.
            assert set(args) == {"attributeIds", "properties"}
            out = []
            for attribute in args["attributeIds"]:
                values = []
                for prop in args["properties"]:
                    key = (attribute["attributeId"]["guid"], prop["propertyId"]["guid"])
                    if key in self.attribute_property_values:
                        text = self.attribute_property_values[key]
                        values.append({"propertyValue": {"value": text}})
                    else:
                        message = "Not available or not evaluated property"
                        values.append({"error": {"code": -2130312312, "message": message}})
                out.append({"propertyValues": values})
            return ok({"addOnCommandResponse": {"propertyValuesForAttributes": out}})
        if name == "SetPropertyValuesOfAttributes":
            # Shapes from the Tapir 1.7.0 source (PropertyCommands.cpp); not live captured.
            assert set(args) == {"attributePropertyValues"}
            out = []
            for row in args["attributePropertyValues"]:
                assert set(row) == {"attributeId", "propertyId", "propertyValue"}
                key = (row["attributeId"]["guid"], row["propertyId"]["guid"])
                text = row["propertyValue"]["value"]
                if key not in self.attribute_property_values or text in (
                    self.attribute_property_refused
                ):
                    message = "Failed to set property value for attribute"
                    out.append(
                        {"success": False, "error": {"code": -2130313112, "message": message}}
                    )
                else:
                    self.attribute_property_values[key] = self.attribute_property_stored or text
                    out.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": out}})
        if name == "CreateFavoritesFromElements":
            # Shapes from the Tapir 1.7.0 source (FavoritesCommands.cpp); not live captured.
            assert set(args) == {"favoritesFromElements"}
            out = []
            for row in args["favoritesFromElements"]:
                assert set(row) <= {"elementId", "favorite", "folder"}
                kind = self.elements.get(row["elementId"]["guid"])
                if kind is None:
                    error = {"code": -2130313112, "message": "Failed to find element"}
                    out.append({"success": False, "error": error})
                elif row["favorite"] in self.favorite_create_refused:
                    error = {"code": -2130313112, "message": "Failed to create the favorite"}
                    out.append({"success": False, "error": error})
                else:
                    stored = self.favorite_stored_name or row["favorite"]
                    self.favorites.setdefault(kind, []).append(stored)
                    self.created_favorites.append(deepcopy(row))
                    out.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": out}})
        if name == "UpdateFavoritesFromElements":
            # Tapir 1.7.0 source (FavoritesCommands.cpp); not live captured.
            out = []
            for row in args["favoritesFromElements"]:
                kind = self.elements.get(row["elementId"]["guid"])
                if kind is None or row["favorite"] not in self.favorites.get(kind, []):
                    error = {"code": -2130313112, "message": "Failed to update the favorite"}
                    out.append({"success": False, "error": error})
                else:
                    self.updated_favorites.append(deepcopy(row))
                    out.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": out}})
        if name == "ChangeSelectionOfElements":
            added, removed = [], []
            for row in args.get("addElementsToSelection", []):
                guid = row["elementId"]["guid"]
                if guid in self.select_refused or guid not in self.elements:
                    added.append(deepcopy(SELECTION_FIXTURE["select_failed"]))
                    continue
                if guid not in self.selection:
                    self.selection.append(guid)
                added.append(deepcopy(SELECTION_FIXTURE["execution_ok"]))
            for row in args.get("removeElementsFromSelection", []):
                guid = row["elementId"]["guid"]
                if guid in self.selection:
                    self.selection.remove(guid)
                removed.append(deepcopy(SELECTION_FIXTURE["execution_ok"]))
            return ok(
                {
                    "addOnCommandResponse": {
                        "executionResultsOfAddToSelection": added,
                        "executionResultsOfRemoveFromSelection": removed,
                    }
                }
            )
        if name == "HighlightElements":
            self.highlight = deepcopy(args)
            return ok({"addOnCommandResponse": deepcopy(SELECTION_FIXTURE["execution_ok"])})
        if name == "GetGroupsOfElements":
            holder = {m: g for g, members in self.groups.items() for m in members}
            out = [
                {"groupId": {"guid": holder[e["elementId"]["guid"]]}}
                if e["elementId"]["guid"] in holder
                else deepcopy(SELECTION_FIXTURE["not_in_group"])
                for e in args["elements"]
            ]
            return ok({"addOnCommandResponse": {"groupGuids": out}})
        if name == "GetElementsOfGroups":
            out = [
                {"elements": [self._id(m) for m in self.groups[g["groupId"]["guid"]]]}
                if g["groupId"]["guid"] in self.groups
                else deepcopy(SELECTION_FIXTURE["group_missing"])
                for g in args["groups"]
            ]
            return ok({"addOnCommandResponse": {"elementsOfGroups": out}})
        if name == "CreateGroups":
            out = []
            for position, group in enumerate(args["elementGroups"]):
                if position in self.group_create_errors:
                    out.append(deepcopy(self.group_create_errors[position]))
                    continue
                guid = str(uuid4()).upper()
                self.groups[guid] = [e["elementId"]["guid"] for e in group["elements"]]
                out.append({"groupId": {"guid": guid}})
            return ok({"addOnCommandResponse": {"groupGuids": out}})
        if name == "GetViewSettings":
            return ok(
                {
                    "addOnCommandResponse": {
                        "viewSettings": [
                            deepcopy(
                                self.view_settings.get(
                                    r["navigatorItemId"]["guid"],
                                    VIEW_SETTINGS_FIXTURE["not_a_view"],
                                )
                            )
                            for r in args["navigatorItemIds"]
                        ]
                    }
                }
            )
        if name == "SetViewSettings":
            out = []
            for index, entry in enumerate(args["navigatorItemIdsWithViewSettings"]):
                guid = entry["navigatorItemId"]["guid"]
                if index in self.view_settings_errors:
                    out.append(deepcopy(self.view_settings_errors[index]))
                    continue
                if guid not in self.view_settings:
                    out.append(deepcopy(VIEW_SETTINGS_FIXTURE["failed"]))
                    continue
                if not self.view_settings_ignored:
                    self.view_settings[guid].update(deepcopy(entry["viewSettings"]))
                    # Tapir 1.7.0 sets saveZoom=true when all zoom bounds are present;
                    # source-derived behavior, not a live capture.
                    if "zoom" in entry["viewSettings"]:
                        self.view_settings[guid]["saveZoom"] = True
                    if self.view_settings_reset_pen_set:
                        self.view_settings[guid]["penSetName"] = "Unexpected side effect"
                    if (
                        self.view_settings_change_layers
                        and "layerCombination" in entry["viewSettings"]
                    ):
                        self.layer_combinations[2]["layers"].setdefault(1, {})["isHidden"] = False
                out.append(deepcopy(VIEW_SETTINGS_FIXTURE["success"]))
            return ok({"addOnCommandResponse": {"executionResults": out}})
        if name == "GetNavigatorItemTree":
            if args["navigatorMapId"] == "PublisherSets" and "publisherSetName" in args:
                tree = self.publisher_sets.get(args["publisherSetName"])
                if tree is None:
                    return ok({"addOnCommandResponse": deepcopy(NAVIGATOR_FIXTURE["invalid_set"])})
                return ok({"addOnCommandResponse": {"navigatorItemTree": deepcopy(tree)}})
            tree = self.navigator_trees.get(args["navigatorMapId"])
            if tree is None:
                return ok({"addOnCommandResponse": {"error": {"code": -1, "message": "No map."}}})
            return ok({"addOnCommandResponse": {"navigatorItemTree": deepcopy(tree)}})
        if name == "GetDatabaseIdFromNavigatorItemId":
            out = []
            for row in args["navigatorItemIds"]:
                database = self.nav_databases.get(row["navigatorItemId"]["guid"])
                if database is None:
                    out.append(deepcopy(DOCUMENTS_FIXTURE["no_database"]))
                else:
                    out.append({"databaseId": {"guid": database}})
            return ok({"addOnCommandResponse": {"databases": out}})
        if name == "CreateLayoutSubset":
            # Shapes from the Tapir 1.7.0 source (DocumentCreationCommands.cpp); not live.
            book = self.navigator_trees["LayoutBook"]
            out = []
            for data in args["subsetsData"]:
                parent = book
                if "parentNavigatorItemId" in data:
                    wanted = data["parentNavigatorItemId"]["guid"]
                    parent = next(
                        n
                        for n in self._nav_items_of(book)
                        if n["navigatorItemId"]["guid"] == wanted
                    )
                guid = str(uuid4()).upper()
                parent.setdefault("children", []).append(
                    {
                        "navigatorItem": {
                            "navigatorItemId": {"guid": guid},
                            "type": "SubSetItem",
                            "name": data["name"],
                            "prefix": data.get("ownPrefix", ""),
                            "uiId": "",
                        }
                    }
                )
                out.append({"navigatorItemId": {"guid": guid}})
            return ok({"addOnCommandResponse": {"navigatorItems": out}})
        if name in ("CreateWorksheets", "CreateDetails", "CreateLayout"):
            return ok({"addOnCommandResponse": {"databases": self._create_documents(name, args)}})
        if name == "GetAllProperties":
            return ok(
                {
                    "addOnCommandResponse": {
                        "properties": deepcopy(self.custom_properties),
                        "propertyGroups": deepcopy(self.property_groups),
                    }
                }
            )
        if name == "CreatePropertyGroups":
            out = []
            for position, row in enumerate(args["propertyGroups"]):
                group = row["propertyGroup"]
                taken = any(g["name"] == group["name"] for g in self.property_groups)
                if position in self.property_group_errors or taken:
                    error = self.property_group_errors.get(position)
                    out.append(deepcopy(error or PROPERTY_DEFINITIONS_FIXTURE["group_failed"]))
                    continue
                guid = str(uuid4()).upper()
                self.property_groups.append(
                    {
                        "propertyGroupId": {"guid": guid},
                        "name": group["name"],
                        "description": group.get("description", ""),
                        "isCustom": True,
                    }
                )
                out.append({"propertyGroupId": {"guid": guid}})
            return ok({"addOnCommandResponse": {"propertyGroupIds": out}})
        if name == "CreatePropertyDefinitions":
            out = []
            for position, row in enumerate(args["propertyDefinitions"]):
                if position in self.property_create_errors:
                    out.append(deepcopy(self.property_create_errors[position]))
                    continue
                out.append(self._create_property(row["propertyDefinition"]))
            return ok({"addOnCommandResponse": {"propertyIds": out}})
        if name in ("LockElements", "UnlockElements"):
            guids = [e["elementId"]["guid"] for e in args["elements"]]
            if self.lock_refused or any(g not in self.elements for g in guids):
                key = "lock_failed" if name == "LockElements" else "unlock_failed"
                return ok({"addOnCommandResponse": deepcopy(LOCKS_ZONES_FIXTURE[key])})
            if not self.lock_ignored:
                if name == "LockElements":
                    self.locked_elements.update(guids)
                else:
                    self.locked_elements.difference_update(guids)
            return ok({"addOnCommandResponse": deepcopy(LOCKS_ZONES_FIXTURE["execution_ok"])})
        if name == "UpdateZones":
            if self.zone_update_refused:
                failed = LOCKS_ZONES_FIXTURE["update_zones_failed"]
                return ok({"addOnCommandResponse": deepcopy(failed)})
            self.zone_updates.append(deepcopy(args))
            return ok({"addOnCommandResponse": deepcopy(LOCKS_ZONES_FIXTURE["execution_ok"])})
        if name == "GetLayers":
            by_guid = {layer_guid(i): i for i, n in self.layers.items() if n is not None}
            out = []
            for attribute in args["attributeIds"]:
                index = by_guid.get(attribute["attributeId"]["guid"].upper())
                if index is None:
                    out.append(deepcopy(LAYERS_FIXTURE["get_error"]))
                    continue
                flags = {
                    "isHidden": False,
                    "isLocked": False,
                    "isWireframe": False,
                    "intersectionGroupNr": 1,
                    **self.layer_flags.get(index, {}),
                }
                wanted = args.get("fields", list(flags))
                out.append(
                    {
                        "attributeId": {"guid": layer_guid(index)},
                        "index": index,
                        "name": self.layers[index],
                        **{k: v for k, v in flags.items() if k in wanted},
                    }
                )
            return ok({"addOnCommandResponse": {"layers": out}})
        if (
            name == "CreateLayers"
            and args.get("overwriteExisting") is True
            and any(
                any(
                    key in data
                    for key in ("isHidden", "isLocked", "isWireframe", "intersectionGroupNr")
                )
                for data in args["layerDataArray"]
            )
        ):
            out = []
            for index, data in enumerate(args["layerDataArray"]):
                guid = data["attributeId"]["guid"]
                target = next((i for i in self.layers if layer_guid(i) == guid), None)
                if index in self.layer_settings_errors:
                    out.append(deepcopy(self.layer_settings_errors[index]))
                    continue
                if target is None:
                    # The native generic base can CREATE if the selected attribute vanished.
                    if data["name"] in self.layers.values():
                        out.append(deepcopy(LAYERS_FIXTURE["already_exists"]))
                        continue
                    target = max(self.layers, default=0) + 1
                    self.layers[target] = data["name"]
                if not self.layer_settings_ignored:
                    self.layers[target] = data["name"]
                    self.layer_flags.setdefault(target, {}).update(
                        {
                            k: v
                            for k, v in data.items()
                            if k in ("isHidden", "isLocked", "isWireframe", "intersectionGroupNr")
                        }
                    )
                out.append({"attributeId": {"guid": layer_guid(target)}})
            return ok({"addOnCommandResponse": {"attributeIds": out}})
        if name == "CreateLayerCombinations" and not args.get("overwriteExisting", False):
            out = []
            for data in args["layerCombinationDataArray"]:
                if any(
                    row["name"].casefold() == data["name"].casefold()
                    for row in self.layer_combinations.values()
                ):
                    out.append({"error": {"code": -1, "message": "Layer combination exists"}})
                    continue
                index = max(self.layer_combinations, default=0) + 1
                states = {}
                for layer in data["layers"]:
                    layer_index = next(
                        (i for i in self.layers if layer_guid(i) == layer["attributeId"]["guid"]),
                        None,
                    )
                    if layer_index is not None:
                        states[layer_index] = {k: v for k, v in layer.items() if k != "attributeId"}
                self.layer_combinations[index] = {"name": data["name"], "layers": states}
                out.append({"attributeId": {"guid": combination_guid(index)}})
            return ok({"addOnCommandResponse": {"attributeIds": out}})
        if name in RENAME_COMMANDS or (
            name in RENAME_OVERWRITES and args.get("overwriteExisting") is True
        ):
            return self._rename(name, args)
        if name == "CreateSurfaces":
            # Tapir 1.7.0 source (CreateAttributesCommandBase, CreateSurfaces); not live.
            # A new surface starts zeroed: fields not sent stay 0.
            assert args.get("overwriteExisting") is False
            out = []
            for data in args["surfaceDataArray"]:
                if data["name"].casefold() in {n.casefold() for n in self.surfaces.values()}:
                    out.append({"error": {"code": -2130313094, "message": "Already exists."}})
                    continue
                index = max(self.surfaces, default=0) + 1
                self.surfaces[index] = data["name"]
                row = {k: 0.0 for k in SURFACE_NUMBERS} | {"materialType": "General"}
                row |= {k: {"red": 0.0, "green": 0.0, "blue": 0.0} for k in SURFACE_COLORS}
                row |= {k: deepcopy(v) for k, v in data.items() if k != "name"}
                if self.surface_type_ignored:
                    row["materialType"] = "General"
                self.surface_details[surface_guid(index)] = row
                out.append({"attributeId": {"guid": surface_guid(index)}})
            return ok({"addOnCommandResponse": {"attributeIds": out}})
        if name == "GetSurfaces":
            out = []
            for entry in args["attributeIds"]:
                guid = entry["attributeId"]["guid"]
                index = next((i for i in self.surfaces if surface_guid(i) == guid), None)
                if index is None:
                    out.append({"error": {"code": -2130313112,
                                "message": "Failed to retrieve attribute."}})  # fmt: skip
                    continue
                details = self.surface_details.get(guid, SURFACE_DEFAULT)
                out.append({"attributeId": {"guid": guid}, "index": index,
                            "name": self.surfaces[index], **deepcopy(details)})  # fmt: skip
            return ok({"addOnCommandResponse": {"surfaces": out}})
        if name == "CreateLayers":
            assert args.get("overwriteExisting") is False
            out = []
            for position, data in enumerate(args["layerDataArray"]):
                if position in self.layer_create_errors:
                    out.append(deepcopy(self.layer_create_errors[position]))
                elif data["name"] in self.layers.values():
                    out.append(deepcopy(LAYERS_FIXTURE["already_exists"]))
                else:
                    index = max(self.layers, default=0) + 1
                    self.layers[index] = data["name"]
                    self.layer_flags[index] = {k: v for k, v in data.items() if k != "name"}
                    out.append({"attributeId": {"guid": layer_guid(index)}})
            return ok({"addOnCommandResponse": {"attributeIds": out}})
        if name == "SetDetailsOfElements":
            out = []
            for position, row in enumerate(args["elementsWithDetails"]):
                guid = row["elementId"]["guid"]
                if position in self.layer_move_errors:
                    out.append(deepcopy(self.layer_move_errors[position]))
                elif guid not in self.elements:
                    out.append(deepcopy(LAYERS_FIXTURE["set_details_missing"]))
                else:
                    if not self.layer_move_ignored:
                        current = self.details.setdefault(guid, {"type": self.elements[guid]})
                        current.update(row["details"])
                    out.append(deepcopy(LAYERS_FIXTURE["set_details_ok"]))
            return ok({"addOnCommandResponse": {"executionResults": out}})
        if name == "GetAttributesByType" and args["attributeType"] == "LayerCombination":
            rows = [
                {"attributeId": {"guid": combination_guid(i)}, "index": i, "name": c["name"]}
                for i, c in self.layer_combinations.items()
            ]
            return ok({"addOnCommandResponse": {"attributes": rows}})
        if name == "GetLayerCombinations":
            out = []
            for row in args["attributes"]:
                guid = row["attributeId"]["guid"]
                index = next(
                    (i for i in self.layer_combinations if combination_guid(i) == guid), None
                )
                if index is None:
                    out.append(
                        {
                            "error": {
                                "code": -2130313112,
                                "message": "Failed to retrieve layer combination attribute.",
                            }
                        }
                    )
                    continue
                if index in self.layer_combination_read_errors:
                    out.append(deepcopy(self.layer_combination_read_errors[index]))
                    continue
                combination = self.layer_combinations[index]
                layers = [
                    {
                        "attributeId": {"guid": layer_guid(layer)},
                        "isHidden": False,
                        "isLocked": False,
                        "isWireframe": False,
                        "intersectionGroupNr": 1,
                        **combination["layers"].get(layer, {}),
                    }
                    for layer in self.layers
                ]
                out.append(
                    {
                        "layerCombination": {
                            "attributeId": {"guid": guid},
                            "attributeIndex": index,
                            "name": combination["name"],
                            "layers": layers,
                        }
                    }
                )
            return ok({"addOnCommandResponse": {"layerCombinations": out}})
        if name == "GetAttributesByType" and args["attributeType"] == "Surface":
            rows = [
                {"attributeId": {"guid": surface_guid(i)}, "index": i, "name": n}
                for i, n in self.surfaces.items()
            ]
            return ok({"addOnCommandResponse": {"attributes": rows}})
        if name == "GetAttributesByType" and args["attributeType"] == "ZoneCategory":
            rows = [
                {k: deepcopy(r[k]) for k in ("attributeId", "index", "name")}
                for r in self.zone_categories.values()
            ]
            return ok({"addOnCommandResponse": {"attributes": rows}})
        if name == "CreateZoneCategories":
            # Shapes from the Tapir 1.7.0 source (AttributeCommands.cpp); not live captured.
            assert args.get("overwriteExisting") is False
            out = []
            for index, data in enumerate(args["zoneCategoryDataArray"]):
                assert set(data) <= {"name", "categoryCode", "color"}
                taken = {r["name"] for r in self.zone_categories.values()}
                if index in self.create_errors or data["name"] in taken:
                    error = {"error": {"code": -2130313081, "message": "Already exists."}}
                    out.append(deepcopy(self.create_errors.get(index, error)))
                    continue
                guid = str(uuid4()).upper()
                first = next(iter(self.zone_categories.values()), {})
                self.zone_categories[guid] = {
                    "attributeId": {"guid": guid},
                    "index": str(len(self.zone_categories) + 1),
                    "name": data["name"],
                    "categoryCode": data.get("categoryCode", ""),
                    "color": dict(data.get("color", {"red": 1.0, "green": 1.0, "blue": 1.0})),
                    "stampName": first.get("stampName", ""),
                }
                if self.zone_category_code_stored is not None:
                    self.zone_categories[guid]["categoryCode"] = self.zone_category_code_stored
                out.append({"attributeId": {"guid": guid}})
            return ok({"addOnCommandResponse": {"attributeIds": out}})
        if name == "GetZoneCategories":
            out = []
            for item in args["attributeIds"]:
                row = self.zone_categories.get(item["attributeId"]["guid"])
                if row is None:
                    error = {"code": -2130313100, "message": "Failed to retrieve attribute."}
                    out.append({"error": error})
                    continue
                keys = {"attributeId", "index", "name", *args.get("fields", [])}
                out.append({k: deepcopy(v) for k, v in row.items() if k in keys})
            return ok({"addOnCommandResponse": {"zoneCategories": out}})
        if name == "GetAttributesByType" and args["attributeType"] == "Composite":
            rows = [
                {k: deepcopy(r[k]) for k in ("attributeId", "index", "name")}
                for r in self.composites.values()
            ]
            return ok({"addOnCommandResponse": {"attributes": rows}})
        if name == "GetAttributesByType" and args["attributeType"] == "Line":
            return ok({"addOnCommandResponse": {"attributes": deepcopy(self.line_types)}})
        if name == "CreateComposites":
            # Shapes from the Tapir 1.7.0 source (AttributeCommands.cpp); not live captured.
            assert args.get("overwriteExisting") is False
            out = []
            for index, data in enumerate(args["compositeDataArray"]):
                assert set(data) <= {"name", "useWith", "skins", "separators"}
                taken = {r["name"] for r in self.composites.values()}
                if index in self.create_errors or data["name"] in taken:
                    error = {"error": {"code": -2130313081, "message": "Composite already exists."}}
                    out.append(deepcopy(self.create_errors.get(index, error)))
                    continue
                if len(data["separators"]) != len(data["skins"]) + 1:
                    out.append({"error": {"code": -1, "message": "Invalid separator count."}})
                    continue
                skins = deepcopy(data["skins"])
                for skin in skins:
                    assert set(skin) == {"type", "buildingMaterialId", "framePen", "thickness"}
                    if self.composite_thickness_stored is not None:
                        skin["thickness"] = self.composite_thickness_stored
                guid = str(uuid4()).upper()
                self.composites[guid] = {
                    "attributeId": {"guid": guid},
                    "index": len(self.composites) + 3,
                    "name": data["name"],
                    "useWith": list(data.get("useWith", [])),
                    "skins": skins,
                    "separators": deepcopy(data["separators"]),
                }
                out.append({"attributeId": {"guid": guid}})
            return ok({"addOnCommandResponse": {"attributeIds": out}})
        if name == "GetAttributesByType" and args["attributeType"] == "Profile":
            rows = [
                {k: deepcopy(row[k]) for k in ("attributeId", "index", "name")}
                for row in self.profiles.values()
            ]
            return ok({"addOnCommandResponse": {"attributes": rows}})
        if name == "CreateProfiles":
            # Source-derived from Tapir 1.7.0 AttributeCommands.cpp; not a live capture.
            assert args.get("overwriteExisting") is False
            out = []
            for data in args["profileDataArray"]:
                source = data.get("sourceAttributeId", {}).get("attributeId", {}).get("guid")
                if (source is not None and source not in self.profiles) or any(
                    row["name"] == data["name"] for row in self.profiles.values()
                ):
                    out.append({"error": {"code": -1, "message": "Profile create failed."}})
                    continue
                guid = str(uuid4()).upper()
                row = deepcopy(self.profiles[source]) if source is not None else {}
                row.update(data)
                row.pop("sourceAttributeId", None)
                new_skins = row.pop("newSkins", [])
                if new_skins:
                    row.setdefault("skins", [])
                    for skin_index, skin in enumerate(new_skins):
                        contours = skin.pop("contours")
                        outline = [{"x": 0.0, "y": 0.0}]
                        ends = [0]
                        for contour in contours:
                            points = contour["polygonCoordinates"]
                            outline.extend(points)
                            outline.append(points[0])
                            ends.append(len(outline) - 1)
                        row["skins"].append(
                            {
                                "skinId": f"source-derived-{skin_index}",
                                **skin,
                                "outlineCoords": outline,
                                "outlineSubPolyEnds": ends,
                                "outlineArcs": [],
                                "edges": [],
                            }
                        )
                row.update(attributeId={"guid": guid}, index=str(len(self.profiles) + 1))
                self.profiles[guid] = row
                out.append({"attributeId": {"guid": guid}})
            return ok({"addOnCommandResponse": {"attributeIds": out}})
        if name == "GetProfiles":
            out = []
            for item in args["attributeIds"]:
                row = self.profiles.get(item["attributeId"]["guid"])
                if row is None:
                    out.append({"error": {"code": -1, "message": "Profile not found."}})
                else:
                    keys = {"attributeId", "index", "name", *args.get("fields", [])}
                    out.append({k: deepcopy(v) for k, v in row.items() if k in keys})
            return ok({"addOnCommandResponse": {"profiles": out}})
        if name == "GetComposites":
            out = []
            for entry in args["attributeIds"]:
                row = self.composites.get(entry["attributeId"]["guid"])
                if row is None:
                    out.append({"error": {"code": -2130313112, "message": "Not found."}})
                    continue
                keys = {"attributeId", "index", "name", *args.get("fields", ["useWith", "skins"])}
                out.append({k: deepcopy(v) for k, v in row.items() if k in keys})
            return ok({"addOnCommandResponse": {"composites": out}})
        if name == "GetAttributesByType" and args["attributeType"] == "Fill":
            return ok({"addOnCommandResponse": {"attributes": deepcopy(DRAFTING_FIXTURE["fills"])}})
        if name == "GetAttributesByType":
            assert args["attributeType"] == "BuildingMaterial"
            return ok(
                {
                    "addOnCommandResponse": {
                        "attributes": [
                            {key: deepcopy(row[key]) for key in ("attributeId", "index", "name")}
                            for row in self.building_materials.values()
                            if "error" not in row
                        ]
                    }
                }
            )
        if name == "GetBuildingMaterials":
            out = []
            for attribute in args["attributeIds"]:
                guid = attribute["attributeId"]["guid"]
                row = self.building_materials.get(guid, BUILDING_MATERIALS_FIXTURE["error"])
                if "error" in row:
                    out.append(deepcopy(row))
                else:
                    keys = {"attributeId", "index", "name", *args["fields"]}
                    out.append({key: deepcopy(value) for key, value in row.items() if key in keys})
            return ok({"addOnCommandResponse": {"buildingMaterials": out}})
        if name == "SetStories":
            # Shapes from the Tapir 1.7.0 source (ProjectCommands.cpp); not live captured.
            if self.set_stories_error is not None:
                result = {"success": False, "error": deepcopy(self.set_stories_error)}
                return ok({"addOnCommandResponse": result})
            rows = args["stories"]
            assert rows and all(set(r) <= {"index", "name", "level", "dispOnSections"}
                                and {"name", "level", "dispOnSections"} <= set(r)
                                for r in rows)  # fmt: skip
            first = rows[0].get("index", min(r["index"] for r in self.stories))
            self.stories = [
                {"index": first + n, "floorId": first + n + 1,
                 "dispOnSections": r["dispOnSections"], "level": r["level"], "name": r["name"]}
                for n, r in enumerate(rows)
            ]  # fmt: skip
            if self.set_stories_level_drift:
                self.stories[-1]["level"] += self.set_stories_level_drift
            return ok({"addOnCommandResponse": {"success": True}})
        if name == "GetStories":
            return ok({"addOnCommandResponse": {"stories": self.stories}})
        if name == "GetDetailsOfElements":
            out = []
            for e in args["elements"]:
                g = e["elementId"]["guid"]
                full = self.details.get(g, {"type": self.elements.get(g, "Unknown")})
                row = {key: deepcopy(value) for key, value in full.items() if key in args["fields"]}
                # Like Tapir 1.7.0: the key is only present when a cut fill was found.
                if "floorPlanPolygons" in args["fields"] and g in self.cut_fills:
                    row["floorPlanPolygons"] = self.cut_fills[g]
                out.append(row)
            return ok({"addOnCommandResponse": {"detailsOfElements": out}})
        if name == "FilterElements":
            # Tapir source-derived schema; not a live capture. No unlocking.
            assert args["filters"] == ["IsEditable"]
            return ok(
                {
                    "addOnCommandResponse": {
                        "elements": [
                            deepcopy(e)
                            for e in args["elements"]
                            if e["elementId"]["guid"] in self.elements
                            and e["elementId"]["guid"] not in self.locked_elements
                            and not self._on_locked_layer(e["elementId"]["guid"])
                        ]
                    }
                }
            )
        if name == "DeleteElements":
            fixture = json.loads(
                (
                    Path(__file__).parents[1]
                    / "fixtures"
                    / "tapir170_delete_elements_documented.json"
                ).read_text(encoding="utf-8")
            )
            rows = []
            for index, element in enumerate(args["elements"]):
                guid = element["elementId"]["guid"]
                if index in self.delete_errors:
                    rows.append(deepcopy(self.delete_errors[index]))
                elif guid in self.locked_elements:
                    rows.append(deepcopy(fixture["failure"]))
                else:
                    if not self.delete_ignored:
                        self.elements.pop(guid, None)
                        self.details.pop(guid, None)
                    rows.append(deepcopy(fixture["success"]))
            return ok({"addOnCommandResponse": {"executionResults": rows}})
        if name == "ModifyWalls":
            # Official Tapir source at 02691b5d; synthetic fixture, not live captured.
            fixture = json.loads(
                (
                    Path(__file__).parents[1] / "fixtures" / "tapir170_modify_walls_documented.json"
                ).read_text(encoding="utf-8")
            )
            rows = []
            for index, entry in enumerate(args["wallsWithDetails"]):
                guid = entry["elementId"]["guid"]
                if index in self.modify_wall_errors:
                    rows.append(deepcopy(self.modify_wall_errors[index]))
                    continue
                if self.elements.get(guid) != "Wall" or guid in self.locked_elements:
                    rows.append(deepcopy(fixture["failure"]))
                    continue
                if not self.modify_wall_ignored:
                    details = self.details[guid]["details"]
                    for key in ("height", "bottomOffset", "begCoordinate", "endCoordinate"):
                        if key in entry:
                            details[key] = deepcopy(entry[key])
                    if "height" in entry:
                        details["relativeTopStory"] = 0
                    if "thickness" in entry:
                        details["begThickness"] = entry["thickness"]
                    if "bottomOffset" in entry:
                        story = next(
                            s
                            for s in self.stories
                            if s["index"] == self.details[guid]["floorIndex"]
                        )
                        details["zCoordinate"] = story["level"] + entry["bottomOffset"]
                rows.append(deepcopy(fixture["success"]))
            return ok({"addOnCommandResponse": {"executionResults": rows}})
        if name in MODIFY_COMMANDS:
            return self._modify(name, args)
        if name in {"GetGDLParametersOfElements", "SetGDLParametersOfElements"}:
            # Official Tapir schema at 02691b5d and 1.7.3; synthetic fixture, not live captured.
            fixture = json.loads(
                (
                    Path(__file__).parents[1]
                    / "fixtures"
                    / "tapir170_gdl_parameters_documented.json"
                ).read_text(encoding="utf-8")
            )
            owners = {
                "Object", "Lamp", "Window", "Door", "Skylight", "Zone", "Label", "Drawing",
                "CurtainWallFrame", "CurtainWallPanel", "CurtainWallJunction",
                "CurtainWallAccessory",
            }  # fmt: skip
            if name == "GetGDLParametersOfElements":
                rows = []
                for element in args["elements"]:
                    guid = element["elementId"]["guid"]
                    # Tapir 1.7.3 source: libInd is looked up for these types only.
                    assert self.elements.get(guid) in owners | {None}, "unsafe type sent"
                    if guid not in self.elements:
                        rows.append({"error": {"code": -1, "message": "Not found element"}})
                    else:
                        parameters = self.gdl_parameters.setdefault(
                            guid, deepcopy(fixture["parameters"])
                        )
                        rows.append({"parameters": deepcopy(parameters)})
                return ok({"addOnCommandResponse": {"gdlParametersOfElements": rows}})
            rows = []
            old_angles = tuple(int(p) for p in (self.tapir_version or "0").split(".")) < (
                1, 7, 3
            )  # fmt: skip
            for index, entry in enumerate(args["elementsWithGDLParameters"]):
                guid = entry["elementId"]["guid"]
                if index in self.gdl_errors:
                    rows.append(deepcopy(self.gdl_errors[index]))
                    continue
                parameters = self.gdl_parameters.get(guid, [])
                failed = guid in self.locked_elements
                staged = deepcopy(parameters)
                for wanted in entry["gdlParameters"]:
                    matches = [p for p in staged if p["name"] == wanted["name"]]
                    if len(matches) != 1 or failed:
                        failed = True
                        break
                    value = deepcopy(wanted["value"])
                    if matches[0]["type"] == "Angle" and old_angles:
                        value = math.radians(value)  # ChangeAParameter took degrees
                    if not self.gdl_ignored:
                        matches[0]["value"] = value
                    if self.gdl_script is not None:
                        self.gdl_script(guid, staged)
                if failed:
                    rows.append(deepcopy(fixture["failure"]))
                else:
                    parameters[:] = staged
                    rows.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": rows}})
        if name in {"GetMarkerParametersOfElements", "SetMarkerParametersOfElements"}:
            # ElementGDLParameterCommands.cpp at Tapir 1.7.3; not a live capture.
            not_opening = {"error": {"code": -2130313084, "message": "not a window or a door"}}
            if name == "GetMarkerParametersOfElements":
                rows = []
                for element in args["elements"]:
                    guid = element["elementId"]["guid"]
                    if self.elements.get(guid) not in ("Window", "Door"):
                        rows.append(deepcopy(not_opening))
                    elif guid not in self.marker_parameters:
                        rows.append({"error": {"code": -1, "message": "has no marker."}})
                    else:
                        rows.append(
                            {
                                "libPart": {"name": "Marcador fixture"},
                                "parameters": deepcopy(self.marker_parameters[guid]),
                            }
                        )
                return ok({"addOnCommandResponse": {"markerParametersOfElements": rows}})
            rows = []
            for entry in args["elementsWithMarkerParameters"]:
                guid = entry["elementId"]["guid"]
                parameters = self.marker_parameters.get(guid)
                if parameters is None or guid in self.locked_elements | self.marker_refused:
                    rows.append({"success": False, "error": {"code": -1, "message": "marker"}})
                    continue
                for wanted in entry["markerParameters"]:
                    for row in parameters:
                        if row["name"] == wanted["name"] and not self.gdl_ignored:
                            row["value"] = deepcopy(wanted["value"])
                rows.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": rows}})
        if name == "RunParameterScriptOfElements":
            guids = [e["elementId"]["guid"] for e in args["elements"]]
            self.run_script_calls.append(guids)
            rows = []
            for guid in guids:
                if guid not in self.elements:
                    rows.append({"success": False, "error": {"code": -1, "message": "missing"}})
                    continue
                if self.gdl_script is not None and guid in self.gdl_parameters:
                    self.gdl_script(guid, self.gdl_parameters[guid])
                rows.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": rows}})
        if name == "RotateElements":
            # Schema source-confirmed at 02691b5d; not a live capture.
            fixture = json.loads(
                (
                    Path(__file__).parents[1]
                    / "fixtures"
                    / "tapir170_rotate_elements_documented.json"
                ).read_text(encoding="utf-8")
            )
            rows = []
            for index, entry in enumerate(args["elementsWithRotations"]):
                guid, rotation = entry["elementId"]["guid"], entry["rotation"]
                if index in self.rotate_errors:
                    rows.append(deepcopy(self.rotate_errors[index]))
                    continue
                if guid not in self.elements or guid in self.locked_elements:
                    rows.append(deepcopy(fixture["failure"]))
                    continue
                assert entry["copy"] is False
                origin, begin, end = (
                    rotation["origin"],
                    rotation["beginPoint"],
                    rotation["endPoint"],
                )
                angle = math.atan2(end["y"] - origin["y"], end["x"] - origin["x"]) - math.atan2(
                    begin["y"] - origin["y"], begin["x"] - origin["x"]
                )

                def rotated(p, origin=origin, angle=angle):
                    x, y = p["x"] - origin["x"], p["y"] - origin["y"]
                    return {
                        **p,
                        "x": origin["x"] + math.cos(angle) * x - math.sin(angle) * y,
                        "y": origin["y"] + math.sin(angle) * x + math.cos(angle) * y,
                    }

                if not self.rotate_ignored:
                    details = self.details.get(guid, {}).get("details", {})
                    for key in ("origin", "begCoordinate", "endCoordinate"):
                        if key in details:
                            details[key] = rotated(details[key])
                    for key in ("angle", "axisRotationAngle"):
                        if key in details:
                            details[key] += angle
                    default = BOUNDING_BOXES_FIXTURE["2d"]["boundingBoxes2D"][0]
                    row = deepcopy(self.bounding_boxes_2d.get(guid, default))
                    box = row["boundingBox2D"]
                    pts = [
                        rotated({"x": x, "y": y})
                        for x in (box["xMin"], box["xMax"])
                        for y in (box["yMin"], box["yMax"])
                    ]
                    row["boundingBox2D"] = {
                        "xMin": min(p["x"] for p in pts),
                        "xMax": max(p["x"] for p in pts),
                        "yMin": min(p["y"] for p in pts),
                        "yMax": max(p["y"] for p in pts),
                    }
                    self.bounding_boxes_2d[guid] = row
                rows.append(deepcopy(fixture["success"]))
            return ok({"addOnCommandResponse": {"executionResults": rows}})
        if name == "MoveElements":
            # Shape from Tapir 1.7.0 source (ElementCommands.cpp); not a live capture.
            out = []
            for index, entry in enumerate(args["elementsWithMoveVectors"]):
                g = entry["elementId"]["guid"]
                if index in self.move_errors:
                    out.append(deepcopy(self.move_errors[index]))
                    continue
                if g not in self.elements:
                    message = f"Failed to move element with guid {g}!"
                    out.append({"success": False, "error": {"code": -1, "message": message}})
                    continue
                if not self.move_ignored:
                    v = entry["moveVector"]
                    for dim, store in (
                        ("2D", self.bounding_boxes_2d),
                        ("3D", self.bounding_boxes_3d),
                    ):
                        default = BOUNDING_BOXES_FIXTURE[dim.lower()][f"boundingBoxes{dim}"][0]
                        row = store.get(g) or deepcopy(default)
                        box = row.get(f"boundingBox{dim}")
                        if box:
                            for key in box:
                                box[key] += v[key[0]]
                        store[g] = row
                out.append({"success": True})
            return ok({"addOnCommandResponse": {"executionResults": out}})
        if name == "CreateZones":
            # Tapir CreateZones source-confirmed at 02691b5d; not a live capture.
            fixture = json.loads(
                (
                    Path(__file__).parents[1] / "fixtures" / "tapir170_create_zones_documented.json"
                ).read_text(encoding="utf-8")
            )
            rows = []
            for index, zone in enumerate(args["zonesData"]):
                if index in self.create_errors:
                    rows.append(deepcopy(self.create_errors[index]))
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Zone"
                row = deepcopy(fixture["details"])
                row["floorIndex"] = zone["floorIndex"]
                points = deepcopy(zone["geometry"]["polygonCoordinates"])
                row["details"].update(
                    name=zone["name"],
                    numberStr=zone["numberStr"],
                    polygonOutline=points + [deepcopy(points[0])],
                )
                self.details[guid] = row
                rows.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": rows}})
        if name == "CreateBeams":
            # Source-confirmed at 02691b5d; synthetic fixture, not live captured.
            fixture = json.loads(
                (
                    Path(__file__).parents[1] / "fixtures" / "tapir170_create_beams_documented.json"
                ).read_text(encoding="utf-8")
            )
            rows = []
            for index, beam in enumerate(args["beamsData"]):
                if index in self.create_errors:
                    rows.append(deepcopy(self.create_errors[index]))
                    continue
                beam, extra = self._favored("Beam", beam)
                if "error" in extra:
                    rows.append(extra)
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Beam"
                row = deepcopy(fixture["details"])
                row["floorIndex"] = beam["floorIndex"]
                story = next(s for s in self.stories if s["index"] == beam["floorIndex"])
                row["details"].update(
                    {k: deepcopy(v) for k, v in beam.items() if k != "floorIndex"}
                )
                row["details"]["level"] = beam["zCoordinate"] - story["level"]
                row["details"].update(extra)
                self.details[guid] = row
                rows.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": rows}})
        if name == "CreateColumns":
            out = []
            for index, column in enumerate(args["columnsData"]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                column, extra = self._favored("Column", column)
                if "error" in extra:
                    out.append(extra)
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Column"
                row = deepcopy(
                    CREATE_COLUMNS_FIXTURE[
                        "circular_column_details" if column["circleBased"] else "column_details"
                    ]
                )
                row["floorIndex"] = column["floorIndex"]
                floor = next(s for s in self.stories if s["index"] == column["floorIndex"])
                coords = column["coordinates"]
                row["details"].update(
                    origin={"x": coords["x"], "y": coords["y"]},
                    height=column["height"],
                    zCoordinate=coords["z"],
                    bottomOffset=coords["z"] - floor["level"],
                    width=column["width"],
                    depth=column["depth"],
                    circleBased=column["circleBased"],
                    isWidthAndHeightLinked=(
                        column["circleBased"] or column["isWidthAndHeightLinked"]
                    ),
                    axisRotationAngle=column["axisRotationAngle"],
                    coreAnchor=column["coreAnchor"],
                )
                row["details"].update(extra)
                if "compositeId" in extra:
                    row["details"].pop("buildingMaterialId", None)
                self.details[guid] = row
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "GetAvailableLibraryParts":
            # GetAvailableLibraryParts confirmed in LibraryCommands.cpp/AddOnMain.cpp,
            # Tapir 1.7.0 at 02691b5d; synthetic fixture, not a live capture.
            fixture = json.loads(
                (
                    Path(__file__).parents[1]
                    / "fixtures"
                    / "tapir170_library_parts_documented.json"
                ).read_text(encoding="utf-8")
            )
            rows = (
                deepcopy(self.library_inventory)
                if self.library_inventory is not None
                else [
                    {
                        **deepcopy(fixture["response"]["libraryParts"][0]),
                        "guid": str(UUID(int=index)).upper(),
                        "index": index,
                        "documentName": name,
                        "fileName": f"{name}.gsm",
                    }
                    for index, name in enumerate(sorted(self.library_parts), 1)
                ]
                + [
                    {
                        **deepcopy(fixture["response"]["libraryParts"][0]),
                        "guid": str(UUID(int=1000 + index)).upper(),
                        "index": 1000 + index,
                        "documentName": name,
                        "fileName": f"{name}.gsm",
                        "typeId": "Lamp",
                    }
                    for index, name in enumerate(sorted(self.lamp_parts), 1)
                ]
            )
            return ok(
                {
                    "addOnCommandResponse": {
                        "libraryParts": rows,
                        "skippedCount": self.library_skipped_count,
                        "skippedSample": [],
                    }
                }
            )
        if name in ("CreateObjects", "CreateLamps"):
            # Shape and not-found error captured live on AC30 build 3001 BRA, Tapir 1.7.0
            # (CreateObjects); CreateLamps shares that code in the Tapir source, not live.
            lamp = name == "CreateLamps"
            kind = "Lamp" if lamp else "Object"
            out = []
            for index, obj in enumerate(args["lampsData" if lamp else "objectsData"]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                obj, extra = self._favored(kind, obj)
                if "error" in extra:
                    out.append(extra)
                    continue
                parts = self.lamp_parts if lamp else self.library_parts
                lookup = {n.casefold(): n for n in parts}
                found = lookup.get(obj["libraryPartName"].casefold())
                if found is None:
                    message = f"Not found library part with name '{obj['libraryPartName']}'"
                    out.append({"error": {"code": -2130313113, "message": message}})
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = kind
                self.details[guid] = {
                    "type": kind,
                    "floorIndex": obj["floorIndex"],
                    "layerIndex": 1,
                    "details": {
                        "libPart": {"name": found},
                        "origin": deepcopy(obj["coordinates"]),
                        "dimensions": {"x": 1.2, "y": 0.8, "z": 0.75},
                        "angle": obj.get("angle", 0.0) % math.tau,
                        **extra,
                    },
                }
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "GetFavoritesByType":
            return ok(
                {"addOnCommandResponse": {"favorites": self.favorites.get(args["elementType"], [])}}
            )
        if name in ("CreateWindows", "CreateDoors"):
            kind = "Window" if name == "CreateWindows" else "Door"
            key = "windowsData" if kind == "Window" else "doorsData"
            out = []
            for index, data in enumerate(args[key]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                wall = data["ownerWallId"]["guid"]
                if self.elements.get(wall) != "Wall":
                    out.append(deepcopy(CREATE_OPENINGS_FIXTURE["missing_wall_error"]))
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = kind
                row = deepcopy(CREATE_OPENINGS_FIXTURE[f"{kind.lower()}_details"])
                row["floorIndex"] = self.details.get(wall, {}).get("floorIndex", 0)
                details = row["details"]
                details["ownerElementId"] = {"guid": wall}
                details["centerOffset"] = data["centerOffset"]
                for field_name in ("sillHeight", "width", "height"):
                    if field_name in data:
                        details[field_name] = data[field_name]
                if "favoriteName" in data:
                    details["libPart"]["name"] = f"{data['favoriteName']} (peça)"
                self.details[guid] = row
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateRoofs":
            out = []
            for index, roof in enumerate(args["roofsData"]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Roof"
                row = deepcopy(ROOFS_TEXTS_FIXTURE["roof_details"])
                story = next(s for s in self.stories if s["index"] == roof["floorIndex"])
                row["floorIndex"] = roof["floorIndex"]
                details = row["details"]
                points = deepcopy(roof["polygonCoordinates"])
                structure = roof.get("structureType", self.roof_default_structure)
                details.update(
                    structureType=structure,
                    thickness=roof["thickness"] if structure == "Basic" else 0.30,
                    level=roof["level"] - story["level"],
                    zCoordinate=roof["level"],
                    polygonOutline=points + [deepcopy(points[0])],
                )
                if "pivotLine" in roof:
                    for key in ("eavesOverhang", "levels", "pivotPolygonOutline"):
                        details.pop(key)
                    details.update(
                        roofClass="SinglePlane",
                        angle=roof["angle"],
                        pivotLine={
                            "begin": deepcopy(roof["pivotLine"]["begCoordinate"]),
                            "end": deepcopy(roof["pivotLine"]["endCoordinate"]),
                        },
                    )
                else:
                    # Multi-plane: the outline is the pivot polygon; the contour grows.
                    details["pivotPolygonOutline"] = deepcopy(points)
                    grow = roof.get("eavesOverhang", details["eavesOverhang"])
                    details["eavesOverhang"] = grow
                    details["polygonOutline"] = [
                        {"x": p["x"] + grow, "y": p["y"] + grow} for p in points
                    ]
                    if "levels" in roof:
                        details["levels"] = [
                            {"height": v["levelHeight"], "angle": v["levelAngle"]}
                            for v in roof["levels"]
                        ]
                self.details[guid] = row
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateInteriorElevations":
            # Shapes from the Tapir 1.7.0 source (CreateInteriorElevationsCommand,
            # NavigatorCommands InteriorElevationItem); not captured live. One Project Map
            # item per segment is an assumption to confirm live.
            out = []
            for index, data in enumerate(args["interiorElevationsData"]):
                assert set(data) <= {"nodeCoordinates", "depth", "name", "id", "floorIndex"}
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "InteriorElevation"
                floor = data.get("floorIndex", 0)
                self.details[guid] = {
                    "type": "InteriorElevation",
                    "floorIndex": floor,
                    "layerIndex": 1,
                }
                for segment in range(len(data["nodeCoordinates"]) - 1):
                    self.navigator_trees["ProjectMap"].setdefault("children", []).append(
                        {
                            "navigatorItem": {
                                "navigatorItemId": {"guid": str(uuid4()).upper()},
                                "type": "InteriorElevationItem",
                                "name": self.section_stored_name or data.get("name", ""),
                                "prefix": "",
                                "uiId": f"{data.get('id', 'IE-01')}/{segment + 1}",
                                "customUiId": "id" in data,
                                "customName": True,
                            }
                        }
                    )
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateSections":
            # Shapes from the Tapir 1.7.0 source (CreateSectionsCommand, GetDetailsOfElements
            # header fields, NavigatorCommands SectionItem); not captured live.
            out = []
            for index, data in enumerate(args["sectionsData"]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "CutPlane"
                floor = data.get("floorIndex", 0) + (1 if self.section_wrong_floor else 0)
                self.details[guid] = {"type": "CutPlane", "floorIndex": floor, "layerIndex": 1}
                nav = str(uuid4()).upper()
                count = sum(n.get("type") == "SectionItem" for n in self._nav_items("ProjectMap"))
                self.navigator_trees["ProjectMap"].setdefault("children", []).append(
                    {
                        "navigatorItem": {
                            "navigatorItemId": {"guid": nav},
                            "type": "SectionItem",
                            "name": self.section_stored_name or data.get("name", ""),
                            "prefix": "",
                            "uiId": f"S-{count + 1:02d}",
                            "customUiId": False,
                            "customName": True,
                        }
                    }
                )
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name in DRAFTING_COMMANDS:
            kind, key = DRAFTING_COMMANDS[name]
            out = []
            for index, data in enumerate(args[key]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = kind
                details = deepcopy(DRAFTING_FIXTURE["details"][kind])
                for field_name in (
                    "begCoordinate",
                    "endCoordinate",
                    "origin",
                    "radius",
                    "closed",
                    "position",
                    "height",
                    "penIndex",
                    "begAngle",
                    "endAngle",
                    "linePenIndex",
                    "fillPenIndex",
                    "contourPenIndex",
                    "fillId",
                ):
                    if field_name in data and field_name in details:
                        details[field_name] = deepcopy(data[field_name])
                self.details[guid] = {
                    "type": kind,
                    "floorIndex": data.get("floorInd", 0),
                    "layerIndex": data.get("layerIndex", 1),
                    "details": details,
                }
                if "coordinates" in data:
                    shift = self.drafting_coordinate_shift
                    details["coordinates"] = [
                        {"x": q["x"] + shift, "y": q["y"]} for q in data["coordinates"]
                    ]
                    if kind == "Hatch":
                        # Not captured live: the check accepts a closing repeat or none.
                        details["coordinates"].append(dict(details["coordinates"][0]))
                if kind == "Circle":
                    # Archicad 30 reads a circle back as a full Arc (live, 14/10/2026).
                    self.elements[guid] = self.details[guid]["type"] = "Arc"
                    details |= {"begAngle": 0.0, "endAngle": 0.0}
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateKeynoteLabels":
            # Shape from the Tapir 1.7.0 source (KeynoteCommands.cpp); not live captured.
            out = []
            for index, label in enumerate(args["labelsData"]):
                assert set(label) <= {"keynoteItemId", "position", "contentFields"}
                item = self._keynote_item(label["keynoteItemId"]["guid"])
                if index in self.create_errors or item is None:
                    message = "Failed to get autotext tokens for the keynote item."
                    error = {"error": {"code": -2130313112, "message": message}}
                    out.append(deepcopy(self.create_errors.get(index, error)))
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Label"
                row = deepcopy(LABELS_FIXTURE["label_details"])
                row["floorIndex"] = self.shown_story
                details = row["details"]
                position = label["position"]
                details["begCoordinate"] = {
                    "x": position["x"] + self.keynote_label_shift,
                    "y": position["y"],
                }
                details["midCoordinate"] = {"x": position["x"] + 1.0, "y": position["y"] + 0.5}
                details["endCoordinate"] = {"x": position["x"] + 3.0, "y": position["y"] + 0.5}
                fields = label.get("contentFields") or ["Key", "Title", "Description", "Reference"]
                # Synthetic: what the autotext resolves to is not known from the source.
                details["text"] = "\n".join(str(item.get(f.lower(), "")) for f in fields)
                self.details[guid] = row
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateLabels":
            out = []
            for index, label in enumerate(args["labelsData"]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                parent = label.get("parentElementId", {}).get("guid")
                if parent is not None and parent not in self.elements:
                    error = {"code": -2130313112, "message": "Invalid parent element GUID"}
                    out.append({"error": error})
                    continue
                if parent is None and "begCoordinate" not in label:
                    out.append(deepcopy(LABELS_FIXTURE["missing_coordinate"]))
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Label"
                row = deepcopy(LABELS_FIXTURE["label_details"])
                details = row["details"]
                if parent is not None:
                    row["floorIndex"] = self.details.get(parent, {}).get("floorIndex", 0)
                    details["ownerElementId"] = {"guid": parent.lower()}
                    details["ownerElementType"] = self.elements[parent]
                else:
                    row["floorIndex"] = label.get("floorInd", 0)
                if "begCoordinate" in label:
                    details["begCoordinate"] = dict(label["begCoordinate"])
                details["labelClass"] = label.get("labelClass", "Text")
                details["text"] = (
                    self.text_stored_as if self.text_stored_as is not None else label["text"]
                )
                details["style"].update(label.get("style", {}))
                self.details[guid] = row
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateTexts":
            out = []
            for index, text in enumerate(args["textsData"]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Text"
                row = deepcopy(ROOFS_TEXTS_FIXTURE["text_details"])
                row["floorIndex"] = text["floorIndex"]
                details = row["details"]
                details["position"] = {k: text["coordinate"][k] for k in ("x", "y")}
                details["text"] = (
                    self.text_stored_as if self.text_stored_as is not None else text["text"]
                )
                for key in ("angle", "height", "justification"):
                    if key in text:
                        details[key] = text[key]
                details["paragraphCount"] = details["text"].count("\n") + 1
                self.details[guid] = row
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateAssociativeDimensions":
            # Shapes from Tapir 1.7.0 source (CreateAssociativeDimensions, GetDimensionData);
            # not live. inIndex 1 and 2 are the wall reference line ends (Tapir example).
            out = []
            for index, data in enumerate(args["dimensionsData"]):
                assert set(data) <= {"referencePoint", "direction", "floorIndex", "witnessPoints"}
                walls = [w["elementId"]["guid"] for w in data["witnessPoints"]]
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                if any(self.elements.get(w) is None for w in walls):
                    message = "Failed to load referenced element for associative dimension point."
                    out.append({"error": {"code": -2130313112, "message": message}})
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Dimension"
                floor = data.get("floorIndex", self.details.get(walls[0], {}).get("floorIndex", 0))
                self.details[guid] = {
                    "type": "Dimension",
                    "floorIndex": floor + self.dimension_floor_shift,
                    "layerIndex": 1,
                    "details": {},
                }
                points = []
                for witness in data["witnessPoints"]:
                    wall = witness["elementId"]["guid"]
                    ends = self.details.get(wall, {}).get("details", {})
                    key = "begCoordinate" if witness.get("inIndex") == 1 else "endCoordinate"
                    at = dict(ends.get(key, {"x": 0.0, "y": 0.0}))
                    at["x"] += self.dimension_witness_shift
                    points.append(
                        {
                            "coordinate": at,
                            "line": False,
                            "inIndex": witness.get("inIndex", 0),
                            "baseElementId": {"guid": wall},
                        }
                    )
                self.dimension_data[guid] = {
                    "elementId": {"guid": guid},
                    "direction": dict(data["direction"]),
                    "dimensionLinePosition": dict(data["referencePoint"]),
                    "witnessPoints": points,
                }
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "GetDimensionData":
            out = []
            for element in args["elements"]:
                guid = element["elementId"]["guid"]
                if guid in self.dimension_data:
                    out.append(deepcopy(self.dimension_data[guid]))
                else:
                    error = {"code": -2130313100, "message": "Element is not a Dimension"}
                    out.append({"error": error})
            return ok({"addOnCommandResponse": {"dimensionsData": out}})
        if name == "CreateWallThicknessDimensions":
            # Shapes from Tapir 1.7.0 source (ExtendedElementCommands.cpp); not live.
            out = []
            for index, data in enumerate(args["dimensionsData"]):
                wall = data["wallId"]["guid"]
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                if self.elements.get(wall) != "Wall":
                    out.append(
                        {
                            "error": {
                                "code": -2130313100,
                                "message": "Failed to load wall for associative dimension.",
                            }
                        }
                    )
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Dimension"
                floor = self.details.get(wall, {}).get("floorIndex", 0)
                self.details[guid] = {
                    "type": "Dimension",
                    "floorIndex": floor + self.dimension_floor_shift,
                    "layerIndex": 1,
                    "details": {},
                }
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateOpenings":
            # Shapes from Tapir 1.7.0 source (CreateOpenings); not live.
            out = []
            for index, data in enumerate(args["openingsData"]):
                owner = data["ownerElementId"]["guid"].upper()
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                if self.elements.get(owner) is None:
                    error = {"code": -2130313100, "message": "Failed to create opening."}
                    out.append({"error": error})
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Opening"
                floor = self.details.get(owner, {}).get("floorIndex", 0)
                self.details[guid] = {
                    "type": "Opening",
                    "floorIndex": floor,
                    "layerIndex": 1,
                    "details": {},
                }
                if not self.opening_unhosted:
                    self.hosted_openings.setdefault(owner, []).append(guid)
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "GetConnectedElements":
            # Shapes from Tapir 1.7.0 source (ConnectedElementsOrError); not live.
            if self.connected_error:
                return ok({"addOnCommandResponse": {"error": {"code": -1, "message": "failed"}}})
            rows = []
            for item in args["elements"]:
                owner = item["elementId"]["guid"].upper()
                found = (
                    self.hosted_openings.get(owner, [])
                    if args.get("connectedElementType") == "Opening"
                    else []
                )
                rows.append({"elements": [self._id(g) for g in found]})
            return ok({"addOnCommandResponse": {"connectedElements": rows}})
        if name == "CreateStairs":
            # Tapir 1.7.0 source: GetDetailsOfElements has no Stair branch, so details hold
            # only its "Not yet supported" error. The 3D box (flight centred on the
            # baseline, tool default 1.2 m wide and 3.0 m high) is synthetic, not live.
            out = []
            for index, stair in enumerate(args["stairsData"]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                stair, extra = self._favored("Stair", stair)
                if "error" in extra:
                    out.append(extra)
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Stair"
                self.details[guid] = {
                    "type": "Stair",
                    "floorIndex": stair["floorIndex"],
                    "layerIndex": 1,
                    "details": {"error": "Not yet supported element type"},
                }
                (a, b), half = stair["baseLinePoints"], stair.get("flightWidth", 1.2) / 2
                length = math.hypot(b["x"] - a["x"], b["y"] - a["y"])
                nx, ny = -(b["y"] - a["y"]) / length * half, (b["x"] - a["x"]) / length * half
                xs = [p["x"] + d for p in (a, b) for d in (nx, -nx)]
                ys = [p["y"] + d for p in (a, b) for d in (ny, -ny)]
                z = stair["zCoordinate"] + self.stair_box_drop
                self.bounding_boxes_3d[guid] = {
                    "boundingBox3D": {
                        "xMin": min(xs), "yMin": min(ys), "zMin": z,
                        "xMax": max(xs), "yMax": max(ys),
                        "zMax": z + stair.get("totalHeight", 3.0),
                    }
                }  # fmt: skip
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateMorphs":
            # Shapes from Tapir 1.7.0 source (CreateMorphs, AddMorphBodyFromMemo); not live.
            # morph_open_body copies the live AC30 result of the `size` box (20/10/2026):
            # a Surface body with five faces and isClosed false.
            out = []
            for index, morph in enumerate(args["morphsData"]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Morph"
                base, body = morph["basePoint"], morph["body"]
                size = {k: max(v[k] for v in body["vertices"]) for k in "xyz"}
                polygons = deepcopy(body["polygons"])
                closed = not self.morph_open_body
                if self.morph_open_body:
                    polygons = polygons[1:]
                self.details[guid] = {
                    "type": "Morph",
                    "floorIndex": morph["floorIndex"],
                    "layerIndex": 1,
                    "details": {
                        "origin": deepcopy(base),
                        "xAxis": {"x": 1.0, "y": 0.0, "z": 0.0},
                        "yAxis": {"x": 0.0, "y": 1.0, "z": 0.0},
                        "zAxis": {"x": 0.0, "y": 0.0, "z": 1.0},
                        "castShadow": True,
                        "receiveShadow": True,
                        "isAutoOnStoryVisibility": True,
                        "body": {
                            "bodyType": body["bodyType"] if closed else "Surface",
                            "edgeDefault": "SoftHidden",
                            "isClosed": closed,
                            "vertices": deepcopy(body["vertices"]),
                            "polygons": polygons,
                        },
                    },
                }
                shift = self.morph_box_shift
                self.bounding_boxes_3d[guid] = {
                    "boundingBox3D": {
                        "xMin": base["x"] + shift,
                        "yMin": base["y"],
                        "zMin": base["z"],
                        "xMax": base["x"] + size["x"] + shift,
                        "yMax": base["y"] + size["y"],
                        "zMax": base["z"] + size["z"],
                    }
                }
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateMeshes":
            out = []
            for index, mesh in enumerate(args["meshesData"]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                mesh, extra = self._favored("Mesh", mesh)
                if "error" in extra:
                    out.append(extra)
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Mesh"
                row = deepcopy(MESHES_FIXTURE["mesh_details"])
                row["floorIndex"] = mesh["floorIndex"]
                points = deepcopy(mesh["polygonCoordinates"])
                row["details"].update(
                    {
                        k: deepcopy(mesh[k])
                        for k in ("level", "skirtType", "skirtLevel", "ridges", "showLines")
                    }
                )
                row["details"]["level"] += self.mesh_base_shift
                row["details"].update(
                    polygonCoordinates=points + [deepcopy(points[0])],
                    polygonArcs=deepcopy(mesh.get("polygonArcs", [])),
                    holes=deepcopy(mesh.get("holes", [])),
                )
                self.details[guid] = row
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateSlabs":
            out = []
            for index, slab in enumerate(args["slabsData"]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                slab, extra = self._favored("Slab", slab)
                if "error" in extra:
                    out.append(extra)
                    continue
                guid = str(uuid4()).upper()
                self.elements[guid] = "Slab"
                row = deepcopy(CREATE_SLABS_FIXTURE["slab_details"])
                row["floorIndex"] = slab["floorIndex"]
                floor = next(s for s in self.stories if s["index"] == slab["floorIndex"])
                points = deepcopy(slab["polygonCoordinates"])
                row["details"].update(
                    thickness=slab["thickness"],
                    level=slab["level"] - floor["level"],
                    zCoordinate=slab["level"],
                    referencePlaneLocation=slab["referencePlaneLocation"],
                    polygonOutline=points + [deepcopy(points[0])],
                    holes=deepcopy(slab["holes"]),
                )
                row["details"].update(extra)
                if "compositeId" in extra:
                    row["details"].pop("buildingMaterialId", None)
                self.details[guid] = row
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        if name == "CreateWalls":
            out = []
            for index, wall in enumerate(args["wallsData"]):
                if index in self.create_errors:
                    out.append(deepcopy(self.create_errors[index]))
                    continue
                if not {"height", "thickness"} <= set(wall):
                    # Tapir 1.7.0 refuses the whole command by its schema, favorite or
                    # not (live 21/10/2026); this message and code are synthetic.
                    error = {"code": 4001, "message": "Invalid command parameters: required"}
                    return ok({"addOnCommandResponse": {"error": error}})
                wall, extra = self._favored("Wall", wall)
                if "error" in extra:
                    out.append(extra)
                    continue
                # Tapir 1.7.0 sets the structure and an unlinked top over any favorite
                # (CreateWallsCommand source; Basic seen live 21/10/2026).
                for key in ("structureType", "compositeId", "buildingMaterialId"):
                    extra.pop(key, None)
                extra["relativeTopStory"] = 0
                if "compositeId" in wall:
                    extra.update(structureType="Composite", compositeId=wall["compositeId"])
                guid = str(uuid4()).upper()
                self.elements[guid] = "Wall"
                row = deepcopy(CREATE_WALLS_FIXTURE["wall_details"])
                row["floorIndex"] = wall["floorIndex"]
                floor = next(s for s in self.stories if s["index"] == wall["floorIndex"])
                row["details"].update(
                    begCoordinate=wall["begCoordinate"],
                    endCoordinate=wall["endCoordinate"],
                    height=wall["height"],
                    begThickness=wall["thickness"],
                    endThickness=wall["thickness"],
                    bottomOffset=wall["zCoordinate"],
                    zCoordinate=floor["level"] + wall["zCoordinate"],
                    offset=wall["offset"],
                    referenceLineLocation=wall["referenceLineLocation"],
                )
                row["details"].update(extra)
                if "compositeId" in extra:
                    row["details"].pop("buildingMaterialId", None)
                self.details[guid] = row
                out.append(self._id(guid))
            return ok({"addOnCommandResponse": {"elements": out}})
        return ok({"addOnCommandResponse": {"error": {"code": 1, "message": f"Unknown {name}"}}})

    # Tool defaults for fields a favorite-based item leaves out; synthetic, not live.
    TOOL_DEFAULTS = {
        "Wall": {
            "height": 3.0, "thickness": 0.3, "zCoordinate": 0.0, "offset": 0.0,
            "referenceLineLocation": "Center",
        },
        "Slab": {"thickness": 0.2},
        "Column": {
            "height": 3.0, "width": 0.3, "depth": 0.3, "circleBased": False,
            "isWidthAndHeightLinked": False,
        },
        "Beam": {"width": 0.2, "height": 0.4},
        "Object": {"angle": 0.0},
        "Lamp": {"angle": 0.0},
        "Mesh": {
            "skirtType": "SurfaceOnlyWithoutSkirt", "skirtLevel": 1.0, "ridges": "AllSharp",
            "showLines": True,
        },
    }  # fmt: skip

    def _favored(self, kind: str, data: dict) -> tuple[dict, dict]:
        """The item as Tapir sees it after the favorite, and the favorite's details."""
        name = data.get("favoriteName")
        if name is None:
            return data, {}
        if name not in self.favorites.get(kind, []):
            # Message from the Tapir 1.7.0 source; the code is synthetic.
            message = f"Failed to apply favoriteName '{name}' to the {kind} defaults."
            return {}, {"error": {"code": -2130313113, "message": message}}
        favorite = self.favorite_settings.get(name, {})
        merged = {**self.TOOL_DEFAULTS.get(kind, {}), **favorite.get("defaults", {}), **data}
        merged.pop("favoriteName")
        return merged, deepcopy(favorite.get("details", {}))

    def _floor(self, z: float) -> tuple[int, float]:
        """Tapir's GetFloorIndexAndOffset: the highest story at or below z."""
        found = None
        for story in sorted(self.stories, key=lambda s: s["index"]):
            if story["level"] > z:
                break
            found = story
        return (found["index"], z - found["level"]) if found else (0, z)

    def _modify(self, name: str, args: dict) -> dict:
        kind, key = MODIFY_COMMANDS[name]
        rows = []
        for index, entry in enumerate(args[key]):
            guid = entry["elementId"]["guid"]
            if index in self.modify_errors:
                rows.append(deepcopy(self.modify_errors[index]))
                continue
            if self.elements.get(guid) != kind or guid in self.locked_elements:
                rows.append(
                    deepcopy(
                        MESHES_FIXTURE["modify_error"]
                        if name == "ModifyMeshes"
                        else MODIFY_LABELS_FIXTURE["failure"]
                        if name == "ModifyLabels"
                        else MORPH_MODIFY_FAILURE
                        if name == "ModifyMorphs"
                        else MODIFY_ELEMENTS_FIXTURE["failures"][name]
                    )
                )
                continue
            if not self.modify_ignored:
                row = self.details[guid]
                details = row["details"]
                story = next(s for s in self.stories if s["index"] == row["floorIndex"])
                changes = {k: deepcopy(v) for k, v in entry.items() if k != "elementId"}
                if name == "ModifyMeshes":
                    changes = changes["meshData"]
                if name == "ModifyRoofs":
                    if details.get("roofClass") != "MultiPlane":
                        rows.append(
                            deepcopy(MODIFY_ELEMENTS_FIXTURE["failures"]["ModifyRoofsSingle"])
                        )
                        continue
                    if "level" in changes:  # absolute, Tapir picks the story
                        z = changes.pop("level")
                        row["floorIndex"], details["level"] = self._floor(z)
                        details["zCoordinate"] = z
                    if "levels" in changes:
                        details["levels"] = [
                            {"height": v["levelHeight"], "angle": v["levelAngle"]}
                            for v in changes.pop("levels")
                        ]
                if name == "ModifyTexts":
                    if "coordinate" in changes:
                        coordinate = changes.pop("coordinate")
                        details["position"] = {k: coordinate[k] for k in ("x", "y")}
                        row["floorIndex"] = changes.pop(
                            "floorIndex", self._floor(coordinate["z"])[0]
                        )
                    details.update(changes.pop("style", {}))
                    if "text" in changes:
                        changes["text"] = changes["text"].replace("\r\n", "\n")
                if "zCoordinate" in changes:  # slabs: absolute, Tapir picks the story
                    z = changes.pop("zCoordinate")
                    row["floorIndex"], details["level"] = self._floor(z)
                    details["zCoordinate"] = z
                if "coordinates" in changes:  # objects: absolute, Tapir picks the story
                    coordinates = changes.pop("coordinates")
                    row["floorIndex"], _ = self._floor(coordinates["z"])
                    details["origin"] = coordinates
                if name == "ModifyColumns" and "bottomOffset" in changes:
                    details["zCoordinate"] = story["level"] + changes["bottomOffset"]
                if name == "ModifyColumns" and "height" in changes:
                    details["relativeTopStory"] = 0
                if name == "ModifyBeams" and "level" in changes:
                    details["zCoordinate"] = story["level"] + changes["level"]
                if name in ("ModifyObjects", "ModifyLamps") and "dimensions" in changes:
                    # Live AC30 build 3001 BRA (14/10/2026): x and y change, the height
                    # (ZZYZX) does not, and dimensions.z always reads back as 0.
                    changes["dimensions"] = {**changes["dimensions"], "z": 0}
                if name == "ModifyMorphs" and "body" in changes:
                    # Tapir 1.7.0 rebuilds the whole body (BuildMorphBodyFromGeometry).
                    body = changes.pop("body")
                    details["body"] = {
                        "bodyType": body["bodyType"],
                        "edgeDefault": details.get("body", {}).get("edgeDefault", "SoftHidden"),
                        "isClosed": True,
                        "vertices": deepcopy(body["vertices"]),
                        "polygons": deepcopy(body["polygons"]),
                    }
                if name == "ModifyLabels":
                    if details.get("labelClass") == "Symbol" and set(changes) == {"symbolStyle"}:
                        details.setdefault("symbolStyle", {}).update(changes.pop("symbolStyle"))
                    elif details.get("labelClass") != "Text":
                        rows.append(deepcopy(MODIFY_LABELS_FIXTURE["failure"]))
                        continue
                    details.setdefault("style", {}).update(changes.pop("style", {}))
                    if "text" in changes:
                        changes["text"] = changes["text"].replace("\r\n", "\n").replace("\r", "\n")
                details.update(changes)
            rows.append(deepcopy(MODIFY_ELEMENTS_FIXTURE["success"]))
        return ok({"addOnCommandResponse": {"executionResults": rows}})

    def _rename(self, name: str, args: dict) -> dict:
        failed = {"success": False, "error": {"code": -2130313112, "message": "Failed to rename"}}
        missing_layers = name == "CreateLayerCombinations" and any(
            "layers" not in d for d in args["layerCombinationDataArray"]
        )
        if self.rename_call_refused or missing_layers:
            # Live AC30 build 3001 BRA, Tapir 1.7.0 (14/10/2026): a combination without
            # "layers" is refused by the schema check; the error code here is not captured.
            return fail(
                -2130313112,
                "Validation failed on schema rule 'required' at path "
                "'#/layerCombinationDataArray/0'",
            )
        if name == "RenameNavigatorItem":
            guid = args["navigatorItemId"]["guid"]
            nodes = [n for tree in self.navigator_trees.values() for n in self._nav_items_of(tree)]
            node = next((n for n in nodes if n["navigatorItemId"]["guid"] == guid), None)
            if 0 in self.rename_errors or node is None:
                self.rename_errors.pop(0, None)
                return ok({"addOnCommandResponse": deepcopy(failed)})
            if not self.rename_ignored:
                node["name"], node["customName"] = args["newName"], True
            return ok({"addOnCommandResponse": {"success": True}})
        if name.startswith("Create"):
            key = {
                "CreateLayers": "layerDataArray",
                "CreateBuildingMaterials": "buildingMaterialDataArray",
                "CreateSurfaces": "surfaceDataArray",
                "CreateLayerCombinations": "layerCombinationDataArray",
            }[name]
            out = []
            for position, data in enumerate(args[key]):
                guid = data["attributeId"]["guid"]
                if name == "CreateBuildingMaterials":
                    store = {g: r for g, r in self.building_materials.items() if "error" not in r}
                    found = guid in store
                elif name == "CreateLayerCombinations":
                    assert data["layers"] == []  # never a layer table, only the name
                    table = self.layer_combinations
                    index = next((i for i in table if combination_guid(i) == guid), None)
                    found = index is not None
                else:
                    table = self.layers if name == "CreateLayers" else self.surfaces
                    make = layer_guid if name == "CreateLayers" else surface_guid
                    index = next((i for i in table if make(i) == guid), None)
                    found = index is not None
                if position in self.rename_errors or not found:
                    error = self.rename_errors.get(position)
                    out.append({"error": deepcopy(error or {"code": -1, "message": "Failed."})})
                    continue
                if not self.rename_ignored:
                    if name == "CreateBuildingMaterials":
                        self.building_materials[guid]["name"] = data["name"]
                    elif name == "CreateLayerCombinations":
                        table[index]["name"] = data["name"]
                        if self.combination_reset_on_rename:
                            table[index]["layers"] = {}
                    else:
                        table[index] = data["name"]
                out.append({"attributeId": {"guid": guid}})
            return ok({"addOnCommandResponse": {"attributeIds": out}})
        key = {
            "RenameFavorites": "renames",
            "UpdateClassificationSystems": "classificationSystems",
            "UpdateClassificationItems": "classificationItems",
            "UpdatePropertyGroups": "propertyGroups",
            "UpdatePropertyDefinitions": "propertyDefinitions",
        }[name]
        out = []
        for position, row in enumerate(args[key]):
            target = self._rename_target(name, row)
            if position in self.rename_errors or target is None:
                out.append(deepcopy(self.rename_errors.get(position, failed)))
                continue
            if not self.rename_ignored:
                if name == "RenameFavorites":
                    names = target
                    names[names.index(row["oldName"])] = row["newName"]
                elif name == "UpdatePropertyDefinitions":
                    target["propertyName"] = row["name"]
                else:
                    target.update({k: v for k, v in row.items() if k in ("id", "name")})
            out.append({"success": True})
        return ok({"addOnCommandResponse": {"executionResults": out}})

    def _rename_target(self, name: str, row: dict) -> Any:
        if name == "RenameFavorites":
            return next((n for n in self.favorites.values() if row["oldName"] in n), None)
        if name == "UpdatePropertyGroups":
            guid = row["propertyGroupId"]["guid"]
            groups = self.property_groups
            return next((g for g in groups if g["propertyGroupId"]["guid"] == guid), None)
        if name == "UpdatePropertyDefinitions":
            guid = row["propertyId"]["guid"]
            props = self.custom_properties
            return next((p for p in props if p["propertyId"]["guid"] == guid), None)
        if name == "UpdateClassificationSystems":
            guid = row["classificationSystemId"]["guid"]
            systems = self.classification_data["systems"]["classificationSystems"]
            return next((s for s in systems if s["classificationSystemId"]["guid"] == guid), None)
        guid = row["classificationItemId"]["guid"]
        stack = [
            entry["classificationItem"]
            for tree in self.classification_data["items"].values()
            for entry in tree["classificationItems"]
        ]
        while stack:
            item = stack.pop()
            if item["classificationItemId"]["guid"] == guid:
                return item
            stack += [c["classificationItem"] for c in item.get("children", [])]
        return None

    def _nav_items_of(self, tree: dict) -> list[dict]:
        out, stack = [], [tree]
        while stack:
            node = stack.pop()
            out.append(node)
            stack += [c["navigatorItem"] for c in node.get("children", [])]
        return out

    @staticmethod
    def _id(guid: str) -> dict:
        return {"elementId": {"guid": guid}}


def fake_transport(*instances: FakeArchicad) -> httpx.MockTransport:
    by_port = {i.port: i for i in instances}

    def handler(request: httpx.Request) -> httpx.Response:
        instance = by_port.get(request.url.port)
        if instance is None:
            raise httpx.ConnectError("Connection refused", request=request)
        body = json.loads(request.content)
        response = instance.handle(body)
        command = body.get("parameters", {}).get("addOnCommandId", {}).get("commandName")
        if instance.lose_mesh_response and command == "CreateMeshes":
            raise httpx.ReadTimeout(
                "Injected lost mesh response after model change", request=request
            )
        if instance.lose_section_response and command == "CreateInteriorElevations":
            raise httpx.ReadTimeout("Injected lost interior elevation response", request=request)
        if instance.lose_section_response and command == "CreateSections":
            raise httpx.ReadTimeout("Injected lost section response", request=request)
        if instance.lose_create_response and command == "CreateWalls":
            raise httpx.ReadTimeout("Injected lost response after model change", request=request)
        if instance.lose_slab_response and command == "CreateSlabs":
            raise httpx.ReadTimeout(
                "Injected lost slab response after model change", request=request
            )
        if instance.lose_delete_response and command == "DeleteElements":
            raise httpx.ReadTimeout(
                "Injected lost deletion response after model change", request=request
            )
        if instance.lose_modify_wall_response and command == "ModifyWalls":
            raise httpx.ReadTimeout(
                "Injected lost wall-edit response after model change", request=request
            )
        if instance.lose_roof_response and command == "CreateRoofs":
            raise httpx.ReadTimeout("Injected lost roof response", request=request)
        if instance.lose_text_response and command == "CreateTexts":
            raise httpx.ReadTimeout("Injected lost text response", request=request)
        if instance.lose_rename_response and (
            command in RENAME_COMMANDS
            or body.get("command") == "API.RenameAttributeFolders"
            or (
                command in RENAME_OVERWRITES
                and body["parameters"].get("addOnCommandParameters", {}).get("overwriteExisting")
            )
        ):
            raise httpx.ReadTimeout("Injected lost rename response", request=request)
        if instance.lose_drafting_response and command in DRAFTING_COMMANDS:
            raise httpx.ReadTimeout("Injected lost drafting response", request=request)
        if instance.lose_layer_response and command in ("CreateLayers", "SetDetailsOfElements"):
            raise httpx.ReadTimeout("Injected lost layer response", request=request)
        if instance.lose_project_info_response and command == "SetProjectInfoField":
            raise httpx.ReadTimeout("Injected lost project info response", request=request)
        if instance.lose_keynote_response and str(command).startswith("CreateKeynote"):
            raise httpx.ReadTimeout("Injected lost keynote response", request=request)
        if instance.lose_attribute_property_response and command == "SetPropertyValuesOfAttributes":
            raise httpx.ReadTimeout("Injected lost attribute property response", request=request)
        if instance.lose_favorite_create_response and command == "CreateFavoritesFromElements":
            raise httpx.ReadTimeout("Injected lost favorite response", request=request)
        if instance.lose_favorite_response and command == "ApplyFavoritesToElements":
            raise httpx.ReadTimeout("Injected lost favorite response", request=request)
        if instance.lose_property_definition_response and command in (
            "CreatePropertyGroups",
            "CreatePropertyDefinitions",
        ):
            raise httpx.ReadTimeout("Injected lost property definition response", request=request)
        if instance.lose_document_response and command in (
            "CreateWorksheets",
            "CreateDetails",
            "CreateLayout",
        ):
            raise httpx.ReadTimeout("Injected lost document response", request=request)
        if instance.lose_lock_response and command in ("LockElements", "UnlockElements"):
            raise httpx.ReadTimeout("Injected lost lock response", request=request)
        if instance.lose_zone_update_response and command == "UpdateZones":
            raise httpx.ReadTimeout("Injected lost zone update response", request=request)
        if instance.lose_group_response and command == "CreateGroups":
            raise httpx.ReadTimeout("Injected lost group response", request=request)
        if instance.lose_label_response and command == "CreateLabels":
            raise httpx.ReadTimeout("Injected lost label response", request=request)
        if instance.lose_classification_response and (
            body.get("command") == "API.SetClassificationsOfElements"
        ):
            raise httpx.ReadTimeout("Injected lost classification response", request=request)
        if command in ("CreateIssue", "AttachElementsToIssue"):
            issue_write_count = sum(
                c in ("CreateIssue", "AttachElementsToIssue") for c in instance.tapir_calls
            )
            if instance.lose_issue_response_at == issue_write_count:
                raise httpx.ReadTimeout(
                    "Injected lost issue response after change", request=request
                )
        if instance.lose_view_settings_response and command == "SetViewSettings":
            raise httpx.ReadTimeout(
                "Injected lost view settings response after change", request=request
            )
        if instance.lose_layer_settings_response and command == "CreateLayers":
            raise httpx.ReadTimeout(
                "Injected lost layer-settings response after change", request=request
            )
        if instance.lose_modify_response and command in MODIFY_COMMANDS:
            raise httpx.ReadTimeout(
                "Injected lost element-edit response after model change", request=request
            )
        if instance.lose_marker_response and command == "SetMarkerParametersOfElements":
            raise httpx.ReadTimeout("Injected lost marker response", request=request)
        if instance.lose_gdl_response and command == "SetGDLParametersOfElements":
            raise httpx.ReadTimeout(
                "Injected lost GDL response after model change", request=request
            )
        if instance.lose_rotate_response and command == "RotateElements":
            raise httpx.ReadTimeout(
                "Injected lost rotation response after model change", request=request
            )
        if instance.lose_move_response and command == "MoveElements":
            raise httpx.ReadTimeout(
                "Injected lost move response after model change", request=request
            )
        if instance.lose_opening_response and command in ("CreateWindows", "CreateDoors"):
            raise httpx.ReadTimeout("lost opening response", request=request)
        if instance.lose_object_response and command == "CreateObjects":
            raise httpx.ReadTimeout(
                "Injected lost object response after model change", request=request
            )
        if instance.lose_zone_response and command == "CreateZones":
            raise httpx.ReadTimeout(
                "Injected lost zone response after model change", request=request
            )
        if instance.lose_beam_response and command == "CreateBeams":
            raise httpx.ReadTimeout(
                "Injected lost beam response after model change", request=request
            )
        if instance.lose_column_response and command == "CreateColumns":
            raise httpx.ReadTimeout(
                "Injected lost column response after model change", request=request
            )
        return httpx.Response(200, json=response)

    return httpx.MockTransport(handler)


# Source-derived Tapir 1.7.0 ModifyLabels response; not captured live.
MODIFY_LABELS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_modify_labels_documented.json").read_text(
        encoding="utf-8"
    )
)


# Source-derived command schemas and synthetic values; NOT a live capture.
ISSUES_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_issues_documented.json").read_text(
        encoding="utf-8"
    )
)


# NavigatorCommands.cpp tag 1.7.0 shapes; synthetic values, NOT captured live.
NAVIGATOR_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_navigator_documented.json").read_text(
        encoding="utf-8"
    )
)


# Tapir 1.7.0 source-derived Mesh shapes; synthetic values, NOT a live capture.
MESHES_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_meshes_documented.json").read_text(
        encoding="utf-8"
    )
)


# Source-derived Tapir 1.7.0 ViewSettings schemas; synthetic values, NOT live.
VIEW_SETTINGS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_view_settings_documented.json").read_text(
        encoding="utf-8"
    )
)


# IssueCommands.cpp 1.7.0: source-derived shapes, NOT a live capture.
COMMENTS_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_issue_comments_documented.json").read_text(
        encoding="utf-8"
    )
)


# NavigatorCommands.cpp 1.7.0: synthetic values, NOT a live capture.
VIEW_MAP_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "tapir170_view_map_documented.json").read_text(
        encoding="utf-8"
    )
)


def _view_map_node(root, guid):
    if root["navigatorItemId"]["guid"] == guid:
        return root
    for child in root.get("children", []):
        found = _view_map_node(child["navigatorItem"], guid)
        if found is not None:
            return found
    return None


def _classification_creation_parent(roots, guid):
    for wrapper in roots:
        row = wrapper["classificationItem"]
        if row["classificationItemId"]["guid"] == guid:
            return row
        found = _classification_creation_parent(row.get("children", []), guid)
        if found is not None:
            return found
    return None


# Actual capture: Windows, Archicad 30 build 3001 BRA, Tapir 1.7.0, 2026-10-15.
VIEW_MAP_ROOT_LIVE_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "ac30_3001_bra_view_map_root_live.json").read_text(
        encoding="utf-8"
    )
)
