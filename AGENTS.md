# Instructions for AI agents (Codex, Claude Code and others)

This file is shared by every coding agent working on this repository. `CLAUDE.md` only
points here, so keep all agent instructions in this one file.

## Who this is for

The maintainer is Vitor, an architect in Brazil. **Talk to him in Brazilian Portuguese**,
directly and in plain words. Code, identifiers, commit messages, PR text and the English
README stay in English so the community can contribute.

## What this project is

An open source (MIT) MCP server for Archicad. It talks to a running Archicad through the
official JSON API on localhost (ports 19723 to 19743) and to the Tapir add-on through
`API.ExecuteAddOnCommand`. It exists because Graphisoft's own MCP is beta only in
Archicad 30 Collaborate and Max. Architecture decisions and the comparison with other
projects: https://claude.ai/artifact/B2FsgTjNSA9HM8aMvXHWEz

## Before you start, read

1. `docs/ESTADO.md`: where the work stopped and what comes next. Update it before you
   finish a session, so the next agent (Codex or Claude) can continue.
2. The lessons log on Vitor's Google Drive, when you can reach it:
   `<Drive>\02 - Empresarial\Projetos - Lab\Archicad\Archicad MCP\MCP Comunidade\Licoes-aprendidas.md`
   (`<Drive>` is `H:\Meu Drive` on one PC and may be `G:\Meu Drive` on the other).
   Add new lessons (LA-xxx) and open items (P-xxx) at the end; never renumber; re-read
   the file right before saving, because other agents edit it too.
3. `CONTRIBUTING.md` for where code goes and the rules for a tool.
4. `docs/FILA.md`: Codex's task queue, kept by Claude. When Vitor says "faça as tarefas
   de docs/FILA.md", follow the rules at the top of that file.

## Commands

```bash
uv sync
uv run pytest          # unit tests against tests/unit/fake_archicad.py
uv run ruff check .
uv run ruff format .
uv run archicad-mcp-aberto   # the MCP server (stdio)
```

Do not create the virtual environment inside Google Drive. Work from a clone on a local
disk.

## Test only what changed (Vitor, 29/10/2026)

Full test runs take too long. While you work, run only the tests that cover what you
changed: the test file of the tool you touched (`uv run pytest tests/unit/test_<tool>.py`),
plus the tests of any shared module you edited (connection, gateway, fake Archicad). In a
live test, check only the tools and behaviors the change touches. Run the full suite once
at the end (before you open or update a PR), when shared code changed, or when Vitor asks.
CI keeps running the full suite. Say in your report which tests you ran. This rule holds
for all of Vitor's projects (blocks, add-ons, MCPs).

## Rules

- Work on a branch and open a pull request to `main`. Claude merges a PR after its
  review, green CI and, when it touches Archicad behavior, a live test (Vitor's ok,
  11/10/2026). Codex never merges.
- Only report tests you actually ran. Say which Archicad version, build, language and
  Tapir version a live test used. Visual approval in Archicad is Vitor's.
- Vitor's current policy (27 October 2026): work in the project he requests, including
  saved/working projects. Do not require an untitled/test file or manual Save As.
  Before a requested editing task, preserve and verify an automatic _backup PLN
  in the project's `00 - Anteriores` folder (create it when missing; never a loose
  `Anteriores` folder, Vitor 05/11/2026). Keep only the newest backup per PLN:
  older `<stem>_backup*` files there are deleted (Vitor, 05/11/2026); include the current in-memory state, then save the result to the
  SAME working PLN at task completion. No automatic revision bump. His request
  authorizes this backup/save workflow; do not ask for it repeatedly. Do not save
  for read-only operations, silently switch projects or blindly retry unknown writes.
- With several Archicad instances open, never pick one: use `resolve_port`.
- Lengths in meters, angles in radians.
- When the fake Archicad learns a command, copy the response shape from a real Archicad.
  A wrong key in the fake once hid a bug (`propertyIds`, see CHANGELOG).
