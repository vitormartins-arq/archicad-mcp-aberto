# LAB lighting switching commands

Approved by Vitor on 1 December 2026. This is the documentation and agent
instruction standard. It is not an implemented automatic recoding/auditing tool.

## Codes and their meanings

Keep three independent concepts: lighting switching command, product TYPE ID,
and electrical circuit number. Never use one as a substitute for another or
derive electrical sizing from the command label.

- A fixture command uses a two-digit numeric zone and an uppercase group letter,
  separated by a hyphen: `01-A`, `01-B`, `02-A`.
- Restart group letters in each zone. Every fixture that switches on together
  shares the complete code, regardless of fixture/product type. Different
  fixture types may therefore share `01-A`; identical product types may belong
  to different switching groups. Preserve existing valid group relationships.
- A local switch/power-point object's **individual key** shows only `A`, `B`,
  `C`, etc. Do not place the zone prefix or circuit number on that key.
- The key's zone must remain unambiguous from its associated room/assembly and
  clearly identified zone boundaries/names on the plan. Keep zone context in
  the data/relationship even when the visible key contains only its letter.
- Parallel/intermediate controls of the same group repeat the same letter and
  zone correspondence. Do not give each control a new group merely because
  there are several physical switches.
- The legend explains that `01` is the zone and `A` is the switching command.
  The circuit number is separate; this convention is not electrical design.
- Order letters by the organization/circulation of the actual room, respecting
  valid existing commands. Never renumber blindly. More than 26 groups needs
  an explicit project decision; no unapproved extension is defined here.

## Centralized control is project-specific

A centralized control panel, as used in the Formosa gym, is an explicit project
choice, not the universal default. Such a panel must retain enough zone context
to distinguish `01-A` from `02-A`; showing several unexplained `A` labels is
ambiguous. This does not change the local-key convention or authorize replacing
ordinary switches with a centralized panel in other projects.

## Stored fields versus rendered labels

A correct stored command does not prove that its rendered label is unambiguous.
The WG project chat reported that LAB Luminotécnico 0.8.25 concatenates circuit,
`-`, and `sComando`: circuit `10` with command `13-A` can draw `10-13-A`.
This is a version-specific reported rendering example, not a new three-part
switching-code standard or proof of every block version's behavior.

Keep the circuit field and zone/group command separate and intact. Never erase,
replace or reinterpret the circuit as the zone to fix that display. Inspect the
actual block/label formatting and an MCP image; change the representation only
through supported, authorized parameters or a coordinated GDL revision. A
formatting fix must preserve the electrical data and the switching relationship.
Explicitly identify the circuit and command in the legend if both are displayed.

For project-specific centralized panels, inspect the number of visible positions
as well as all stored slots: populated hidden slots are not visible documentation.
Read back the complete zone/group code and real zone name in the panel context,
verify a one-to-one mapping of switching groups to their intended panel slots,
and inspect the rendered result. Do not change a panel's position count without
checking its actual capacity/configuration. This does not mandate centralized
panels or local-switch creation in other projects.

## Required workflow and acceptance

Read the actual zones, existing groups, fixture commands and individual key
parameters before proposing any changes. Use their real GUIDs/parameters; do not
invent a GDL parameter or infer correspondence from nearby labels alone. Ambiguous
or overlapping zones and shared assemblies require explicit resolution.

For each zone/group, establish fixture GUIDs and corresponding local keys or
panel entries. Check both directions: no orphan fixture group, no key with no
target, no reused complete code for independent groups, no group split caused
by product type, and no ambiguous letter without zone context. Multiple controls
of one group are intentional repetitions, not duplicate errors. Manual user
groups are evidence and must not be dissolved/renumbered indiscriminately.

Use the existing preview/token, backup and guarded editing flow for authorized
application. Read all affected parameters/relationships back and inspect MCP
images of zone boundaries, legend, fixtures, keys and panel context for visible
consistency. Counts or successful API writes alone do not certify the plan.
Do not change WG/Rose or any client project merely to register this standard.

## Current implementation assessment

Inspected `archicad_mcp_lab/lighting_dimensions.py` and `lighting_plan.py` in the
existing LAB runtime. They read `sComando` and group dimension proposals by room
name plus the existing command string. They plan dimensions, not switching IDs.
They do not enforce the `NN-A` format, numeric zone identity, restart/order of
letters, fixture-to-individual-key correspondence or a centralized-panel audit.
Room polygon membership used for dimensioning is not proof of an unambiguous
switching-zone relationship. Do not present these tools as implementing this
approved recoding standard.

A future read-only auditor should accept actual zone GUID/code, switching-group
identity, fixture GUIDs and control/key GUID/parameter mappings, and report the
checks above before any proposed edits. Required regression cases: two zones
each with `A`, mixed fixture types in one group, repeated parallel/intermediate
keys, valid existing commands, ambiguous/overlapping zone context, orphan keys
and fixtures, separate circuit/product IDs, and an explicit centralized panel.
That auditor/recoder is **not implemented or live-tested by this documentation
change**. No native APX/LAB Tools update is needed for documentation; reconnect
Python MCP to load the new agent instructions.
