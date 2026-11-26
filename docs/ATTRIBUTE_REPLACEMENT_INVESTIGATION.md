# Attribute replacement: capability and safety investigation

26 November 2026. Status: **implementation and live acceptance pending**.
No delete or replacement tool has been exposed by this investigation.

## Evidence

- Archicad 30 SDK `ACAPinc.h`, `ACAPI_Attribute_Delete`: deleting an attribute
  does not update the element database; elements continue to reference missing
  attributes. It is not equivalent to the UI's Delete and Replace operation.
- `ACAPI_Notification_CatchAttributeReplacement` and
  `API_AttributeReplaceIndexTable` report replacements performed elsewhere;
  they are not an executable global replacement API.
- Real read-only query in the disposable untitled project, Archicad 30 build
  3001 BRA / Tapir 1.7.3: `IsAddOnCommandAvailable` for
  `TapirCommand.DeleteAndReplaceAttributes` returned `available:false`.
- Tapir source at commit 53649759ed8cedf5fdf18fad158eb39d00d67b1e contains its
  own reference scanner and `DeleteAndReplaceAttributes` implementation. This
  source is not evidence that the installed binary provides that command.
- That source explicitly excludes numeric attribute indices embedded in GDL
  scripts and some curtain-wall default/favorite frame and panel classes.
  On incomplete migration it may retain a copy under a new attribute GUID.
  Such warnings cannot be treated as verified deletion/replacement success.

SDK documentation:
https://graphisoft.github.io/archicad-api-devkit/group___attribute.html
https://graphisoft.github.io/archicad-api-devkit/group___notification.html

## Required contract

Initially support only explicit same-type Line and Fill GUID maps. Do not infer
equivalence from names or partially serialized geometry. Reject missing sources
or destinations, repeated sources, self-replacement, chains/cycles and protected
attributes. Preserve the chosen destination's GUID and full definition.

Before presenting an applicable token, inventory and snapshot references in all
supported databases, element fields/memos/GDL parameters, dependent attributes
(including building materials, composites and profiles), tool defaults,
favorites and graphic override rules. Native scanning must disclose unsupported
references, failures, unreserved/locked/hotlinked targets and incomplete scans.
Any unknown coverage blocks application; a callback or an empty partial search
is not proof of absence. Do not silently change locked/hidden layer preferences.

Application requires the explicit target/session, verified backup under the
project policy, a fresh single-use preview token and a native recoverable
transaction. Validate the complete map before any mutation. Afterward, reread
all audited references, source absence, destination identity and definitions.
Retained copies, warnings, changed counts or unreadable scopes mean unverified
or blocked, not success. Never use raw Delete as a fallback.

Prove this first in a disposable fixture with actual references in each scope,
including symbol-fill geometry, tool defaults and favorites. Check Undo and
save/reopen behavior. Do not use Template REV68 as a concurrent test fixture.

## Template audit supplied by its owning chat

The requested Line mapping is source B7892426-AB27-4D54-AB01-E99EA8DF5E5A
(historical index 25) to E9AC279D-EDF4-46E4-ABBD-983F34606B11 (index 4).
These identifiers are supplied context, not independently checked here.
Twelve Fill groups with equal returned fields are candidates for inspection,
not approved equivalences. Empty/Solid fills and semantically distinct material
fills require particular care. No Template read, modification or save occurred.
