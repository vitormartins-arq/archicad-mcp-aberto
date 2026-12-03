"""MCP server entry point (stdio)."""

from __future__ import annotations

import base64
import json
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any, Literal

from mcp.server.fastmcp import Context, FastMCP, Image
from mcp.types import TextContent

from archicad_mcp_aberto.connection import ArchicadClient, ports_from_env
from archicad_mcp_aberto.tools import (
    angle_dimensions,
    attribute_properties,
    attributes,
    attributes_details,
    camera_paths,
    classifications,
    collisions,
    design_options,
    documents,
    drafting,
    edit,
    element_structure,
    favorite_metadata,
    favorites,
    floor_backgrounds,
    gateway,
    groups,
    hotlinks,
    ifc,
    keynotes,
    level_dimensions,
    lighting_command_audit,
    locks,
    mep_creation,
    model_tasks,
    modify,
    object_replacement,
    openings,
    preview_images,
    profiles,
    project_info,
    project_location,
    project_resources,
    project_save,
    property_definitions,
    publisher,
    radial_dimensions,
    read,
    revisions,
    surface_management,
    view_image,
    write,
)
from archicad_mcp_aberto.tools import classification_systems as classification_systems_tool
from archicad_mcp_aberto.tools import composites as composites_tool
from archicad_mcp_aberto.tools import design_option_create as design_option_create_tool
from archicad_mcp_aberto.tools import drawings as drawings_tool
from archicad_mcp_aberto.tools import grids as grids_tool
from archicad_mcp_aberto.tools import hotlinks as hotlinks_tool
from archicad_mcp_aberto.tools import hotspot_dimensions as hotspot_dimensions_tool
from archicad_mcp_aberto.tools import interior_elevations as interior_elevations_tool
from archicad_mcp_aberto.tools import issues as issues_tool
from archicad_mcp_aberto.tools import labels as labels_tool
from archicad_mcp_aberto.tools import layer_settings as layer_settings_tool
from archicad_mcp_aberto.tools import layers as layers_tool
from archicad_mcp_aberto.tools import layout_book as layout_book_tool
from archicad_mcp_aberto.tools import mep as mep_tool
from archicad_mcp_aberto.tools import meshes as meshes_tool
from archicad_mcp_aberto.tools import model_tables as model_tables_tool
from archicad_mcp_aberto.tools import morphs as morphs_tool
from archicad_mcp_aberto.tools import navigator as navigator_tool
from archicad_mcp_aberto.tools import navigator_moves as navigator_moves_tool
from archicad_mcp_aberto.tools import parameters as parameters_tool
from archicad_mcp_aberto.tools import project_map_names as project_map_names_tool
from archicad_mcp_aberto.tools import renames as renames_tool
from archicad_mcp_aberto.tools import roofs as roofs_tool
from archicad_mcp_aberto.tools import room_views as room_views_tool
from archicad_mcp_aberto.tools import scenes as scenes_tool
from archicad_mcp_aberto.tools import schedules as schedules_tool
from archicad_mcp_aberto.tools import section_dimensions as section_dimensions_tool
from archicad_mcp_aberto.tools import sections as sections_tool
from archicad_mcp_aberto.tools import selection as selection_tool
from archicad_mcp_aberto.tools import solids as solids_tool
from archicad_mcp_aberto.tools import stairs as stairs_tool
from archicad_mcp_aberto.tools import stories as stories_tool
from archicad_mcp_aberto.tools import surfaces as surfaces_tool
from archicad_mcp_aberto.tools import texts as texts_tool
from archicad_mcp_aberto.tools import views as views_tool
from archicad_mcp_aberto.tools import voids as voids_tool
from archicad_mcp_aberto.tools import wall_dimensions as wall_dimensions_tool
from archicad_mcp_aberto.tools import window_capture as window_capture_tool
from archicad_mcp_aberto.tools import zone_categories as zone_categories_tool
from archicad_mcp_aberto.tools import zones as zones_tool
from archicad_mcp_aberto.tools import zones_read as zones_read_tool

INSTRUCTIONS = """\
Archicad MCP (read tools and safe wall and slab creation).
- Call discover_archicad first. It lists open instances with port, version, Tapir state
  and project name.
- With several instances open, ask the user which project to use and pass its port.
  Never pick the first one. Ports are not permanent identities.
- Lengths are in meters and angles in radians (SI), whatever the project display units.
- Lighting switching commands: follow docs/LIGHTING_COMMAND_STANDARD.md. Use one
  continuous uppercase spreadsheet-style sequence A...Z, AA...AZ, BA...; never
  restart per zone or add numeric zone prefixes. This supersedes the old rule.
  Fixtures AND individual control keys of the same real group share the SAME full
  identifier, including multi-letter codes and parallel/intermediate controls.
  Preserve groups across rooms/product types; use an explicit old-group to new-code
  map, never just strip old zone prefixes. Circuits and product IDs stay separate.
  The ACTUAL command label must contain ONLY uppercase letters: no circuit, zone
  or room prefix (never 01-A, 01A or 10-AA). Keep circuit data separately and fix
  GDL/representation, never erase the circuit. Use audit_lighting_commands on actual
  read-back and drawn-text evidence; missing evidence is not visual approval.
  Centralized panels are project-specific; verify visible slots and correspondence.
  Product code (e.g. L03), command (AA) and circuit/disjuntor are independent data
  with independent visibility controls. Hiding preserves data. Optional circuit text
  must be a separate annotation, never concatenated into the command. Verify actual
  element/view/MVO precedence and all eight visibility combinations; documentation
  is not proof of GDL implementation or live acceptance. Do not renumber already
  correct groups to repair a presentation-only problem.
  The supplied-record auditor does not read/render/change Archicad or recode models.
- Hydrosanitary dimensions: follow docs/HYDROSANITARY_DIMENSIONS.md. Position the
  first line exactly 0.50 m perpendicular from the identified facing native contour
  hotspot of the current 2D symbol, never the origin, text box or all-hotspot extrema.
  Resolve configuration/scale/rotation/reflection; no universal hotspot index.
  Record contour identity, side/normal and verify actual clearance plus an MCP image.
  This placement reference does not replace the physical measurement witness.
  Additional parallel-line spacing is separate; do not certify 0.70 m as 0.50 m.
  Policy/fixtures are documented; an automated hydro planner/auditor is not validated.
- AVAC labels: follow docs/AVAC_DOCUMENTATION_STANDARD.md. Use associative automatic IDs
  as TYPE identifiers: equal classification/model/specification/dimensions share the SAME
  repeated ID and schedules aggregate quantity. Never renumber identical units by instance;
  room/location/installation height alone do not create a new type. Capacities copied from
  favorites are not validated sizing; preserve 'to be determined' when applicable.
  (classification prefix + number only, e.g. SP01/CA01/CD01/PA01), parallel to the equipment's
  visible longitudinal axis (horizontal/vertical), at an actual native edge-midpoint hotspot
  read with list_element_hotspots. Never substitute the body center or object origin.
  If that midpoint hotspot is absent, derive the exact midpoint from two confirmed native
  corners of that edge; record it as derived, never invent a native hotspot identity.
  Stacked units use opposite edges. Verify native owner/anchor/orientation and an MCP image;
  keep text outside the equipment, rotating the label about its edge midpoint if needed.
  A Symbol's guide direction is not its rendered text angle; verify the actual image.
  do not claim a translated coordinate proves persistent Symbol hotspot binding.
- "busy" (error 4001) means an interaction is active, not proof of a hang or missing
  add-on. Follow docs/POPUP_RECOVERY.md: inspect the explicit target for a blocking
  dialog before asking the user. Prefer a supported MCP dialog action; if unavailable
  or the modal blocks the API, use Computer Use only to inspect/resolve that dialog,
  then return to MCP. Never steal an active user command or click an unknown prompt.
  For the locked-layer prompt, cancel the pending command and use MCP preflight to
  read the exact layer; unlock only when authorized for the task, preserving/restoring
  its prior state. Do not unlock every layer or choose an arbitrary replacement layer.
  After recovery recheck project/session, receipts and affected elements: unknown writes
  must be reconciled before a new preview, never blindly replayed. Ask the user only
  for an actual decision, missing UI access, or manual takeover/coordination.
- Tools that say "requires Tapir" need the free Tapir add-on loaded (see tapir_status).
- Wall and slab writes dry-run by default. Show the plan to the user before applying, then
  repeat the same inputs with dry_run=false, the explicit port and confirmation_token.
  Tokens expire after ten minutes, work only in this session and can be consumed once.
- "Generate the 3D scenes": read_scene_model, then shoot_3d_scenes (look at every image,
  move or drop the bad ones), then save_3d_scenes, following docs/3D_SCENES.md: mostly
  level one-point interiors, a few two-point, a general isometric and one cut 1.50 m
  above each story. These need the ArchicadMcpAberto add-on (addon/).
- To change an existing element: get_element_capabilities, inspect_element_parameters,
  then set_element_parameters (GDL/marker) or the modify_* tool it names. Use only the
  parameter names and options the inspection returns; never invent them.
- Receipts are local. No tool saves the Archicad project. After any unknown outcome,
  inspect the model before preparing a new plan; never blindly retry a write.
"""

READ_ONLY = {"readOnlyHint": True, "openWorldHint": False}
# Changes only what the user sees (selection, highlight), never the model.
VIEW = {
    "readOnlyHint": False,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}
# Reads the model and writes one new local file; never overwrites, never changes the model.
EXPORT = {
    "readOnlyHint": False,
    "destructiveHint": False,
    "idempotentHint": False,
    "openWorldHint": False,
}
WRITE = {
    "readOnlyHint": False,
    "destructiveHint": True,
    "idempotentHint": False,
    "openWorldHint": False,
}


