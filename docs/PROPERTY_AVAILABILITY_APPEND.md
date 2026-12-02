# Append classification availability to existing properties

Status: requested and SDK feasibility checked; NOT implemented, exposed, compiled,
live-tested, published or installed. No client model operations were performed.

## Verified current capability

The MCP tool catalog exposes create_properties, which refuses properties whose
name already exists in the group. Its available_for inputs apply to creation.
It is not a safe editing route for the existing property definition. The current
companion registers no command for appending property availability.

The official SDK30 ACAPinc.h declares ACAPI_Property_GetPropertyDefinition and
ACAPI_Property_ChangePropertyDefinition. The change API identifies an existing
definition by GUID. A native implementation is feasible; this is not proof that
a working MCP command is available.

## Required contract (design, not an executable tool schema)

Target an explicit project/session, existing property GUID and exact classification
system/item GUIDs. A preview must load the complete native property definition,
validate group and classification identity, display current availability and the
proposed union, and provide a one-use token bound to context and definition state.
Only add missing classification GUIDs; never replace the existing availability
list or broaden it to a whole system. Repeating an already-present item is a no-op.

Do not recreate properties, change property/group GUIDs, replace formulas/defaults,
change name/type/collection/measure/enum/editability/description, or infer missing
property GUIDs from similar names. Native apply must reread a fresh definition,
compare the expected snapshot, copy it, change only availability and pass that copy
to the official change API. Read back and compare every other field, including
formula/expression arrays and enum/default data; do not reconstruct a definition
from a reduced JSON response. Verify backup first. Undo behavior must be tested
rather than assumed for this API. A same-project save requires explicit workflow
and a verified receipt; unknown outcomes require reconciliation before retry.

## Reported WG context, not independently reread here

Existing system30268347-4BB9-42C3-B312-A3789E4F40A2 and item
2688C75E-778B-6047-BA31-579C853C3463 identify the ESTRUTURAL classification.
This is not the Wall structuralFunction field: do not change wall structure/type
or classification to work around missing property availability.

Reported propertyF942FD82-4550-4E8F-B96D-3EA9275AE62E belongs to group
5648B2AF-DEA4-4FC0-8B96-F3285F86CEDA and is notAvailable on the twelve
classified walls. This report does not identify every internal/external property
or establish a complete formula; do not invent additional property GUIDs or rules.

## Acceptance before client use

In an authorized disposable project test expression/string/enum definitions,
existing multiple classifications, an already-present classification, a stale token,
wrong project/system/item, read-only definition and transport-unknown outcome.
Prove original GUID/group/formulas/defaults/settings/availability members retained;
then inspect availability/value on representative elements and save/read back.
No disposable session is currently available. The WG project operator has started
a manual UI adjustment independently; do not race it or apply a stale preview.

Any new companion command must ship through a new LAB Tools suite revision,
not an APX installed separately. Python docs/tests alone are not native acceptance.
