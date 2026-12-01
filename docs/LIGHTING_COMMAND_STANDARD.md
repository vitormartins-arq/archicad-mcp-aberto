# LAB lighting switching commands

## Current rule — continuous uppercase alphabetic sequence

Vitor changed the rule on 1 December 2026: use `A, B, C, ... Z, AA, AB, AC,
... AZ, BA, ...`, like spreadsheet columns. This **supersedes** the earlier
numeric-zone-plus-letter convention and restarting letters by zone. Do not apply
that earlier convention to new work or strip its prefixes without a group map.

This is the documentation and agent-instruction standard. The read-only
`audit_lighting_commands` validates supplied group/key/text evidence. Automatic
model recoding and native rendered-text extraction are not implemented. No model application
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

## Independent data and visibility controls

Use self-explanatory UI captions for three independent meanings (these are the
desired captions, not invented mappings to existing GDL parameters):

| UI meaning | Example | Meaning |
| --- | --- | --- |
| Código da luminária (tipo/modelo) | L03 | Product/type identifier |
| Comando / interruptor (acendimento) | AA | Continuous alphabetic switching group |
| Circuito / disjuntor (alimentação) | 10 | Independent electrical supply information |

Provide independent show/hide controls for each. Hiding any label must NOT clear
or rewrite its underlying data, groups or relationships. The default switching
label is alphabetic only. Circuit text may optionally be shown when requested,
as a **separate annotation**, never concatenated as 9-L pretending to be the
command. Do not invent a new default for product-code visibility: preserve the
existing approved choice until the library contract specifies it.

The same alphabetic command is used on the luminaires, local keys,
parallel/intermediate controls and any project-specific centralized panel.

### View/MVO versus element precedence

The library must document its actual mode/override contract. Desired behavior:
in element-controlled mode, resolve each of the three visibility choices from
the element; in view/MVO-controlled mode, resolve them from the active view/MVO
settings. An element override only takes precedence when an explicit supported
override is enabled and documented. Do not assume a hidden element text can be
made visible by any unrelated toggle or that all three flags share one control.

Inspect real parameters, including any iTextosPorVista mode, before mapping enum
values or asserting which control currently wins. The exact precedence of the
existing GDL versions is not proved by this document. Switching views/modes must
change presentation only, preserve data and restore the user's original context.

### Required GDL acceptance matrix (not yet run here)

Test all eight independent element visibility combinations, then repeat under
each supported view/MVO mode and explicit override, reading actual control values:

| Show code | Show command | Show circuit | Expected separate visible fields |
| --- | --- | --- | --- |
| off | off | off | none |
| off | off | on | circuit only |
| off | on | off | alphabetic command only |
| off | on | on | command and separate circuit |
| on | off | off | product code only |
| on | off | on | product code and separate circuit |
| on | on | off | product code and command |
| on | on | on | three separate fields |

For every case verify unchanged data/relationships before and after, actual drawn
texts by MCP image, multi-letter AA, centralized/local/parallel/intermediate
correspondence, and view switching/save-reopen behavior. Existing supplied-record
auditing checks command/code evidence only; it does not implement GDL visibility,
resolve MVO precedence or certify this eight-case matrix. In particular, a missing
drawn_text remains needs_review: it cannot infer intentionally hidden versus
uninspected text from the current input schema.

### Reported Formosa state, not a fresh inspection

The project chat reports the Formosa data saved and verified: 347 luminaires,
44 groups A through AR, matching 44 panel slots, preserved circuits and no orphan
or duplicate group mappings. Its remaining issue is the 0.8.25 presentation
concatenating circuit/command (for example 9-J). Do not describe that as incorrect
IDs or renumber the approved groups again. This is a project-chat handoff,
not independent model verification by this development task. GDL/UI correction
belongs to the Blocos LAB chat, coordinated with Template and integrated delivery.
Do not claim the GDL is ready before actual rendering/combination tests.

## Stored fields versus rendered labels

A correct command field does not prove an unambiguous rendered label. The WG
chat reported LAB Luminotécnico 0.8.25 concatenating circuit, a hyphen and
`sComando`. Under the current rule, circuit 10 with command AA could therefore
draw 10-AA: that is **non-conforming visual command text**, even when the
stored command is correctly AA. Only alphabetic AA may appear as the command.

Keep both fields intact. Never clear/replace the circuit to fix display formatting.
Inspect the actual block/label and an MCP image; change representation only
through supported authorized parameters or a coordinated GDL revision. The actual acendimento label must contain **only uppercase alphabetic command
text**, never numeric circuit/zone/room prefixes such as 01-A, 01A or 10-AA.
Any circuit annotation is separate information, outside the command label. Do not claim all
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
mapping. Automatic model recoding and live model validation are not delivered here.
No native APX/LAB Tools update is needed for this policy; reconnect Python MCP
to load new agent instructions without restarting existing sessions mid-task.


## Supplied-evidence auditor (implemented, offline tested)

`audit_lighting_commands(records, group_order=None, complete_scope=False)` is a
read-only MCP tool. Each record identifies `element_guid`, `group_id`, `role`
(`fixture`, `control` or `panel_slot`), `command`, optional `key_id` for individual
keys, actual `drawn_text`, and separate optional `circuit`/`product_id`.

Use actual read-back and MCP image evidence. `drawn_text` is the specific command
text, not an entire sheet or a product/circuit annotation. The tool does not extract
or OCR that text and cannot prove that caller-supplied evidence matches the model.
It rejects numeric/non-uppercase command or drawn text, mismatched fixture/key
codes, independent groups sharing a code and sequence errors in the supplied
agreed `group_order`. Parallel/intermediate repetitions and distinct product types
inside one real group are valid. Complete-scope orphan groups fail.

Missing drawn text/order/completeness returns `needs_review`, not visual approval.
`conforms_supplied_records` refers only to the inputs: it is not certification of
the project or its rendered plan. No writes/GDL/library reload happen. Existing
dimension planners have not been turned into recoders by this addition. Reconnect
Python MCP to discover the tool; do not restart active editing sessions mid-task.