def create_server(client_factory: Callable[[], ArchicadClient] | None = None) -> FastMCP:
    factory = client_factory or (lambda: ArchicadClient(ports=ports_from_env()))

    @asynccontextmanager
    async def lifespan(_: FastMCP) -> AsyncIterator[dict[str, Any]]:
        async with factory() as client:
            yield {"client": client}

    mcp = FastMCP("archicad-mcp-aberto", instructions=INSTRUCTIONS, lifespan=lifespan)

    @mcp.tool(annotations=WRITE)
    async def manage_surfaces(
        ctx: Context,
        operation: Literal["rename", "move"],
        requests: list[surface_management.SurfaceRequest],
        target_folder_guid: str | None = None,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Rename surfaces by GUID (requests [{guid,new_name}]) or move them
        (requests [{guid}]) to an existing Surface folder GUID using the official
        MoveAttributesAndFolders API. Preview/one-use token, verified automatic
        backup, per-item readback and same-PLN saving. Unknown outcomes require
        receipt inspection. Requires native RenameAttributes for renaming.
        """
        return await surface_management.manage_surfaces(
            client_of(ctx),
            operation,
            [request.model_dump(exclude_none=True) for request in requests],
            target_folder_guid,
            port,
            dry_run,
            confirmation_token,
        )

    @mcp.tool(annotations=READ_ONLY)
    async def audit_surface_usage(ctx: Context, port: int | None = None) -> dict:
        """Audit exposed surface references and report incomplete coverage.
        No-use-found does not prove non-use. No surface deletion is authorized by
        this audit until the SDK adapter can certify exhaustive reference coverage.
        """
        return await surface_management.audit_surface_usage(client_of(ctx), port)

    @mcp.tool(annotations=READ_ONLY)
    async def delete_unused_surfaces(
        ctx: Context,
        surface_guids: list[str],
        port: int | None = None,
    ) -> dict:
        """Report requested deletion candidates and the missing non-use proof.
        Currently read-only and always returns deleted=0 with explicit limitations.
        """
        return await surface_management.delete_unused_surfaces(client_of(ctx), surface_guids, port)

    def client_of(ctx: Context) -> ArchicadClient:
        return ctx.request_context.lifespan_context["client"]

    @mcp.tool(annotations=READ_ONLY)
    async def discover_archicad(ctx: Context) -> dict:
        """List open Archicad instances: port, version, Tapir state, project name,
        element count and selection count. Changes nothing."""
        return await read.discover_archicad(client_of(ctx))

    @mcp.tool(annotations=READ_ONLY)
    async def list_elements(
        ctx: Context,
        port: int | None = None,
        element_type: str | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> dict:
        """List element GUIDs, optionally of one official type (Wall, Slab, Object, ...).
        Pages of up to 500."""
        return await read.list_elements(client_of(ctx), port, element_type, offset, limit)

    @mcp.tool(annotations=READ_ONLY)
    async def get_selection(ctx: Context, port: int | None = None) -> dict:
        """Read the current selection without changing it."""
        return await read.get_selection(client_of(ctx), port)

    @mcp.tool(annotations=READ_ONLY)
    async def list_properties(
        ctx: Context, port: int | None = None, offset: int = 0, limit: int = 100
    ) -> dict:
        """List property definitions and their GUIDs. Pages of up to 200."""
        return await read.list_properties(client_of(ctx), port, offset, limit)

    @mcp.tool(annotations=READ_ONLY)
    async def get_properties(
        ctx: Context,
        element_guids: list[str],
        property_guids: list[str],
        port: int | None = None,
    ) -> dict:
        """Read property values: up to 100 elements and 30 properties per call.
        Errors are reported per item. Save the project first on Archicad 29: some
        builds have crashed on large property reads."""
        return await read.get_properties(client_of(ctx), element_guids, property_guids, port)

    @mcp.tool(annotations=READ_ONLY)
    async def audit_lighting_commands(
        records: list[lighting_command_audit.CommandRecord],
        group_order: list[str] | None = None,
        complete_scope: bool = False,
    ) -> dict:
        """Audit supplied fixture/key/panel-slot command AND drawn-text evidence.

        Only A...Z, AA...AZ, BA... are allowed, without circuit/zone/room prefixes.
        Each record has element_guid, group_id, role, command, optional key_id,
        drawn_text, circuit and product_id. Read actual data and inspect MCP images
        before supplying drawn_text; this tool does not read Archicad or perform OCR.
        Optional group_order lists actual groups in their agreed continuous order.
        Missing rendering/order/scope evidence remains needs_review. No model edits
        or certification of the actual project/rendered plan are performed.
        """
        return lighting_command_audit.audit_lighting_commands(records, group_order, complete_scope)

    @mcp.tool(annotations=READ_ONLY)
    async def get_favorite_metadata(
        ctx: Context,
        name: str,
        element_type: Literal["Wall", "Slab"] = "Wall",
        port: int | None = None,
    ) -> dict:
        """Read one existing Wall or Slab favorite's layer, classifications and structural role."""
        return await favorite_metadata.get_favorite_metadata(
            client_of(ctx), name, element_type, port
        )

    @mcp.tool(annotations=WRITE)
    async def edit_favorite_metadata(
        ctx: Context,
        request: favorite_metadata.FavoritePatch,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Patch layer, classification or structural function of an existing Wall or Slab favorite.

        Native masked change; preview/token, verified PLN backup and independent read-back.
        No temporary element or cached profile source. Requires matching companion candidate.
        """
        return await favorite_metadata.edit_favorite_metadata(
            client_of(ctx), request, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_suspend_groups(ctx: Context, port: int | None = None) -> dict:
        """Read native Suspend Groups mode. Requires matching companion; no UI/selection changes."""
        return await groups.get_suspend_groups(client_of(ctx), port)

    @mcp.tool(annotations=WRITE)
    async def set_suspend_groups(
        ctx: Context,
        suspended: bool,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Set native Suspend Groups with preview/token and read-back; preserves memberships.

        Suspend BEFORE previewing edits to grouped lamps. Afterwards restore restore_suspended
        from the receipt with a NEW preview/token, including after failed edits. Mode is local
        to the selected instance; never ungroup, select, save or edit additional members.
        Requires updated companion. Do not retry unknown outcomes; query state first.
        """
        return await groups.set_suspend_groups(
            client_of(ctx), suspended, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_floor_surface_backgrounds(
        ctx: Context,
        guids: list[str],
        port: int | None = None,
    ) -> dict:
        """Audit effective top-surface RGB, cover fill, full pagination transform and geometry."""
        return await floor_backgrounds.get_floor_surface_backgrounds(client_of(ctx), guids, port)

    @mcp.tool(annotations=WRITE)
    async def set_floor_surface_backgrounds(
        ctx: Context,
        guids: list[str],
        scope_id: str,
        port: int | None = None,
        view_guid: str | None = None,
        task_token: str | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Candidate: RGB floor backgrounds from top surfaces, preserving hatch and pagination.

        Pass a fresh scope UUID and explicit Slab GUIDs. Requires AC30 companion and a
        verified begin_model_task checkpoint for a saved project. Preview/token required.
        Creates scoped properties and RGB-only native override rules; never changes pens,
        hatch, foreground, origin, matrix, geometry or existing rules. Optional view_guid
        stores only its override-combination field and verifies every other readable setting.
        RGB is a snapshot: explicitly resync after changing surface color/assignment.
        Undo, visual output and persistence require disposable-project acceptance first.
        """
        return await floor_backgrounds.set_floor_surface_backgrounds(
            client_of(ctx),
            guids,
            scope_id,
            port,
            view_guid,
            task_token,
            dry_run,
            confirmation_token,
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_ventilation_creation_state(ctx: Context, port: int | None = None) -> dict:
        """Read installed native MEP creation capabilities and ventilation tool defaults."""
        return await mep_creation.get_ventilation_creation_state(client_of(ctx), port)

    @mcp.tool(annotations=WRITE)
    async def create_ventilation_equipment(
        ctx: Context,
        equipment: list[mep_creation.VentilationEquipment],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
        task_token: str | None = None,
    ) -> dict:
        """EXPERIMENTAL: native ventilation components. Disposable acceptance pending.

        Explicit library/system GUIDs, XYZ metres and orthonormal orientation. Preview/token,
        receipts and verified backup token in saved projects. No object fallback or save.
        """
        return await mep_creation.create_ventilation_equipment(
            client_of(ctx), equipment, port, dry_run, confirmation_token, task_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_ventilation_routes(
        ctx: Context,
        routes: list[mep_creation.VentilationRoute],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
        task_token: str | None = None,
    ) -> dict:
        """EXPERIMENTAL: native rectangular ventilation routes from explicit XYZ nodes.

        Disposable acceptance pending; no fictitious objects. Preview/token and receipts.
        """
        return await mep_creation.create_ventilation_routes(
            client_of(ctx), routes, port, dry_run, confirmation_token, task_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_radial_dimensions(
        ctx: Context, port: int | None = None, guids: list[str] | None = None
    ) -> dict:
        """Read native RadialDimensions: radius in metres, edge references and favorite style."""
        return await radial_dimensions.get_radial_dimensions(client_of(ctx), port, guids)

    @mcp.tool(annotations=WRITE)
    async def create_radial_dimensions(
        ctx: Context,
        dimensions: list[radial_dimensions.RadialDimensionCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Candidate: native associative radial dimensions from actual slab polygon arcs.

        Exact RadialDimension favorite, floor_index, slab_guid, arc_begin_index and end_point
        in metres. No static fallback. Strict preview/token, one Undo, native/read-back guards.
        Requires updated companion and disposable-project acceptance before real application.
        """
        return await radial_dimensions.create_radial_dimensions(
            client_of(ctx), dimensions, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_angle_dimensions(
        ctx: Context, port: int | None = None, guids: list[str] | None = None
    ) -> dict:
        """Read native angular dimensions, four references, favorite style and angle in radians."""
        return await angle_dimensions.get_angle_dimensions(client_of(ctx), port, guids)

    @mcp.tool(annotations=WRITE)
    async def create_angle_dimensions(
        ctx: Context,
        dimensions: list[angle_dimensions.AngleDimensionCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/apply 1..20 native associative AngleDimensions with exact favorites.

        Four references (two per direction) use element_guid/in_index/neig_id from native
        hotspots. Positions in metres; returned angles in radians. No static point fallback.
        Requires updated companion, visible favorite layer and floor-plan window.
        One Undo, duplicate checks, strict token and read-back. Never saves.
        """
        return await angle_dimensions.create_angle_dimensions(
            client_of(ctx), dimensions, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_level_dimensions(
        ctx: Context,
        port: int | None = None,
        floor_index: int | None = None,
        guids: list[str] | None = None,
        include_drawing: bool = False,
    ) -> dict:
        """Read native LevelDimension style/association/value and optional drawn texts.
        Filter by story or 1..100 GUIDs; bounded to 5000 dimensions. Use to avoid duplicates.
        Requires updated companion; changes no model/selection.
        """
        return await level_dimensions.get_level_dimensions(
            client_of(ctx), port, floor_index, guids, include_drawing
        )

    @mcp.tool(annotations=WRITE)
    async def create_level_dimensions(
        ctx: Context,
        dimensions: list[level_dimensions.LevelDimensionCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Create 1..20 native associative LevelDimensions from exact favorites; XY in metres.
        Pass point, floor_index, slab_guid and favorite (e.g. COTA DE NÍVEL - PISO).
        reference/datum default to favorite; top/bottom selects a live autotext, project_zero
        overrides datum. Top=story+slab.level+offsetFromTop; bottom subtracts thickness.
        Preserve favorite content/style and project precision. Never plain text/GDL.
        Preview/token, one Undo, read-back. Refuse curved outlines, wrong story and points
        outside slab/inside holes. Existing dimensions within 2 cm of same slab point are
        checked, not duplicated. Never saves. Updated companion/live acceptance required.
        """
        return await level_dimensions.create_level_dimensions(
            client_of(ctx), dimensions, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def tapir_status(ctx: Context) -> dict:
        """Check in each instance whether the Tapir add-on is loaded, and its version."""
        return await read.tapir_status(client_of(ctx))

    @mcp.tool(annotations=READ_ONLY)
    async def get_project_info(ctx: Context, port: int | None = None) -> dict:
        """Project name, path and Teamwork state. Requires Tapir."""
        return await read.get_project_info(client_of(ctx), port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_stories(ctx: Context, port: int | None = None) -> dict:
        """Stories and their levels. Requires Tapir."""
        return await read.get_stories(client_of(ctx), port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_element_details(
        ctx: Context,
        element_guids: list[str],
        port: int | None = None,
        fields: list[str] | None = None,
    ) -> dict:
        """BIM details of up to 100 elements. Requires Tapir. Fields: type, id, floorIndex,
        layerIndex, drawIndex, details, hotlinkId, floorPlanPolygons. floorPlanPolygons is
        slow and only returned when asked for."""
        return await read.get_element_details(client_of(ctx), element_guids, port, fields)

    @mcp.tool(annotations=READ_ONLY)
    async def get_bounding_boxes(
        ctx: Context,
        element_ids: list[str],
        port: int | None = None,
        mode: Literal["2d", "3d"] = "2d",
    ) -> dict:
        """Read 2D/3D boxes in metres for 1 to 500 GUIDs; errors per element.
        Official JSON API, no Tapir required. Changes nothing."""
        return await read.get_bounding_boxes(client_of(ctx), element_ids, port, mode)

    @mcp.tool(annotations=WRITE)
    async def create_walls(
        ctx: Context,
        walls: list[write.WallCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview straight walls (up to 20). All lengths are metres.
        Requires Tapir. Review the preview with the user, then repeat identical inputs
        with dry_run=false, explicit port and confirmation_token. Height is always needed,
        thickness too unless `composite` (a wall Composite's name) is given; the wall then
        takes the composite and its total thickness. New walls inherit the default layer
        and building material, or those of `favorite` (a Wall favorite's name). Tapir 1.7.0
        does not keep a favorite's structure, height or linked top: pass the favorite's
        composite to keep it. Returns per-wall results and local receipts; verifies
        geometry after writing. Never saves the project."""
        return await write.create_walls(client_of(ctx), walls, port, dry_run, confirmation_token)

    @mcp.tool(annotations=READ_ONLY)
    async def list_building_materials(
        ctx: Context, port: int | None = None, attribute_guids: list[str] | None = None
    ) -> dict:
        """List material GUID/index/name and cut-fill index/foreground/background pens.
        Requires Tapir 1.7.0. Optional GUID filter; changes nothing."""
        return await attributes.list_building_materials(client_of(ctx), port, attribute_guids)

    @mcp.tool(annotations=WRITE)
    async def create_slabs(
        ctx: Context,
        slabs: list[write.SlabCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 20 simple polygon slabs. Metres; level is absolute project Z.
        Requires Tapir. Straight edges, no holes, top reference plane; layer/material
        inherit defaults, or come from `favorite` (a Slab favorite; thickness may then be
        left out). Review before applying identical inputs with dry_run=false, explicit
        port and single-use confirmation_token. Verifies each slab and returns local
        receipts. Never saves the project."""
        return await write.create_slabs(client_of(ctx), slabs, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def create_columns(
        ctx: Context,
        columns: list[write.ColumnCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 20 straight rectangular/circular columns, in metres.
        base_level is absolute project Z. With `favorite` (a Column favorite), height and
        section may be left out. Requires Tapir; review then apply identical inputs with
        explicit port and single-use token. Verifies each column; never saves."""
        return await write.create_columns(
            client_of(ctx), columns, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_objects(
        ctx: Context,
        objects: list[write.ObjectCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 20 library part objects by exact name, in metres and radians.
        base_level is absolute project Z; size stays the part's default. Requires Tapir;
        review then apply identical inputs with explicit port and single-use token.
        An unknown name fails only that object. `favorite` takes an Object favorite's
        pens, layer and parameters; pass that favorite's own library part. Verifies each
        object; never saves."""
        return await write.create_objects(
            client_of(ctx), objects, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_lamps(
        ctx: Context,
        lamps: list[write.ObjectCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 20 lamps (Lamp library parts) by exact name, in metres and
        radians, like create_objects. base_level is absolute project Z. Optional Lamp
        `favorite` (pass its own library part). Requires Tapir; apply with explicit port
        and single-use token. Verifies each lamp; never saves."""
        return await write.create_lamps(client_of(ctx), lamps, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def move_elements(
        ctx: Context,
        moves: list[write.ElementMove],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview moving up to 50 elements, each by its own vector {x, y, z} in metres.
        Never copies. Refuses hotlinked or unknown elements. Review, then apply identical
        inputs with explicit port and single-use token; checks each box moved; never saves."""
        return await write.move_elements(client_of(ctx), moves, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def set_property_values(
        ctx: Context,
        changes: list[write.PropertyChange],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview setting up to 100 property values: element_guid, property_guid, value.
        Scalars or editable single-enum properties. For enums pass an exact nonlocalized
        value (for example New) or GUID listed by the property definition; display names
        and arbitrary enum IDs are refused. Preview shows current and new values; apply with
        port and single-use token; every value is read back. Never saves."""
        return await write.set_property_values(
            client_of(ctx), changes, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_classifications(
        ctx: Context,
        system: str | None = None,
        port: int | None = None,
        query: str | None = None,
        offset: int = 0,
        limit: int = 200,
    ) -> dict:
        """Without system: the project's classification systems. With system (GUID or
        name): its items as a flat tree (guid, id code, name, parent_guid, depth); query
        filters id or name. Pages up to 500."""
        return await classifications.list_classifications(
            client_of(ctx), system, port, query, offset, limit
        )

    @mcp.tool(annotations=WRITE)
    async def set_classifications(
        ctx: Context,
        changes: list[classifications.ClassificationChange],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview classifying up to 100 elements: element_guid, system (GUID or name) and
        item (GUID, id code or name; null removes the classification in that system).
        Ambiguous names are refused. Preview shows current and new items; apply identical
        inputs with explicit port and single-use token; each is read back. Never saves."""
        return await classifications.set_classifications(
            client_of(ctx), changes, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_layers(ctx: Context, port: int | None = None) -> dict:
        """List the project's layers: guid, index, name, hidden, locked, wireframe and
        intersection group. Requires Tapir."""
        return await layers_tool.list_layers(client_of(ctx), port)

    @mcp.tool(annotations=WRITE)
    async def create_layers(
        ctx: Context,
        layers: list[layers_tool.LayerCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 50 layers: name, optional hidden, locked, wireframe and
        intersection_group. A name the project already has is refused, never overwritten.
        Apply identical inputs with explicit port and single-use token; each layer is read
        back. Requires Tapir. Never saves."""
        return await layers_tool.create_layers(
            client_of(ctx), layers, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_zone_categories(
        ctx: Context,
        categories: list[zone_categories_tool.ZoneCategoryCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 50 zone categories: name, optional code and colour (red,
        green, blue from 0 to 1). An existing name is refused, never overwritten; the stamp
        comes from the first zone category. Apply with explicit port and single-use token;
        each is read back. Requires Tapir. Never saves."""
        return await zone_categories_tool.create_zone_categories(
            client_of(ctx), categories, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def set_element_layers(
        ctx: Context,
        changes: list[layers_tool.LayerMove],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview moving up to 100 editable elements to existing layers: element_guid and
        layer (name). Unknown or ambiguous names are refused. Preview shows current and new
        layer; apply identical inputs with explicit port and single-use token; each element
        is read back. Requires Tapir. Never saves."""
        return await layers_tool.set_element_layers(
            client_of(ctx), changes, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=VIEW)
    async def select_elements(
        ctx: Context,
        element_guids: list[str],
        port: int | None = None,
        mode: Literal["replace", "add", "remove"] = "replace",
    ) -> dict:
        """Change the selection in Archicad: replace (an empty list clears it), add or
        remove up to 100 elements. Does not change the model; reports what ended selected.
        Requires Tapir."""
        return await selection_tool.select_elements(client_of(ctx), element_guids, port, mode)

    @mcp.tool(annotations=VIEW)
    async def highlight_elements(
        ctx: Context,
        element_guids: list[str],
        port: int | None = None,
        color: list[int] | None = None,
        wireframe_3d: bool | None = None,
    ) -> dict:
        """Highlight up to 100 elements in one color [r, g, b] or [r, g, b, a] (0-255,
        default red); an empty list clears the highlight. wireframe_3d shows the rest as
        wireframe in 3D. Does not change the model. Requires Tapir."""
        return await selection_tool.highlight_elements(
            client_of(ctx), element_guids, port, color, wireframe_3d
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_element_groups(
        ctx: Context, element_guids: list[str], port: int | None = None
    ) -> dict:
        """For up to 100 elements: the group that directly holds each one (null when
        ungrouped) and the members of those groups. Requires Tapir."""
        return await selection_tool.get_element_groups(client_of(ctx), element_guids, port)

    @mcp.tool(annotations=WRITE)
    async def create_groups(
        ctx: Context,
        groups: list[selection_tool.GroupCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview grouping elements: up to 20 groups, each with 2 or more element_guids
        (100 in all). Elements already in a group, locked or missing are refused. Apply
        identical inputs with explicit port and single-use token; each group's members
        are read back. Requires Tapir. Never saves."""
        return await selection_tool.create_groups(
            client_of(ctx), groups, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_project_info_fields(ctx: Context, port: int | None = None) -> dict:
        """Project Info fields (File > Info > Project Info) that title blocks show:
        id, visible name and value. Requires Tapir."""
        return await project_info.get_project_info_fields(client_of(ctx), port)

    @mcp.tool(annotations=WRITE)
    async def set_project_info_fields(
        ctx: Context,
        changes: list[project_info.ProjectInfoChange],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview setting up to 30 Project Info values: field (id, or visible name) and
        value (an empty value clears the field). Preview shows current and new values;
        apply identical inputs with explicit port and single-use token; every field is
        read back. Requires Tapir. Never saves."""
        return await project_info.set_project_info_fields(
            client_of(ctx), changes, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_favorites(ctx: Context, element_type: str, port: int | None = None) -> dict:
        """Favorite names for one element type as Tapir names it (Wall, Slab, Column,
        Beam, Window, Door, Object, Zone, Roof and so on). Requires Tapir."""
        return await favorites.list_favorites(client_of(ctx), element_type, port)

    @mcp.tool(annotations=WRITE)
    async def apply_favorites(
        ctx: Context,
        changes: list[favorites.FavoriteApply],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview applying favorites to up to 50 editable elements: element_guid and
        favorite (a name of that element's type). Applies settings, classifications,
        categories and properties, never geometry. Apply identical inputs with explicit
        port and single-use token. Results stay unverified: check them in Archicad.
        Requires Tapir. Never saves."""
        return await favorites.apply_favorites(
            client_of(ctx), changes, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def lock_elements(
        ctx: Context,
        element_guids: list[str],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview locking up to 100 elements (Edit > Locking; manual lock, not Teamwork).
        Missing, hotlinked or already locked elements are refused. Apply identical inputs
        with explicit port and single-use token; editability is read back. Requires Tapir.
        Never saves."""
        return await locks.lock_elements(
            client_of(ctx), element_guids, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def unlock_elements(
        ctx: Context,
        element_guids: list[str],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview unlocking up to 100 locked elements (manual lock, not Teamwork).
        Elements that are already editable or sit on a locked layer are refused. Apply
        identical inputs with explicit port and single-use token; editability is read
        back. Requires Tapir. Never saves."""
        return await locks.unlock_elements(
            client_of(ctx), element_guids, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def update_zones(
        ctx: Context,
        port: int | None = None,
        keep_stamp_position: bool = True,
        undo_top_trim: bool = False,
        undo_bottom_trim: bool = False,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview Update Zones: recalculates every zone of the project (geometry, stamps,
        connected elements); there is no per-zone choice. Apply identical inputs with
        explicit port and single-use token. Zones are counted before and after; check
        areas in Archicad. Requires Tapir. Never saves."""
        return await zones_tool.update_zones(
            client_of(ctx),
            port,
            keep_stamp_position,
            undo_top_trim,
            undo_bottom_trim,
            dry_run,
            confirmation_token,
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_property_groups(ctx: Context, port: int | None = None) -> dict:
        """Property groups (Options > Property Manager): GUID, name, description, whether
        it is custom and how many properties it holds. Requires Tapir."""
        return await property_definitions.list_property_groups(client_of(ctx), port)

    @mcp.tool(annotations=WRITE)
    async def create_property_groups(
        ctx: Context,
        groups: list[property_definitions.PropertyGroupCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 20 empty custom property groups (name, description). An
        existing group name is refused. Apply identical inputs with explicit port and
        single-use token; each group is read back. Requires Tapir. Never saves."""
        return await property_definitions.create_property_groups(
            client_of(ctx), groups, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_properties(
        ctx: Context,
        properties: list[property_definitions.PropertyCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 50 custom properties to existing custom groups: name,
        group (name or GUID), type (number, integer, string, boolean, length, area,
        volume, angle, their List forms, singleEnum, multiEnum), optional description,
        editable, default (meters, radians; enum defaults are option names),
        enum_values for enums, and available_for (classification items by GUID, id or name) or
        available_for_system (every item of one system). Names already in the group are
        refused. Apply identical inputs with explicit port and single-use token; each
        property is read back. Requires Tapir. Never saves."""
        return await property_definitions.create_properties(
            client_of(ctx), properties, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_worksheets(
        ctx: Context,
        worksheets: list[documents.ViewpointCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 20 empty independent worksheets to the Project Map:
        name and reference_id. One with the same name and ID is refused. Apply identical
        inputs with explicit port and single-use token; each is found back in the
        Navigator. Requires Tapir. Never saves."""
        return await documents.create_worksheets(
            client_of(ctx), worksheets, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_details(
        ctx: Context,
        details: list[documents.ViewpointCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 20 empty independent details to the Project Map: name
        and reference_id. One with the same name and ID is refused. Apply identical
        inputs with explicit port and single-use token; each is found back in the
        Navigator. Requires Tapir. Never saves."""
        return await documents.create_details(
            client_of(ctx), details, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_layouts(
        ctx: Context,
        layouts: list[documents.LayoutCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 20 layouts to the Layout Book: name, master (an
        existing master layout's name; a missing master is refused, never created) and
        optional subset (an existing subset by name or GUID; default the top of the
        book). Size and margins come from the master. A layout name already in the book is
        refused. Apply identical inputs with explicit port and single-use token; each
        is found back in the Navigator. Requires Tapir. Never saves."""
        return await documents.create_layouts(
            client_of(ctx), layouts, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def rename_items(
        ctx: Context,
        kind: renames_tool.Kind,
        renames: list[renames_tool.Rename] | None = None,
        find: str | None = None,
        replace: str | None = None,
        scope: str | None = None,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview renaming template items of one kind: view_map, project_map or
        layout_book items, favorites, classification_systems, classification_items (id
        and name), custom property_groups and properties, building_materials,
        layers (surfaces are refused: Tapir changed their texture), layer_combinations
        (layer states are kept and read back) or
        attribute_folders (scope = attribute type, e.g. Layer). Either find + replace on
        every name (replace "" removes the text) or renames, a list of exact {old, new}
        names. scope narrows classification_items to a system, properties to a group,
        favorites to an element type. Items keep their
        GUID; names that would clash are refused; up to 500 per call. Apply identical
        inputs with explicit port and single-use token; every name is read back.
        Requires Tapir. Never saves."""
        return await renames_tool.rename_items(
            client_of(ctx),
            kind,
            [r.model_dump() for r in renames] if renames is not None else None,
            find,
            replace,
            scope,
            port,
            dry_run,
            confirmation_token,
        )

    @mcp.tool(annotations=READ_ONLY)
    async def find_elements(
        ctx: Context,
        port: int | None = None,
        element_type: str | None = None,
        floor_index: int | None = None,
        layer_index: int | None = None,
        property_guid: str | None = None,
        operator: Literal["equal", "contains", "greater", "less"] = "equal",
        value: str | int | float | bool | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> dict:
        """Filter type/story/layer and scalar properties; pages up to 500, batches of 100."""
        return await read.find_elements(
            client_of(ctx),
            port,
            element_type,
            floor_index,
            layer_index,
            property_guid,
            operator,
            value,
            offset,
            limit,
        )

    @mcp.tool(annotations=WRITE)
    async def delete_elements(
        ctx: Context,
        element_guids: list[str],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
        task_token: str | None = None,
    ) -> dict:
        """Delete up to 50 editable elements. Requires Tapir. In a saved project pass
        task_token from begin_model_task (one verified backup kept in 00 - Anteriores),
        then finish_model_task saves. Preview then apply with explicit port and single-use
        token. Never unlocks or shows hidden layers.
        """
        return await write.delete_elements(
            client_of(ctx), element_guids, port, dry_run, confirmation_token, task_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_beams(
        ctx: Context,
        beams: list[write.BeamCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview straight rectangular beams, up to 20. Metres; level is absolute Z.
        With `favorite` (a Beam favorite), width and height may be left out. Requires
        Tapir, explicit port and single-use token to apply; never saves.
        """
        return await write.create_beams(client_of(ctx), beams, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def create_zones(
        ctx: Context,
        zones: list[write.ZoneCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 20 manual zones with simple polygons in metres, name/number/story.
        Requires Tapir and explicit port/single-use token to apply. Never saves.
        """
        return await write.create_zones(client_of(ctx), zones, port, dry_run, confirmation_token)

    @mcp.tool(annotations=READ_ONLY)
    async def list_library_parts(
        ctx: Context,
        port: int | None = None,
        name_contains: str | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> dict:
        """List available library part names/GUIDs/types. Requires Tapir; no model changes.
        Pages up to 500; optional name substring and partial-inventory diagnostics.
        """
        return await read.list_library_parts(client_of(ctx), port, name_contains, offset, limit)

    @mcp.tool(annotations=WRITE)
    async def rotate_elements(
        ctx: Context,
        rotations: list[edit.ElementRotation],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Rotate up to 50 elements without copies. XY centres in metres; angles in radians.
        Requires Tapir. Preview/token/explicit port/receipts; no saving or unlocking.
        """
        return await edit.rotate_elements(
            client_of(ctx), rotations, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_gdl_parameters(
        ctx: Context, element_guids: list[str], port: int | None = None
    ) -> dict:
        """Read GDL parameters of up to 100 objects, lamps, doors, windows, skylights,
        zones, symbol labels, drawing titles and curtain wall parts. Requires Tapir.
        For descriptions, units, options, limits and edit state use inspect_element_parameters.
        """
        return await read.get_gdl_parameters(client_of(ctx), element_guids, port)

    @mcp.tool(annotations=WRITE)
    async def set_gdl_parameters(
        ctx: Context,
        changes: list[edit.GDLChange],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/change existing scalar GDL parameters of any GDL element; explicit port/token.
        Refuses fixed/hidden/locked parameters. A change may set allow_script_hidden=true
        for an author-verified custom UI field; this only permits HiddenFromScript.
        Verifies value, identity and dependent changes. Never saves. Prefer
        set_element_parameters (arrays, markers, dependencies and identity checks).
        """
        return await edit.set_gdl_parameters(
            client_of(ctx), changes, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_element_capabilities(
        ctx: Context,
        element_guids: list[str] | None = None,
        element_types: list[str] | None = None,
        port: int | None = None,
    ) -> dict:
        """Which settings of each element (or element type) can be read or changed, and
        by which mechanism: GDL parameters, door/window marker, native fields (with the
        modify_* tool and the Tapir-only fields not exposed yet), layer, classification,
        properties. States hotlink/lock blocks and the API limitations by type.
        """
        return await parameters_tool.get_element_capabilities(
            client_of(ctx), element_guids, element_types, port
        )

    @mcp.tool(annotations=READ_ONLY)
    async def inspect_element_parameters(
        ctx: Context,
        element_guids: list[str],
        port: int | None = None,
        name_contains: str | None = None,
        include_native: bool = True,
        include_marker: bool = True,
    ) -> dict:
        """Inspect up to 20 existing elements: GDL and marker parameters (internal name,
        description, type, unit, value, options, limits, arrays, group, edit state) and
        native fields with the tool that edits each. name_contains filters parameters by
        name/description (e.g. a door's handle or leaf). Never guess parameter names.
        """
        return await parameters_tool.inspect_element_parameters(
            client_of(ctx), element_guids, port, name_contains, include_native, include_marker
        )

    @mcp.tool(annotations=WRITE)
    async def set_element_parameters(
        ctx: Context,
        changes: list[parameters_tool.ParameterChange],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
        run_parameter_script: bool = False,
    ) -> dict:
        """Change GDL (target "gdl") or door/window marker (target "marker") parameters of
        existing elements without recreating them. Dry run shows only the differences;
        apply with explicit port and token. Reads back after the parameter script, lists
        dependent changes and checks GUID/host/placement/layer/classification. An unknown
        outcome is never retried: inspect first. Never saves (use begin/finish_model_task).
        """
        return await parameters_tool.set_element_parameters(
            client_of(ctx), changes, port, dry_run, confirmation_token, run_parameter_script
        )

    @mcp.tool(annotations=WRITE)
    async def modify_walls(
        ctx: Context,
        walls: list[edit.WallModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 50 straight walls: height/thickness/base/endpoints in metres.
        Refuses locked/hotlinked/curved/trapezoidal walls; verifies fields and never saves.
        """
        return await edit.modify_walls(client_of(ctx), walls, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def modify_slabs(
        ctx: Context,
        slabs: list[modify.SlabModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 50 slabs: thickness (Basic only) and level, metres from the
        slab's story. Refuses a level that would move it to another story, locked and
        hotlinked slabs; verifies fields and never saves.
        """
        return await modify.modify_slabs(client_of(ctx), slabs, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def modify_columns(
        ctx: Context,
        columns: list[modify.ColumnModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 50 columns: origin, bottomOffset, height, width, depth in
        metres. Height unlinks the top story; round/linked sections take one size.
        Refuses locked/hotlinked columns; verifies fields and never saves.
        """
        return await modify.modify_columns(
            client_of(ctx), columns, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def modify_beams(
        ctx: Context,
        beams: list[modify.BeamModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 50 straight beams: begCoordinate, endCoordinate, level (from
        its story), width, height in metres. Refuses curved, zero-length, locked and
        hotlinked beams; verifies fields and never saves.
        """
        return await modify.modify_beams(client_of(ctx), beams, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def modify_windows(
        ctx: Context,
        windows: list[modify.OpeningModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 50 windows in walls: width, height, sillHeight, centerOffset
        (along the wall from its start), metres. Refuses offsets past the wall end,
        locked/hotlinked windows; verifies fields and never saves.
        """
        return await modify.modify_windows(
            client_of(ctx), windows, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def modify_doors(
        ctx: Context,
        doors: list[modify.OpeningModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 50 doors in walls: width, height, sillHeight, centerOffset
        (along the wall from its start), metres. Refuses offsets past the wall end,
        locked/hotlinked doors; verifies fields and never saves.
        """
        return await modify.modify_doors(client_of(ctx), doors, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def modify_objects(
        ctx: Context,
        objects: list[modify.ObjectModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 50 objects: origin {x, y}, level from its story and
        dimensions {x, y, z} in metres. Refuses a level that changes story, locked and
        hotlinked objects; verifies fields and never saves.
        """
        return await modify.modify_objects(
            client_of(ctx), objects, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_roofs(
        ctx: Context,
        roofs: list[roofs_tool.RoofCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 20 roofs from simple polygons; metres, radians, absolute level.
        pivot_line + angle makes one plane rising on the line's left; without them a
        multi-plane roof on the polygon (optional levels, eaves_overhang). Requires Tapir;
        apply identical inputs with explicit port and single-use token. Never saves."""
        return await roofs_tool.create_roofs(
            client_of(ctx), roofs, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_texts(
        ctx: Context,
        texts: list[texts_tool.TextCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 20 plain texts: position in metres on a story, angle in radians,
        optional height_mm (paper millimetres) and justification; style from the Text
        tool default. Requires Tapir; apply with explicit port and token. Never saves."""
        return await texts_tool.create_texts(
            client_of(ctx), texts, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_lines(
        ctx: Context,
        lines: list[drafting.LineCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 50 straight 2D lines: start and end {x, y} in metres, floor_index,
        optional layer (name) and pen (index). Requires Tapir; apply identical inputs with
        explicit port and single-use token; each is read back. Never saves."""
        return await drafting.create_lines(client_of(ctx), lines, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def create_polylines(
        ctx: Context,
        polylines: list[drafting.PolylineCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 50 straight-segment polylines: points (2 to 500, metres; repeat the
        first point to close), floor_index, optional layer (name) and pen. Requires Tapir;
        apply with explicit port and token; the plan box is checked. Never saves."""
        return await drafting.create_polylines(
            client_of(ctx), polylines, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_splines(
        ctx: Context,
        splines: list[drafting.SplineCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 50 auto-smoothed splines: points (3 to 500, metres; never repeat the
        first), closed (default false), floor_index, optional layer (name) and pen. Requires
        Tapir; apply with explicit port and token; points are read back. Never saves."""
        return await drafting.create_splines(
            client_of(ctx), splines, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_hotspots(
        ctx: Context,
        hotspots: list[drafting.HotspotCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 50 2D hotspots: position {x, y} in metres, optional height (the
        hotspot's z on its story, metres), floor_index, optional layer (name) and pen.
        Requires Tapir; apply with explicit port and token; each is read back. Never saves."""
        return await drafting.create_hotspots(
            client_of(ctx), hotspots, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_arcs(
        ctx: Context,
        arcs: list[drafting.ArcCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 50 circular arcs: center, radius (metres), start_angle and end_angle
        (radians, counter-clockwise), floor_index, optional layer and pen. Requires Tapir;
        apply with explicit port and token; each is read back. Never saves."""
        return await drafting.create_arcs(client_of(ctx), arcs, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def create_circles(
        ctx: Context,
        circles: list[drafting.CircleCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 50 full circles: center and radius in metres, floor_index, optional
        layer and pen. Requires Tapir; apply with explicit port and token. Never saves."""
        return await drafting.create_circles(
            client_of(ctx), circles, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_fills(
        ctx: Context,
        fills: list[drafting.FillCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 50 fills (hatches) on simple polygons: outline (metres), floor_index,
        optional layer, fill (name, e.g. a hatch pattern), pen (fill) and contour_pen.
        Requires Tapir; apply with explicit port and token; the plan box is checked."""
        return await drafting.create_fills(client_of(ctx), fills, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def create_labels(
        ctx: Context,
        labels: list[labels_tool.LabelCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 20 text labels. element_guid attaches the label to that element
        (on its story); a free label needs position (metres) and floor_index. Optional
        height_mm (paper millimetres); style from the Label tool default. Requires Tapir;
        apply with explicit port and token. Never saves."""
        return await labels_tool.create_labels(
            client_of(ctx), labels, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def modify_morphs(
        ctx: Context,
        morphs: list[modify.MorphModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview edits of up to 50 morphs: size {x, y, z} in metres (box morphs from
        create_morphs only; the corner stays), buildingMaterial and surface by name,
        castShadow, receiveShadow. Move or rotate with move_elements/rotate_elements.
        Requires Tapir; apply with explicit port and token; read back. Never saves."""
        return await modify.modify_morphs(client_of(ctx), morphs, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def create_keynote_labels(
        ctx: Context,
        labels: list[labels_tool.KeynoteLabelCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 20 keynote labels: keynote_item_guid from list_keynotes and a
        position in metres; content_fields picks Key/Title/Description/Reference (all by
        default). Archicad 28+; the label goes on the story Archicad shows, attached to
        nothing. Requires Tapir; apply with explicit port and token. Never saves."""
        return await labels_tool.create_keynote_labels(
            client_of(ctx), labels, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def modify_roofs(
        ctx: Context,
        roofs: list[modify.RoofModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 50 multi-plane roofs: thickness (Basic), level from its
        story, eavesOverhang, levels {height, angle}; metres, radians. Refuses
        single-plane, locked and hotlinked roofs; verifies fields and never saves.
        """
        return await modify.modify_roofs(client_of(ctx), roofs, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def modify_texts(
        ctx: Context,
        texts: list[modify.TextModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 50 texts: text, position (metres, stays on its story),
        angle (radians), heightMm (paper mm) and justification. Refuses locked and
        hotlinked texts; verifies fields and never saves.
        """
        return await modify.modify_texts(client_of(ctx), texts, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def create_windows(
        ctx: Context,
        windows: list[openings.OpeningCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 20 windows in existing straight walls, in metres. center_offset is
        along the wall from its start; width/height/sill_height are optional. The Window
        tool default or an existing favorite_name decides the library part. Requires Tapir;
        apply identical inputs with explicit port and single-use token. Never saves."""
        return await openings.create_windows(
            client_of(ctx), windows, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_doors(
        ctx: Context,
        doors: list[openings.OpeningCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 20 doors in existing straight walls, in metres. center_offset is
        along the wall from its start; width/height/sill_height are optional. The Door
        tool default or an existing favorite_name decides the library part. Requires Tapir;
        apply identical inputs with explicit port and single-use token. Never saves."""
        return await openings.create_doors(client_of(ctx), doors, port, dry_run, confirmation_token)

    @mcp.tool(annotations=READ_ONLY)
    async def run_read_command(
        ctx: Context,
        command: str,
        parameters: dict[str, Any] | None = None,
        port: int | None = None,
    ) -> dict:
        """Run one read-only command from a closed list and return the raw response.
        command is 'API.<Command>' (official JSON API) or 'Tapir.<Command>' (Tapir add-on),
        e.g. 'Tapir.GetHotlinks'; parameters are sent unchanged. Writes, saves and unlisted
        commands are refused; see docs/GATEWAY.md. Prefer the dedicated tools when one fits."""
        return await gateway.run_read_command(client_of(ctx), command, parameters, port)

    @mcp.tool(annotations=WRITE)
    async def modify_labels(
        ctx: Context,
        labels: list[modify.LabelModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 50 labels. Text labels: text and height_mm (paper mm).
        Symbol labels: text_way (Parallel, Horizontal, Vertical, General) and
        always_readable. Tapir 1.7.0 cannot change label position/story here; other
        fields are refused. Explicit port and single-use token to apply; never saves.
        """
        return await modify.modify_labels(client_of(ctx), labels, port, dry_run, confirmation_token)

    @mcp.tool(annotations=READ_ONLY)
    async def list_issues(
        ctx: Context,
        port: int | None = None,
        query: str | None = None,
        offset: int = 0,
        limit: int = 200,
    ) -> dict:
        """List issues (GUID, name, tagText and native metadata), filtered and paginated."""
        return await issues_tool.list_issues(client_of(ctx), port, query, offset, limit)

    @mcp.tool(annotations=WRITE)
    async def create_issues(
        ctx: Context,
        issues: list[issues_tool.IssueCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 20 issues with name and optional tagText. Single-use
        confirmation and explicit apply port; receipt and read-back. Never saves or deletes.
        """
        return await issues_tool.create_issues(
            client_of(ctx), issues, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def attach_elements_to_issue(
        ctx: Context,
        issue_guid: str,
        element_guids: list[str],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/attach 1–100 existing elements to an issue as Highlight only.
        No Creation/Deletion/Modification marking; explicit apply port and single-use
        confirmation, per-element receipt and read-back. Never saves or deletes.
        """
        return await issues_tool.attach_elements_to_issue(
            client_of(ctx), issue_guid, element_guids, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_navigator_tree(
        ctx: Context,
        navigator_map: navigator_tool.NavigatorMap = "ProjectMap",
        port: int | None = None,
        query: str | None = None,
        offset: int = 0,
        limit: int = 200,
        publisher_set_name: str | None = None,
    ) -> dict:
        """Read ProjectMap, PublicViewMap, LayoutBook or one PublisherSets tree.
        Flattened GUID/name/type/parent/depth, root included. Query matches name/type/uiId
        before pagination. For PublisherSets, pass an exact publisher_set_name or get
        only the first native set. Never writes, saves or publishes.
        """
        return await navigator_tool.get_navigator_tree(
            client_of(ctx), navigator_map, port, query, offset, limit, publisher_set_name
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_schedules(
        ctx: Context,
        port: int | None = None,
        query: str | None = None,
        only_on_layouts: bool = False,
    ) -> dict:
        """List Interactive Schedules: name, ID, Project Map folder, saved views (with
        their View Map folder) and the layouts each one is placed on. Query matches name,
        ID or folder. Navigator only: no schedule fields or values. Never writes.
        """
        return await schedules_tool.list_schedules(client_of(ctx), port, query, only_on_layouts)

    @mcp.tool(annotations=EXPORT)
    async def export_model_table(
        ctx: Context,
        output_folder: str,
        definition: model_tables_tool.TableDefinition | None = None,
        definition_path: str | None = None,
        port: int | None = None,
        file_name: str | None = None,
    ) -> dict:
        """Build a table straight from the model and write it as a new XLSX, without the
        Publisher. The definition names element_types, columns (header + source: guid,
        type, builtin:<nonLocalizedName>, prop:<Group>/<Name>, class:<System>,
        param:<GDL name>), filters, group_by, sum_columns and sort_by. Sheets: the rows, a
        "Resumo" sheet with count and sums per group, and "Pendências" for required
        columns left empty. Pass definition or an absolute definition_path (.json). Never
        overwrites a file and never changes the model.
        """
        return await model_tables_tool.export_model_table(
            client_of(ctx), output_folder, definition, definition_path, port, file_name
        )

    @mcp.tool(annotations=READ_ONLY)
    async def check_table_data(
        ctx: Context,
        definition: model_tables_tool.TableDefinition | None = None,
        definition_path: str | None = None,
        port: int | None = None,
        limit: int = 100,
    ) -> dict:
        """Check the data behind a table: with the same definition as export_model_table,
        list the elements whose required columns (required=true) are empty, with counts
        per column and columns whose property or classification system does not exist.
        Read-only.
        """
        return await model_tables_tool.check_table_data(
            client_of(ctx), definition, definition_path, port, limit
        )

    @mcp.tool(annotations=WRITE)
    async def create_meshes(
        ctx: Context,
        meshes: list[meshes_tool.MeshCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 20 simple 3D terrains. outline x/y/z and base level in
        absolute project metres; explicit floor_index. No holes/arcs/internal contours.
        Default surface without skirt. One-use token and explicit apply port; never saves.
        """
        return await meshes_tool.create_meshes(
            client_of(ctx), meshes, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def modify_meshes(
        ctx: Context,
        meshes: list[meshes_tool.MeshModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 20 terrains: absolute base level, skirt_type/depth, ridges,
        show_lines. No boundary/topology changes; preserves story. Explicit apply port,
        one-use token and read-back; never saves.
        """
        return await meshes_tool.modify_meshes(
            client_of(ctx), meshes, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_view_settings(
        ctx: Context,
        view_guids: list[str],
        port: int | None = None,
    ) -> dict:
        """Read settings/errors per view (1–100 GUIDs). drawingScale is the denominator
        (100 means 1:100); zoom in metres and rotation in radians. Never writes.
        """
        return await views_tool.get_view_settings(client_of(ctx), view_guids, port)

    @mcp.tool(annotations=WRITE)
    async def set_view_settings(
        ctx: Context,
        changes: list[views_tool.ViewSettingsChange],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/set drawing_scale, layer_combination, zoom box in model metres and/or
        rotation in radians for up to 100 PublicViewMap views. Read-back checks settings
        unchanged except requested fields. No guaranteed Navigator Undo; previous values
        retained. Explicit apply port, single-use token and receipt; never saves/publishes.
        """
        return await views_tool.set_view_settings(
            client_of(ctx), changes, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_layer_combinations(
        ctx: Context,
        port: int | None = None,
        query: str | None = None,
        offset: int = 0,
        limit: int = 200,
        include_layers: bool = False,
    ) -> dict:
        """List saved layer combinations (GUID/name/index), filter and paginate.
        include_layers adds each saved layer's visibility/lock/wireframe/intersection
        group, or a native error per combination. Never changes state or saves.
        """
        return await layer_settings_tool.list_layer_combinations(
            client_of(ctx), port, query, offset, limit, include_layers
        )

    @mcp.tool(annotations=WRITE)
    async def set_layer_settings(
        ctx: Context,
        changes: list[layer_settings_tool.LayerSettingsChange],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/set up to 50 existing layer flags: layer name/GUID, hidden, locked,
        wireframe, intersection_group (0–32767). Unspecified fields/name/GUID preserved.
        Protected first layer refused; no guaranteed Undo. Requires explicit apply port
        and one-use token, retains old values and checks read-back. Never saves/deletes.
        """
        return await layer_settings_tool.set_layer_settings(
            client_of(ctx), changes, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def add_comment_to_issue(
        ctx: Context,
        comments: list[issues_tool.IssueComment],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/add up to 20 issue comments (issue_guid, text, optional author).
        Explicit apply port, one-use token, per-comment receipt and read-back.
        Never attaches, deletes or saves.
        """
        return await issues_tool.add_comment_to_issue(
            client_of(ctx), comments, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_view_map_folders(
        ctx: Context,
        folders: list[navigator_tool.ViewMapFolder],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 20 View Map folders with name and existing parent_guid.
        Explicit apply port/token, receipt and tree verification. No guaranteed Undo; never saves.
        """
        return await navigator_tool.create_view_map_folders(
            client_of(ctx), folders, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def clone_to_view_map(
        ctx: Context,
        views: list[navigator_tool.ViewMapClone],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/clone up to 20 Project Map source_guid items into existing parent_guid
        View Map folders. Native settings inherited; no guaranteed Undo. Port/token/receipts,
        tree read-back; never moves, deletes, saves or publishes.
        """
        return await navigator_tool.clone_to_view_map(
            client_of(ctx), views, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_classification_items(
        ctx: Context,
        items: list[classifications.ClassificationItemCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 50 classification items: system_guid, parent_guid, id,
        name and optional description. Existing system/parent only; duplicate IDs refused.
        Explicit apply port/token, receipts and full item/tree read-back. Never deletes/saves.
        """
        return await classifications.create_classification_items(
            client_of(ctx), items, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_design_options(
        ctx: Context,
        port: int | None = None,
        query: str | None = None,
        offset: int = 0,
        limit: int = 200,
    ) -> dict:
        """List Design Option sets, options and combinations. Query filters options by
        id/name/set; pagination applies to options. Requires Archicad 29+ and Tapir 1.7.0.
        Changes nothing.
        """
        return await design_options.list_design_options(client_of(ctx), port, query, offset, limit)

    @mcp.tool(annotations=READ_ONLY)
    async def get_elements_of_design_options(
        ctx: Context, design_option_guids: list[str], port: int | None = None
    ) -> dict:
        """List elements belonging to 1–500 Design Options, preserving native errors per
        option. Requires Archicad 29+ and Tapir 1.7.0. Changes nothing.
        """
        return await design_options.get_elements_of_design_options(
            client_of(ctx), design_option_guids, port
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_design_options_for_elements(
        ctx: Context, element_guids: list[str], port: int | None = None
    ) -> dict:
        """Read the Design Option status of 1–500 elements: linked option, main model,
        missing option or nonexistent element. Archicad 29+ / Tapir 1.7.0. Changes nothing.
        """
        return await design_options.get_design_options_for_elements(
            client_of(ctx), element_guids, port
        )

    @mcp.tool(annotations=WRITE)
    async def create_sections(
        ctx: Context,
        sections: list[sections_tool.SectionCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 20 straight sections: start and end {x, y} in metres,
        floor_index, a name new in the Project Map, and depth (metres, default 1). The
        section looks to the left of start->end; marker and settings come from the Section
        tool. Each is read back on its story and in the Project Map. Explicit apply port,
        one-use token and receipt; never saves.
        """
        return await sections_tool.create_sections(
            client_of(ctx), sections, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_favorites_from_elements(
        ctx: Context,
        new_favorites: list[favorites.FavoriteFromElement],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 50 new favorites, each from one existing element:
        element_guid, favorite (a name new for that element's type) and optional folder
        (list of folder names in the Favorites palette). Captures settings,
        classifications, editable property values. Never overwrites a favorite. Each new
        name is read back. Explicit apply port, one-use token and receipt; never saves.
        """
        return await favorites.create_favorites_from_elements(
            client_of(ctx), new_favorites, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def set_attribute_property_values(
        ctx: Context,
        changes: list[attribute_properties.AttributePropertyChange],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/apply up to 100 custom property values on attributes (building
        materials, composites, profiles and others): attribute_guid, property_guid and
        value as display text, in the format the preview shows for the current value.
        Refuses read-only or unavailable properties. Each value is read back as text.
        Explicit apply port, one-use token and receipt; never saves.
        """
        return await attribute_properties.set_attribute_property_values(
            client_of(ctx), changes, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_interior_elevations(
        ctx: Context,
        interior_elevations: list[interior_elevations_tool.InteriorElevationCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 20 interior elevations: nodes (2 to 50 {x, y} points in
        metres, one segment per consecutive pair), closed (repeat the first point),
        floor_index, a name new in the Project Map, optional reference_id and depth
        (metres, default 1). Each segment looks to the left of its direction, so a room's
        corners in anticlockwise order look at its walls from inside. Read back on the
        story and in the Project Map. Explicit apply port, one-use token and receipt;
        never saves.
        """
        return await interior_elevations_tool.create_interior_elevations(
            client_of(ctx), interior_elevations, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_hotlinks(
        ctx: Context,
        port: int | None = None,
        query: str | None = None,
        offset: int = 0,
        limit: int = 200,
    ) -> dict:
        """List linked Module and XRef nodes in tree order with GUID, source path,
        parent and depth. Query matches name, type or path; pages up to 500. Read-only,
        requires Tapir 1.7.0.
        """
        return await hotlinks.list_hotlinks(client_of(ctx), port, query, offset, limit)

    @mcp.tool(annotations=READ_ONLY)
    async def list_keynotes(ctx: Context, port: int | None = None) -> dict:
        """Keynote folders and items (Archicad 28+): GUID, parent folder GUID, key path,
        key, title, description and reference. Requires Tapir."""
        return await keynotes.list_keynotes(client_of(ctx), port)

    @mcp.tool(annotations=WRITE)
    async def create_keynote_folders(
        ctx: Context,
        folders: list[keynotes.KeynoteFolderCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 50 keynote folders: key (new in the whole keynote tree),
        title and optional parent_folder_guid from list_keynotes (root otherwise). Only
        adds. Read back by GUID. Explicit apply port, one-use token and receipt; never
        saves."""
        return await keynotes.create_keynote_folders(
            client_of(ctx), folders, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_keynote_items(
        ctx: Context,
        items: list[keynotes.KeynoteItemCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 100 keynote items: key (new in the whole keynote tree),
        optional title, description, reference and parent_folder_guid from list_keynotes
        (root otherwise). Only adds. Read back by GUID. Explicit apply port, one-use token
        and receipt; never saves."""
        return await keynotes.create_keynote_items(
            client_of(ctx), items, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_morphs(
        ctx: Context,
        morphs: list[morphs_tool.MorphCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 50 box morphs: base corner x/y/z in absolute project metres,
        positive size_x/size_y/size_z and explicit floor_index. Material and display take
        the Morph defaults. Reads back story, origin, axes and 3D box. Explicit apply port,
        one-use token and receipt; never saves."""
        return await morphs_tool.create_morphs(
            client_of(ctx), morphs, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_stairs(
        ctx: Context,
        stairs: list[stairs_tool.StairCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 20 straight stairs: a start-end baseline in metres,
        base_level (absolute Z) and explicit floor_index. Optional total_height,
        flight_width, risers and `favorite` (a Stair favorite's name); what is left out
        comes from the Stair tool defaults or the favorite. Create on the story Archicad
        shows. Reads back type, story and 3D box. Explicit apply port, one-use token and
        receipt; never saves."""
        return await stairs_tool.create_stairs(
            client_of(ctx), stairs, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_wall_thickness_dimensions(
        ctx: Context,
        dimensions: list[wall_dimensions_tool.WallThicknessDimension],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 50 associative thickness dimensions on existing editable
        walls (wall_guid), one per wall, on the wall's story. Optional reference_point and
        direction in plan metres; default crosses the wall's middle. Explicit apply port,
        one-use token and receipt; never saves."""
        return await wall_dimensions_tool.create_wall_thickness_dimensions(
            client_of(ctx), dimensions, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_associative_dimensions(
        ctx: Context,
        dimensions: list[wall_dimensions_tool.WallPointsDimension],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 50 linear dimensions between wall ends: points
        [{wall_guid, end: start|end}] (2 to 20, straight walls on one story),
        reference_point the line passes through, optional direction (default the first
        wall's). Linked to the walls; read back point by point. Explicit apply port,
        one-use token and receipt; never saves."""
        return await wall_dimensions_tool.create_associative_dimensions(
            client_of(ctx), dimensions, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_openings(
        ctx: Context,
        openings: list[voids_tool.OpeningVoid],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 50 rectangular Opening-tool openings (Archicad 26+) in
        existing editable walls or slabs (owner_guid): base_point x/y/z in absolute project
        metres, z being the bottom edge, plus positive width and height. Other settings take
        the Opening tool defaults. Reads back the type and the host's connected openings.
        Explicit apply port, one-use token and receipt; never saves."""
        return await voids_tool.create_openings(
            client_of(ctx), openings, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def read_scene_model(
        ctx: Context,
        port: int | None = None,
        min_z: float | None = None,
        max_z: float | None = None,
    ) -> dict:
        """Plan 3D scenes: rooms (zone name, number, area, 3D box, suggested cameras) and
        boxes of walls, columns, objects, doors, windows and curtain walls; min_z/max_z
        keep one height band. Official API only. Rules in docs/3D_SCENES.md."""
        return await scenes_tool.read_scene_model(client_of(ctx), port, min_z, max_z)

    @mcp.tool(annotations=VIEW, structured_output=False)
    async def shoot_3d_scenes(
        ctx: Context,
        scenes: list[scenes_tool.Scene],
        port: int | None = None,
        image_format: Literal["jpg", "png"] = "jpg",
    ) -> list:
        """Set up to 8 scenes in the 3D window and return their images to judge: name,
        then perspective (camera, target, view_cone in radians, two_point; target.z left
        out keeps it level) or parallel (azimuth) with optional cut_height. Puts the 3D
        camera and cut back. Changes no element. Needs the ArchicadMcpAberto add-on."""
        report, images = await scenes_tool.shoot_3d_scenes(
            client_of(ctx), scenes, port, image_format
        )
        content: list = [TextContent(type="text", text=json.dumps(report, ensure_ascii=False))]
        for name, data in images:
            content.append(TextContent(type="text", text=name))
            content.append(Image(data=data, format="jpeg" if image_format == "jpg" else "png"))
        return content

    @mcp.tool(annotations=WRITE)
    async def save_room_plan_views(
        ctx: Context,
        folder_path: list[str],
        rooms: list[str] | None = None,
        stories: list[int] | None = None,
        prefix: str = "AMP",
        first_number: int = 1,
        margin: float = 0.5,
        scale: int | None = 25,
        layer_combination: str | None = None,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Room enlargement views: per zone (all, or rooms by name or number, on stories),
        save its story's floor plan in the View Map framed on the room plus margin (m),
        at scale (25 = 1:25) and an optional layer_combination, in folder_path + a folder
        named after the room, numbered "AMP 01 - <room>" by story and zone number.
        Preview first; apply with explicit port and token. Needs the ArchicadMcpAberto
        add-on. Outside Undo; never saves."""
        return await room_views_tool.save_room_plan_views(
            client_of(ctx), folder_path, rooms, stories, prefix, first_number, margin, scale,
            layer_combination, port, dry_run, confirmation_token,
        )  # fmt: skip

    @mcp.tool(annotations=READ_ONLY)
    async def list_project_map_cameras(ctx: Context, port: int | None = None) -> dict:
        """Every camera of the Project Map: item GUID, name, camera GUID and camera path.
        Read only: Archicad refuses renaming Project Map cameras, so rename them by hand.
        Needs the ArchicadMcpAberto add-on."""
        return await project_map_names_tool.list_project_map_cameras(client_of(ctx), port)

    @mcp.tool(annotations=WRITE)
    async def save_3d_scenes(
        ctx: Context,
        scenes: list[scenes_tool.Scene],
        folder_path: list[str],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
        as_cameras: bool = True,
        camera_path_name: str = scenes_tool.DEFAULT_CAMERA_PATH,
        first_camera_number: int = 1,
    ) -> dict:
        """Preview/save up to 60 scenes (shoot_3d_scenes shape) in the View Map, in
        folder_path + each scene's folder (one per room); folders are created when missing.
        Every scene is saved as a 3D view; by default each perspective is also a camera of
        ONE path camera_path_name, named "<n> <ROOM> - <name>", with no View Map item.
        For BIMx put only that path in the Publisher set (one model, cameras as gallery).
        Apply identical inputs with explicit port and one-use token. Puts the 3D window
        back. Never saves the project. Needs the ArchicadMcpAberto add-on."""
        return await scenes_tool.save_3d_scenes(
            client_of(ctx), scenes, folder_path, port, dry_run, confirmation_token,
            as_cameras, camera_path_name, first_camera_number,
        )  # fmt: skip

    @mcp.tool(annotations=WRITE)
    async def create_composites(
        ctx: Context,
        composites: list[composites_tool.CompositeCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 20 composites: name, use_with (Wall, Slab, Roof, Shell)
        and up to 20 skins, each a building material by name, thickness in metres, type
        (Core, Finish, Other) and frame pen. Separators use separator_line (default: the
        first line type) and separator_pen. An existing name is refused, never
        overwritten. Apply with explicit port and single-use token; each is read back.
        Requires Tapir. Never saves."""
        return await composites_tool.create_composites(
            client_of(ctx), composites, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_drawings(
        ctx: Context,
        drawings: list[drawings_tool.DrawingCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview placing up to 20 views on layouts as Drawings: view (a View Map view
        name, or a Navigator item GUID from get_navigator_tree), layout (a Layout Book
        layout name or GUID), position (the Drawing's centre on the layout, metres of
        paper), optional name and angle. Folders, layouts and placed Drawings are refused.
        Apply with explicit port and single-use token; each is found on its layout after.
        Requires Tapir. Never saves."""
        return await drawings_tool.create_drawings(
            client_of(ctx), drawings, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def add_stories(
        ctx: Context,
        stories: list[stories_tool.StoryCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 20 stories: name, absolute level in metres and optional
        show_on_sections. Each goes above the top story or below the bottom one
        (basements); levels between stories are refused. Existing stories are kept as
        they are; structure_after shows every height. Apply with explicit port and
        single-use token; read back by GetStories. Requires Tapir. Never saves."""
        return await stories_tool.add_stories(
            client_of(ctx), stories, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_design_options(
        ctx: Context,
        sets: list[str] | None = None,
        options: list[design_option_create_tool.OptionCreate] | None = None,
        combinations: list[design_option_create_tool.CombinationCreate] | None = None,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding design option sets (names), options ({name, id, set}: an
        existing set or one of sets) and combinations ({name, options: option ids}), up
        to 20 of each, in that order. Existing names and ids are refused; nothing is
        changed and no element is moved. Apply with explicit port and single-use token;
        all read back. Requires Tapir and Archicad 29+. Never saves."""
        return await design_option_create_tool.create_design_options(
            client_of(ctx), sets, options, combinations, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def move_to_design_options(
        ctx: Context,
        moves: list[design_option_create_tool.OptionMove],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview putting up to 100 elements in a design option: {element_guid, option}
        with the option's string id (list_design_options), or option null for the main
        model. The preview shows from and to. Apply with explicit port and single-use
        token; each is read back. Requires Tapir and Archicad 29+. Never saves."""
        return await design_option_create_tool.move_to_design_options(
            client_of(ctx), moves, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_solid_operations(
        ctx: Context,
        links: list[solids_tool.SolidLink],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 50 solid element operations: target_guid, operator_guid,
        operation (Subtraction, SubtractionUpwards, SubtractionDownwards, Intersection,
        Addition), inherit_operator_attributes, skip_polygon_holes. Both elements must be
        editable; an existing link is refused. Apply with explicit port and single-use
        token; each link is read back. Requires Tapir. Never saves."""
        return await solids_tool.create_solid_operations(
            client_of(ctx), links, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def trim_to_roof(
        ctx: Context,
        element_guids: list[str],
        roof_guid: str,
        keep: Literal["KeepInside", "KeepOutside", "KeepAll"] = "KeepInside",
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview trimming up to 100 editable elements (walls, columns, beams...) with
        one roof or shell, keeping the part inside (below), outside or all. An existing
        trim by that roof is refused. Apply with explicit port and single-use token; each
        trim is read back. Requires Tapir. Never saves."""
        return await solids_tool.trim_to_roof(
            client_of(ctx), element_guids, roof_guid, keep, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def remove_solid_operations(
        ctx: Context,
        links: list[solids_tool.LinkPair],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview removing up to 50 existing solid element operations: target_guid and
        operator_guid. Both elements must be editable and the link must exist; the
        elements stay. Apply with explicit port and single-use token; each removal is
        read back. Requires Tapir. Never saves."""
        return await solids_tool.remove_solid_operations(
            client_of(ctx), links, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def remove_trims(
        ctx: Context,
        element_guids: list[str],
        roof_guid: str,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview removing the trim of one roof or shell from up to 100 editable elements
        it trims; the elements stay. Apply with explicit port and single-use token; each
        removal is read back. Requires Tapir. Never saves."""
        return await solids_tool.remove_trims(
            client_of(ctx), element_guids, roof_guid, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def modify_lamps(
        ctx: Context,
        lamps: list[modify.LampModify],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/edit up to 50 lamps: origin {x, y}, level from its story, dimensions
        {x, y, z} in metres (z through ZZYZX) and lightIsOn. Refuses a level that changes
        story, locked and hotlinked lamps; verifies fields and never saves. Requires
        Tapir."""
        return await modify.modify_lamps(client_of(ctx), lamps, port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def create_classification_systems(
        ctx: Context,
        systems: list[classification_systems_tool.SystemCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 10 classification systems: name, version, description,
        source, date (YYYY-MM-DD, today if omitted) and items, a tree of {id, name,
        description, children} with at least one item. A name and version already used is
        refused. Apply with explicit port and single-use token; the system and its whole
        tree are read back. create_classification_items adds items to an existing system.
        Requires Tapir. Never saves."""
        return await classification_systems_tool.create_classification_systems(
            client_of(ctx), systems, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def update_drawings(
        ctx: Context,
        layouts: list[str],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview updating every Drawing on up to 20 layouts (name or GUID) from its
        source view, as Update Drawing does (Archicad 27+). The preview lists the
        Drawings; a layout without Drawings is refused. Apply with explicit port and
        single-use token. Archicad has no read-back of the update, so the receipt stays
        unverified. Requires Tapir. Never saves."""
        return await drawings_tool.update_drawings(
            client_of(ctx), layouts, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_surfaces(
        ctx: Context,
        surfaces: list[surfaces_tool.SurfaceCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 50 surfaces, each a copy of an existing surface
        (based_on, by name) with a new name and optional color {red, green, blue} 0..1,
        transparency 0..100, material_type (General, Simple, Matte, Metal, Plastic,
        Glass, Glowing, Constant) and keep_texture. An existing name is refused. Apply
        with explicit port and single-use token; every field is read back. Requires
        Tapir. Never saves."""
        return await surfaces_tool.create_surfaces(
            client_of(ctx), surfaces, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_element_hotspots(
        ctx: Context, element_guids: list[str], port: int | None = None
    ) -> dict:
        """Read up to 200 elements' hotspots: x, y, z, neigId and inIndex, plus an object's
        origin and angle. Needs the ArchicadMcpAberto add-on."""
        return await hotspot_dimensions_tool.list_element_hotspots(
            client_of(ctx), element_guids, port
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_dimension_favorite(ctx: Context, name: str, port: int | None = None) -> dict:
        """Read what a Dimension favorite holds: layer, pens, marker, witness lines and text
        (font, size, pen, frame). Creates nothing. Needs the ArchicadMcpAberto add-on."""
        return await hotspot_dimensions_tool.get_dimension_favorite(client_of(ctx), name, port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_dimensions(
        ctx: Context, element_guids: list[str], port: int | None = None
    ) -> dict:
        """Read up to 200 dimensions: settings, line, and each witness point with its
        reference, location, measured value and text. Needs the ArchicadMcpAberto add-on."""
        return await hotspot_dimensions_tool.get_dimensions(client_of(ctx), element_guids, port)

    @mcp.tool(annotations=READ_ONLY)
    async def check_dimensions_over_hotspots(
        ctx: Context,
        element_guids: list[str],
        dimension_guids: list[str] | None = None,
        port: int | None = None,
        clearance: float = 0.14,
    ) -> dict:
        """List dimension lines crossing the hotspot area of the given elements, or closer
        than clearance metres, for all dimensions unless dimension_guids is given. Run it
        after dimensioning, then look at get_plan_window_image. Needs the
        ArchicadMcpAberto add-on."""
        return await hotspot_dimensions_tool.check_dimensions_over_hotspots(
            client_of(ctx), element_guids, dimension_guids, port, clearance
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_archicad_window_image(
        ctx: Context, port: int | None = None, region: list[int] | None = None
    ) -> list:
        """See the Archicad window as the user sees it, whatever it shows: plan, section, 3D,
        layout, schedule, worksheet or an open dialog. region [left, top, right, bottom] in
        pixels of the full window shows only that part. Use it to check your work: numbers do
        not prove legibility. Windows only; the window must not be minimized."""
        result = await window_capture_tool.get_archicad_window_image(client_of(ctx), port, region)
        note = {k: result[k] for k in ("port", "title", "width", "height")}
        return [note, Image(data=result["png"], format="png")]

    @mcp.tool(annotations=VIEW)
    async def fit_in_window(
        ctx: Context, element_guids: list[str], port: int | None = None
    ) -> dict:
        """Zoom the current window to these elements, to look at them with
        get_archicad_window_image. Changes the view, no element."""
        return await window_capture_tool.fit_in_window(client_of(ctx), element_guids, port)

    @mcp.tool(annotations=VIEW)
    async def window_zoom(
        ctx: Context, zoom: dict[str, float] | None = None, port: int | None = None
    ) -> dict:
        """Read the area the current plan, section, detail, worksheet or layout window shows or,
        given zoom {xMin, yMin, xMax, yMax} in metres, show that area. Changes the view, no
        element. Needs the ArchicadMcpAberto add-on, revision R19."""
        return await window_capture_tool.window_zoom(client_of(ctx), zoom, port)

    @mcp.tool(annotations=VIEW)
    async def pan_window(
        ctx: Context, right: float = 0.0, up: float = 0.0, port: int | None = None
    ) -> dict:
        """Move the current 2D window's view by this many metres, keeping the zoom. Changes the
        view, no element. Needs the ArchicadMcpAberto add-on, revision R19."""
        return await window_capture_tool.pan_window(client_of(ctx), right, up, port)

    @mcp.tool(annotations=VIEW)
    async def open_navigator_item(
        ctx: Context, navigator_item_guid: str, port: int | None = None
    ) -> dict:
        """Show a story, section, detail, worksheet or layout from the navigator, to look at it
        with get_archicad_window_image. Changes the open window, no element. A schedule cannot
        be opened from here: ask the user to open it, then look at the window."""
        return await window_capture_tool.open_navigator_item(
            client_of(ctx), navigator_item_guid, port
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_plan_window_image(
        ctx: Context, zoom: dict[str, float] | None = None, port: int | None = None
    ) -> Image:
        """See the current floor plan or other 2D window as an image, showing zoom {xMin, yMin,
        xMax, yMax} in metres if given; the zoom returns afterwards. Changes no element. Needs
        the ArchicadMcpAberto add-on, revision R18."""
        result = await hotspot_dimensions_tool.get_plan_window_image(client_of(ctx), zoom, port)
        return Image(data=base64.b64decode(result["image"]), format="png")

    @mcp.tool(annotations=WRITE)
    async def create_linear_dimensions(
        ctx: Context,
        dimensions: list[hotspot_dimensions_tool.LinearDimension],
        favorite: str | None = None,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 50 associative linear dimensions, each with reference_point,
        direction and witnesses [{element_guid, in_index or reference: "origin"}], from one
        Dimension favorite or the tool defaults. Apply with explicit port and single-use
        token; one Undo step, each read back, text settings compared with the favorite.
        Needs the ArchicadMcpAberto add-on. Never saves."""
        return await hotspot_dimensions_tool.create_linear_dimensions(
            client_of(ctx), dimensions, favorite, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_section_cut_elements(
        ctx: Context,
        navigator_guid: str,
        port: int | None = None,
        parent_guids: list[str] | None = None,
        rebuild: bool = False,
        include_hotspots: bool = True,
    ) -> dict:
        """List what a section, elevation or interior elevation (Project Map item GUID) cuts
        or shows, per model element: type, story, layer, absolute z_min/z_max, and its section
        elements with hotspots and extent in the view (x along the cut, y the height). Works
        when get_section_elements is empty; rebuild=true generates a view never opened.
        Needs the ArchicadMcpAberto add-on. Changes nothing in the model."""
        return await section_dimensions_tool.get_section_cut_elements(
            client_of(ctx), navigator_guid, port, parent_guids, rebuild, include_hotspots
        )

    @mcp.tool(annotations=WRITE)
    async def create_section_dimensions(
        ctx: Context,
        navigator_guid: str,
        dimensions: list[section_dimensions_tool.SectionDimension],
        favorite: str | None = None,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview up to 50 vertical associative dimensions inside one section or elevation
        (Project Map item GUID). Each: station_x (view x of the line) and points
        [{element_guid, at: top|bottom, near_x?}] on elements the view cuts (floor slab,
        finish, wall base/top, ceiling), from get_section_cut_elements. One Dimension favorite
        or the tool defaults. Apply with explicit port and single-use token; one Undo step,
        read back point by point. Needs the ArchicadMcpAberto add-on. Never saves.

        For demolition and construction sections, dimension new floors, walls and ceilings
        by default, using the matching demolition and construction dimension favorite.
        Work from right to left across the section, placing vertical lines to the left
        of their local reference with dimension text on the left, following the user's
        approved examples. Check every distinct height and level throughout the section.
        Organize chains by room or construction detail. Dimension a local lowered ceiling
        inside its own room, with local lower and upper references. General chains use
        the relevant floor/slab and roof or upper slab, including existing references.
        Use civil construction levels when specified: in WG Formosa_R06 the base is
        the structural slab surface, before floor finishes. For example, slab -0.20 m
        to ceiling +2.50 m is 2.70 m. Confirm the datum for each subsequent project.
        Place the first line 0.50 m from its local drawing reference and space parallel
        lines by 0.20 m. Rebuild and verify every point, value, association and text
        position. Report missing points or fixed dimensions explicitly.
        Full workflow and approved examples: docs/SECTION_DIMENSIONS.md."""
        return await section_dimensions_tool.create_section_dimensions(
            client_of(ctx), navigator_guid, dimensions, favorite, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_grid_elements(
        ctx: Context, port: int | None = None, include_parameters: bool = False
    ) -> dict:
        """List every grid line (Grid Tool element): start, end, angle, length, story,
        layer index and library part; include_parameters adds the GDL parameters and the
        Grid Tool defaults. Needs the ArchicadMcpAberto add-on."""
        return await grids_tool.list_grid_elements(client_of(ctx), port, include_parameters)

    @mcp.tool(annotations=WRITE)
    async def create_grid_elements(
        ctx: Context,
        grids: list[grids_tool.GridCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview drawing up to 50 grid lines, each from start to end {x, y} on
        floor_index, with optional layer (name) and GDL parameters [{name, value}] such as
        the bubble text (names from list_grid_elements with include_parameters). The
        length comes from the points. Apply with explicit port and single-use token; one
        Undo step, every line read back. Needs the ArchicadMcpAberto add-on. Never saves."""
        return await grids_tool.create_grid_elements(
            client_of(ctx), grids, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def move_navigator_items(
        ctx: Context,
        map: Literal["view_map", "layout_book"],
        moves: list[navigator_moves_tool.Move],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview moving up to 50 items: in the View Map, views and folders into a folder;
        in the Layout Book, layouts and subsets into a subset or the top of the book.
        item and folder are names or GUIDs (a repeated name needs the GUID).
        Pass folder=null for the Layout Book root. A move into the current parent or into
        the item itself is refused. Apply with explicit
        port and single-use token; one move at a time, each read back. Requires Tapir.
        Never saves."""
        return await navigator_moves_tool.move_navigator_items(
            client_of(ctx), map, moves, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def update_favorites_from_elements(
        ctx: Context,
        favorites_to_update: list[favorites.FavoriteUpdate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview overwriting up to 50 EXISTING favorites, each with the settings,
        classifications and property values of one element of the favorite's type
        (element_guid, favorite). The old settings are not kept: copy them first with
        create_favorites_from_elements if they matter. Apply with explicit port and
        single-use token. Tapir cannot read a favorite's settings, so the receipt stays
        unverified. Requires Tapir. Never saves."""
        return await favorites.update_favorites_from_elements(
            client_of(ctx), favorites_to_update, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def create_layout_subsets(
        ctx: Context,
        subsets: list[layout_book_tool.SubsetCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview adding up to 20 Layout Book subsets: name, parent (an existing subset
        by name or GUID; omitted for the top of the book), optional own ID prefix and
        numbering (abc, ABC, 1, 01, 001, 0001, noID). A name already under that parent
        is refused. Apply with explicit port and single-use token; each is read back in
        the Layout Book. create_layouts takes the subset to put layouts in. Requires
        Tapir. Never saves."""
        return await layout_book_tool.create_layout_subsets(
            client_of(ctx), subsets, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def place_hotlinks(
        ctx: Context,
        placements: list[hotlinks_tool.HotlinkPlace],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview placing up to 20 hotlink modules: source_path (absolute .mod or .pln
        path on the Archicad computer), origin {x, y, z?} in metres, floor_index, angle
        (radians), mirrored, optional node name and single_story (one source story).
        A node for the same file is reused. Apply with explicit port and single-use
        token; each instance is read back. Requires Tapir. Never saves."""
        return await hotlinks_tool.place_hotlinks(
            client_of(ctx), placements, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_attribute_details(
        ctx: Context,
        kind: attributes_details.AttributeKind,
        guids: list[str] | None = None,
        port: int | None = None,
    ) -> dict:
        """Read details for up to 500 composites, profiles, surfaces, building material
        physics, zone categories, pen tables, line types or fill types. Omit guids to
        read that whole attribute kind. Native errors remain per item; never writes."""
        return await attributes_details.get_attribute_details(client_of(ctx), kind, guids, port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_ifc_of_elements(
        ctx: Context, element_guids: list[str], port: int | None = None
    ) -> dict:
        """Read IFC type, IDs and properties for up to 100 elements. No export."""
        return await ifc.get_ifc_of_elements(client_of(ctx), element_guids, port)

    @mcp.tool(annotations=READ_ONLY)
    async def find_elements_by_ifc_ids(
        ctx: Context, ifc_ids: list[str], port: int | None = None
    ) -> dict:
        """Find Archicad elements for up to 100 IFC GlobalIds; read-only."""
        return await ifc.find_elements_by_ifc_ids(client_of(ctx), ifc_ids, port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_project_location(ctx: Context, port: int | None = None) -> dict:
        """Read geolocation, survey point and calculation units; north is radians."""
        return await project_location.get_project_location(client_of(ctx), port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_layout_settings(
        ctx: Context, layout_database_guids: list[str], port: int | None = None
    ) -> dict:
        """Read sizes, margins, numbering and custom data for up to 100 layouts."""
        return await project_location.get_layout_settings(
            client_of(ctx), layout_database_guids, port
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_dimension_data(
        ctx: Context, element_guids: list[str], port: int | None = None
    ) -> dict:
        """Read source-derived dimension data for up to 100 elements."""
        return await project_resources.get_dimension_data(client_of(ctx), element_guids, port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_model_view_options(ctx: Context, port: int | None = None) -> dict:
        """List the project's model-view-option combinations."""
        return await project_resources.get_model_view_options(client_of(ctx), port)

    @mcp.tool(annotations=READ_ONLY)
    async def list_libraries(
        ctx: Context, folder_types: list[str] | None = None, port: int | None = None
    ) -> dict:
        """List project libraries and requested Archicad special folders."""
        return await project_resources.list_libraries(client_of(ctx), folder_types, port)

    @mcp.tool(annotations=READ_ONLY)
    async def capture_view_image(
        ctx: Context,
        zoom: dict | None = None,
        port: int | None = None,
    ) -> list:
        """Look at Archicad: return the active 2D window (plan, section, elevation,
        detail, worksheet) as a PNG, optionally zoomed to {xMin, yMin, xMax, yMax} in
        metres (the zoom is restored). Use it after every edit to check the result.
        Never edits or saves. Needs the companion add-on (GetPlanWindowImage)."""
        result = await view_image.capture_view_image(client_of(ctx), zoom, port)
        data = base64.b64decode(result.pop("png_base64"))
        return [TextContent(type="text", text=json.dumps(result)), Image(data=data, format="png")]

    @mcp.tool(annotations=READ_ONLY)
    async def get_element_preview(
        ctx: Context,
        element_guids: list[str],
        image_type: Literal["2D", "Section", "3D"] = "3D",
        width: int = 128,
        height: int = 128,
        port: int | None = None,
    ) -> list:
        """Return PNG MCP image content for up to 10 element previews."""
        result = await preview_images.get_element_preview(
            client_of(ctx), element_guids, image_type, width, height, port
        )
        return result["content"]

    @mcp.tool(annotations=READ_ONLY)
    async def get_zone_image(
        ctx: Context,
        zone_guids: list[str],
        width: int = 256,
        height: int = 256,
        offset: float = 0.001,
        scale: float = 0.005,
        port: int | None = None,
    ) -> list:
        """Return PNG MCP image content for up to 10 zone plan images."""
        result = await preview_images.get_zone_image(
            client_of(ctx), zone_guids, width, height, offset, scale, port
        )
        return result["content"]

    @mcp.tool(annotations=READ_ONLY)
    async def get_favorite_preview(
        ctx: Context,
        favorite_names: list[str],
        image_type: Literal["2D", "Section", "3D"] = "3D",
        width: int = 128,
        height: int = 128,
        port: int | None = None,
    ) -> list:
        """Return PNG MCP image content for up to 10 favorite previews."""
        result = await preview_images.get_favorite_preview(
            client_of(ctx), favorite_names, image_type, width, height, port
        )
        return result["content"]

    @mcp.tool(annotations=READ_ONLY)
    async def get_zone_boundaries(
        ctx: Context, zone_guids: list[str], port: int | None = None
    ) -> dict:
        """Read Tapir boundary surfaces for up to 100 zones, in metres."""
        return await zones_read_tool.get_zone_boundaries(client_of(ctx), zone_guids, port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_zone_relations(
        ctx: Context,
        zone_guids: list[str],
        other_element_type: str | None = None,
        port: int | None = None,
    ) -> dict:
        """Read type-specific relations for up to 100 zones; optional type filter."""
        return await zones_read_tool.get_zone_relations(
            client_of(ctx), zone_guids, other_element_type, port
        )

    @mcp.tool(annotations=WRITE)
    async def create_layer_combinations(
        ctx: Context,
        combinations: list[layer_settings_tool.LayerCombinationCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview/create up to 20 new layer combinations. Every named layer must
        exist. Existing combination names are refused. Explicit apply port, one-use token,
        receipt and read-back; never overwrites, deletes or saves."""
        return await layer_settings_tool.create_layer_combinations(
            client_of(ctx), combinations, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_mep_systems(ctx: Context, port: int | None = None, limit: int = 100) -> dict:
        """List up to 100 MEP systems and project distribution systems."""
        return await mep_tool.list_mep_systems(client_of(ctx), port, limit)

    @mcp.tool(annotations=READ_ONLY)
    async def get_mep_elements(
        ctx: Context,
        element_types: list[str] | None = None,
        domains: list[str] | None = None,
        limit: int = 100,
        port: int | None = None,
    ) -> dict:
        """List up to 100 MEP elements with routing details and aligned ports."""
        return await mep_tool.get_mep_elements(client_of(ctx), element_types, domains, limit, port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_mep_preference_tables(
        ctx: Context, domain: Literal["Piping", "Ventilation"], port: int | None = None
    ) -> dict:
        """Read circular segment preference tables for one MEP domain."""
        return await mep_tool.get_mep_preference_tables(client_of(ctx), domain, port)

    @mcp.tool(annotations=READ_ONLY)
    async def find_collisions(
        ctx: Context,
        group1_guids: list[str],
        group2_guids: list[str],
        volume_tolerance: float = 0.001,
        perform_surface_check: bool = False,
        surface_tolerance: float = 0.001,
        port: int | None = None,
    ) -> dict:
        """Find collisions between two groups of up to 500 elements. Tolerances use
        project-independent SI: volume in m³ and surface area in m². Read-only."""
        return await collisions.find_collisions(
            client_of(ctx),
            group1_guids,
            group2_guids,
            volume_tolerance,
            perform_surface_check,
            surface_tolerance,
            port,
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_document_revisions(ctx: Context, port: int | None = None) -> dict:
        """List document revisions and their layout information; read-only."""
        return await revisions.list_document_revisions(client_of(ctx), port)

    @mcp.tool(annotations=READ_ONLY)
    async def list_revision_issues(ctx: Context, port: int | None = None) -> dict:
        """List revision issues and issuance state; never issues a revision."""
        return await revisions.list_revision_issues(client_of(ctx), port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_revision_changes(
        ctx: Context,
        element_guids: list[str] | None = None,
        layout_database_guids: list[str] | None = None,
        port: int | None = None,
    ) -> dict:
        """List revision changes and optionally aligned changes for up to 100 elements
        and 100 layout databases. Read-only; never emits or modifies a revision."""
        return await revisions.get_revision_changes(
            client_of(ctx), element_guids, layout_database_guids, port
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_subelements(
        ctx: Context, element_guids: list[str], port: int | None = None
    ) -> dict:
        """Read subelements of up to 100 curtain walls, stairs or railings."""
        return await element_structure.get_subelements(client_of(ctx), element_guids, port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_element_trims(
        ctx: Context, element_guids: list[str], port: int | None = None
    ) -> dict:
        """Read trim relationships for up to 100 elements."""
        return await element_structure.get_element_trims(client_of(ctx), element_guids, port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_solid_operation_links(
        ctx: Context, element_guids: list[str], port: int | None = None
    ) -> dict:
        """Read target/operator solid-operation links for up to 100 elements."""
        return await element_structure.get_solid_operation_links(
            client_of(ctx), element_guids, port
        )

    @mcp.tool(annotations=READ_ONLY)
    async def get_section_elements(
        ctx: Context, database_guids: list[str] | None = None, port: int | None = None
    ) -> dict:
        """Read generated section elements and their model owners in up to 100 databases."""
        return await element_structure.get_section_elements(client_of(ctx), database_guids, port)

    @mcp.tool(annotations=WRITE)
    async def create_profiles(
        ctx: Context,
        profile_data: list[profiles.ProfileCreate],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preview creating up to 20 complex profiles from an existing profile and/or
        caller-authored polygon skins. Skin contours use local metres; later contours
        are holes. Optionally control wall/beam/column/handrail/object use. Existing
        names are refused. Explicit apply port and single-use token; read-back
        verification; never overwrites or saves. Requires Tapir 1.7.0."""
        return await profiles.create_profiles(
            client_of(ctx), profile_data, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_camera_paths(ctx: Context, port: int | None = None) -> dict:
        """Read native camera paths, physical cameras and source-view identities."""
        return await camera_paths.list_camera_paths(client_of(ctx), port)

    @mcp.tool(annotations=WRITE)
    async def create_camera_paths_from_views(
        ctx: Context,
        path_name: str = "BIMx - Apresentação",
        view_guids: list[str] | None = None,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Create physical cameras from saved perspectives in Navigator order.
        Skip axonometries, separate representations, preserve existing cameras.
        Apply checkpoints automatically and saves to the same PLN. No publishing.
        Requires the updated native companion. Preview/token and explicit port to apply.
        """
        return await camera_paths.create_camera_paths_from_views(
            client_of(ctx), path_name, view_guids, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def begin_model_task(
        ctx: Context,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Preserve a verified pre-task PLN backup in 00 - Anteriores, including unsaved edits.
        Keep the working filename. Internal preview/apply is covered by the user's
        editing request; no manual Save As or test-project requirement.
        """
        return await model_tasks.begin_model_task(client_of(ctx), port, dry_run, confirmation_token)

    @mcp.tool(annotations=WRITE)
    async def finish_model_task(
        ctx: Context,
        task_token: str,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Save the completed editing task to the SAME PLN with its pre-task backup retained.
        Requires a verified begin_model_task token. Never blindly retry an unknown save.
        """
        return await model_tasks.finish_model_task(
            client_of(ctx), task_token, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def list_publisher_sets(ctx: Context, port: int | None = None) -> dict:
        """List publisher sets with their saved output path. Requires companion add-on."""
        return await publisher.list_publisher_sets(client_of(ctx), port)

    @mcp.tool(annotations=READ_ONLY)
    async def get_publisher_set_items(
        ctx: Context, publisher_set_name: str, port: int | None = None
    ) -> dict:
        """List the folders and items of one publisher set with their GUIDs and paths.
        Requires Tapir."""
        return await publisher.get_publisher_set_items(client_of(ctx), publisher_set_name, port)

    @mcp.tool(annotations=READ_ONLY)
    async def list_layouts(
        ctx: Context, name_contains: str | None = None, port: int | None = None
    ) -> dict:
        """List Layout Book layouts (GUID, ID, name, folder path), optionally filtered by
        text. Requires Tapir."""
        return await publisher.list_layouts(client_of(ctx), name_contains, port)

    @mcp.tool(annotations=WRITE)
    async def save_layouts_as_pdf(
        ctx: Context,
        layout_guids: list[str],
        output_folder: str,
        merged_pdf_name: str,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Save Layout Book layouts (GUIDs from list_layouts) as one merged PDF, pages in the
        given order, for example ground floor then first floor of one house. Does not use or
        change the Publisher. Preview first, explicit port and one-use token to apply. Only
        when the user asked. Requires companion add-on and Tapir."""
        return await publisher.save_layouts_as_pdf(
            client_of(ctx),
            layout_guids,
            output_folder,
            merged_pdf_name,
            port,
            dry_run,
            confirmation_token,
        )

    @mcp.tool(annotations=WRITE)
    async def publish_publisher_set(
        ctx: Context,
        publisher_set_name: str,
        output_folder: str,
        selected_item_guids: list[str] | None = None,
        merged_pdf_name: str | None = None,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Publish a publisher set, or only selected_item_guids (items of that set, from
        get_publisher_set_items), to an existing folder. With merged_pdf_name, the selection
        is merged in the given order into that single PDF and only it is written. Preview
        first, explicit port and one-use token to apply. Only publish when the user asked.
        No Undo. Requires companion add-on."""
        return await publisher.publish_publisher_set(
            client_of(ctx),
            publisher_set_name,
            output_folder,
            port,
            dry_run,
            confirmation_token,
            selected_item_guids,
            merged_pdf_name,
        )

    @mcp.tool(annotations=WRITE)
    async def save_project_as(
        ctx: Context,
        destination_path: str,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Save the in-memory project as a new absolute PLN on this computer.
        Preview first, explicit port and one-use token to apply. No overwrite/Undo.
        Requires the updated companion add-on; the server and Archicad must share files.
        Never blindly retry an unknown save. No archival in this explicit-path tool."""
        return await project_save.save_project_as(
            client_of(ctx), destination_path, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def save_next_project_revision(
        ctx: Context,
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Save next R/REV in the current folder, then move the previous PLN into
        00 - Anteriores only after native path and nonempty file verification. No overwrite,
        no Undo. Preview/token/explicit port required. Untitled/Teamwork refused.
        Requires updated companion add-on and server on the Archicad computer."""
        return await project_save.save_next_project_revision(
            client_of(ctx), port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=READ_ONLY)
    async def inspect_project_save(
        ctx: Context, destination_path: str, port: int | None = None
    ) -> dict:
        """Read native save identity and destination file metadata after an unknown
        result; never retries, saves or moves files. Requires companion add-on."""
        return await project_save.inspect_project_save(client_of(ctx), destination_path, port)

    @mcp.tool(annotations=READ_ONLY)
    async def inspect_object_replacements(
        ctx: Context,
        guids: list[str],
        target_unid: str | None = None,
        port: int | None = None,
        target_index: int | None = None,
    ) -> dict:
        """Read current object libraries, transforms, GDL parameters and exact target
        defaults. Supply either full target_unid or target_index from list_library_parts;
        index lookup resolves the full immutable ID to use in replacement previews.
        Use before retrying an unknown replacement outcome. No writes."""
        return await object_replacement.inspect_object_replacements(
            client_of(ctx), guids, target_unid, port, target_index
        )

    @mcp.tool(annotations=WRITE)
    async def replace_object_libraries(
        ctx: Context,
        replacements: list[object_replacement.Replacement],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Replace library parts of existing standalone Objects, preserving GUID and
        final dimensions. Requires the updated companion add-on, one exact target_unid
        per batch and explicit source_mount/target_mount {x,y,z} measured in metres in
        final-sized local axes before reflection/rotation. Never infer mounting points.
        Preview discloses parameter resets and anchor changes. Apply requires explicit
        port and single-use confirmation; inspect the receipt before retrying unknown
        results. One Undo batch; never imports or saves a project."""
        return await object_replacement.replace_object_libraries(
            client_of(ctx), replacements, port, dry_run, confirmation_token
        )

    @mcp.tool(annotations=WRITE)
    async def set_layout_numbering(
        ctx: Context,
        changes: list[layout_book_tool.LayoutNumberingChange],
        port: int | None = None,
        dry_run: bool = True,
        confirmation_token: str | None = None,
    ) -> dict:
        """Switch up to 20 existing layouts to automatic numbering or set custom IDs.
        Use Layout Book Navigator GUIDs. Apply with explicit port and single-use token.
        Automatic mode inherits existing numbering settings. Requires Tapir. Never saves.
        """
        return await layout_book_tool.set_layout_numbering(
            client_of(ctx), changes, port, dry_run, confirmation_token
        )

    return mcp


def main() -> None:
    create_server().run(transport="stdio")


if __name__ == "__main__":
    main()