- A missing native command may go straight into our own add-on in `addon/` (Vitor,
  21/10/2026: "não quero ficar dependendo de update do Tapir"). Also send the same
  command to Tapir upstream as a suggestion, so it can replace ours later. The add-on
  needs a Graphisoft-issued MDID.
- Never delete files on Vitor's computer.

## Blocking dialogs and recovery

Follow `docs/POPUP_RECOVERY.md`. Busy/4001 and timeouts do not prove a hang,
missing add-on or open dialog. Inspect the explicit target first. Use a supported
MCP dialog action when available; otherwise Computer Use is the fallback only for
the blocking dialog, followed by a return to MCP. Preserve active user work and
reconcile unknown writes before any retry. This policy does not implement a generic
native popup-clicking tool or authorize accepting unrelated decisions.

## Hydrosanitary dimension placement

Follow `docs/HYDROSANITARY_DIMENSIONS.md`: first-line perpendicular clearance is
exactly 0.50 m from the identified facing end of the current 2D symbol, using its
native contour hotspot. Never use insertion origin, text bounding boxes or global
hotspot extrema. Indices are configuration-specific; verify geometry and MCP images.
The user-corrected WG is a reference, not a development test project.

## Lighting switching commands

Follow `docs/LIGHTING_COMMAND_STANDARD.md`: continuous uppercase spreadsheet-style
sequence A...Z, AA...AZ, BA... across switching groups, never restarting per zone.
This supersedes numeric-zone prefixes. All fixtures and individual control keys
of the same group share the SAME full identifier, including multi-letter values
and parallel/intermediate controls. Preserve real groups; migrate through an
explicit group map, never by simply stripping old zone prefixes. Circuit numbers
and product type IDs remain separate. The actual acendimento/command label contains ONLY letters, never a circuit,
zone or room prefix. Inspect the real drawing; changing sComando alone is not
enough when GDL still concatenates the circuit. Preserve circuit fields and fix
the representation. Use audit_lighting_commands for supplied data/text evidence;
it does not extract the drawing or apply changes. Centralized panels are project-specific.
Use independent code/command/circuit visibility controls; hiding must preserve
data. Optional circuit text is a separate annotation, never part of the command.
Verify/document real element-versus-view/MVO precedence and all eight combinations;
do not claim existing GDL supports them before inspection and live proof.
Require read-back and MCP visual QA. The current dimension planner does not
implement this recoding/audit. Do not edit client projects to register the rule.

## AVAC documentation

Follow `docs/AVAC_DOCUMENTATION_STANDARD.md` for AVAC IDs and labels: associative
type IDs, shared by identical classification/model/specification/dimensions;
intentional repeated IDs are valid and schedule quantities aggregate instances.
Room/location/installation height alone do not create a new type. Use an
automatic ID, longitudinal horizontal/vertical alignment, and an actual native
edge-midpoint hotspot (or an explicitly identified midpoint derived from native
edge corners when no midpoint hotspot exists), never the object's origin or body center. Inspect an MCP
image after editing. This is a documentation policy; do not claim unsupported
Symbol hotspot binding is implemented. Preserve client drawings unless authorized.

## Material revisions

Read `docs/DISTRIBUTION.md` before preparing a delivery. Change the single revision
in `distribution.json` when published material changes; generate names with
`tools/distribution.py`. Preserve old revisions and keep Main/test and Archicad majors
separate. Deliver verified APX and corresponding source copies to the authorized Drive
folder; never include credentials, venv or a working clone. Do not modify LAB Blocos.


## Surface rename runtime readiness

Before applying a surface rename, follow docs/SURFACE_RENAME_RUNTIME.md. A fresh
preview must include rename_contract=native-surface-state-v1, runtime_process_id
and native_state for each row. A ready preview without that provenance can come
from a stale Python runtime and must not be applied. Files updated on disk do not
prove a running MCP process reloaded them. Reconnect only in a coordinated idle
window, then discard old tokens and prepare again; never bypass schema/context/state
checks or turn a prior unknown receipt into success.
