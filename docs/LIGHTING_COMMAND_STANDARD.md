# LAB lighting switching commands

## Current rule — continuous uppercase alphabetic sequence

Vitor changed the rule on 1 December 2026: use `A, B, C, ... Z, AA, AB, AC,
... AZ, BA, ...`, like spreadsheet columns. This **supersedes** the earlier
numeric-zone-plus-letter convention and restarting letters by zone. Do not apply
that earlier convention to new work or strip its prefixes without a group map.

This is the documentation and agent-instruction standard. Automatic recoding and
fixture-to-key auditing are not implemented by this change. No model application
is implied by receiving or publishing the rule.

## Codes and their meanings

- Assign one continuous uppercase alphabetic sequence to the actual switching
  groups across zones. Do not restart letters per zone or add a numeric zone prefix.
- The sequence extends beyond Z: group 26 is Z, 27 is AA, 28 is AB, 52 is AZ,
  53 is BA and 703 is AAA. There is no zero/empty-letter code.
- Every luminaire and every individual control key for the SAME switching group
  uses the SAME complete identifier, including multi-letter identifiers such as
  AA. Fixture/product type and room membership alone do not create a new group.
- Parallel/intermediate controls repeat that group's complete identifier. Several
  fixtures/keys sharing a code is intentional; independent groups sharing a code
  is a conflict.
- Circuit number, switching command and product TYPE ID are separate concepts.
  Preserve circuit fields; do not renumber circuits as switching commands or infer
  electrical sizing from alphabetic labels.
- Use the real existing groups and a stable, reviewed project/room circulation
  order. Preserve group membership and other approved work; do not renumber
  blindly or split a group merely because it spans rooms.
- Show a legend explaining that the alphabetic identifier is the switching group
  and that any circuit information is separate. Zones remain useful spatial
  context, but are no longer part of the switching identifier.

## Transition from older labels

Build an explicit old-group identity to new-code map before applying. Two former
zone-prefixed groups, for example 01-A and 02-A, must not both become A merely
by removing prefixes. If they are different real groups, allocate different
identifiers in the continuous sequence. Conversely, one real group spanning
rooms must retain one identifier on all fixtures and corresponding keys.

Read the true group relationships, fixture and key parameters, actual GUIDs and
existing circuits; do not infer correspondence from neighboring text or an
unapproved template example. Ambiguous groups/assemblies require resolution
before writing. Retain a traceable mapping and preserve unrelated parameters.

## Centralized control is project-specific

A centralized panel, as used in Formosa, is an explicit project choice, not the
default for every project. Its slots use the same complete continuous group
identifiers as their fixtures/keys. Zone names may provide useful context but
must not reintroduce zone-prefixed commands. Do not create local switches or
centralized panels merely to register this rule.

Inspect visible position counts as well as stored slots: populated hidden slots
are not visible documentation. Verify every intended switching group/slot
correspondence and rendered result, respecting the panel's actual capacity and
configuration. Do not assume every control assembly is one key per group.

## Stored fields versus rendered labels

A correct command field does not prove an unambiguous rendered label. The WG
chat reported LAB Luminotécnico 0.8.25 concatenating circuit, a hyphen and
`sComando`. Under the current rule, circuit 10 with command AA could therefore
draw 10-AA: that combined text is not the command's stored identifier.

Keep both fields intact. Never clear/replace the circuit to fix display formatting.
Inspect the actual block/label and an MCP image; change representation only
through supported authorized parameters or a coordinated GDL revision. Clearly
identify circuit and command separately when both are drawn. Do not claim all
block versions render identically or that this documentation changes GDL.

## Required validation

Check both directions: every fixture group has its intended control key/panel
entry, every key has its target, no independent groups share one identifier, and
no real group is split by zone/product type. Repeated parallel/intermediate
controls are intentional. Validate uppercase sequence boundaries Z→AA and AZ→BA,
multi-letter keys, former per-zone repeated letters, groups spanning rooms,
mixed fixture types, orphan keys/fixtures and unchanged circuits/product IDs.

Use existing preview/token, verified backup and guarded editing for authorized
application. Read back all affected fields and relationships and inspect MCP
images of fixtures, keys, legend and panel visibility. API success/counts alone
do not certify the documentation. Do not modify WG, Rose or REV68 just to
register this rule; each project's authorized application remains coordinated.

## Current implementation assessment

The inspected LAB runtime `lighting_dimensions.py`/`lighting_plan.py` reads
`sComando` and groups dimension proposals by room name and existing command
string. It plans dimensions, not switching identifiers. It does not implement
continuous alphabetic allocation, migration of former per-zone codes, grouping
across room boundaries, or fixture-to-individual-key/panel audits.

A future read-only auditor/recoder needs actual group identities, fixture GUIDs,
control/key GUID/parameter mappings, the agreed sequence order and the old→new
mapping. Neither that algorithm nor live model validation is delivered here.
No native APX/LAB Tools update is needed for this policy; reconnect Python MCP
to load new agent instructions without restarting existing sessions mid-task.
