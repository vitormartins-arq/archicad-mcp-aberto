# Surface rename runtime contract

## Observed failure and evidence (1 December 2026)

A saved-project batch of eight surface renames returned a JSON-schema `required`
error at root `#` on the first apply. The receipt keeps its `unknown` / `needs_review`
status; seven undispatched rows remain ready. The project owner reported an official
read-back showing all eight original GUIDs/names unchanged. This investigation made
no Archicad calls and did not retry, save, rename or reconnect anything.

The actual receipt has no `native_state` on its rows. `_journal` writes the entire
receipt without removing that field. This matches the old helper implementation,
which sent only `attributeType` and `renames`. R45/R46 requires `dryRun` at the root;
apply additionally requires native `expectedContext` and per-row `expectedState`.
The current helper already supplies those fields, introduced by bb9d053 at 14:10 BRT.
Multiple configured Python runtimes remain alive, including processes started at
12:59 BRT. These facts identify execution of an older implementation; they do not
identify one specific PID/transport as the caller. Updating files on disk or restarting
Archicad alone does not reload an already imported Python module.

## Bench checks

`tests/fixtures/rename_attributes_r46_input_schema.json` copies the input contract
from the native R46 source (29126b4), not from the Python fake. A regression reproduces
exactly the missing `dryRun` required-field error at the schema root using the legacy
payload. The current preview/apply payloads pass that schema. The fake now checks
the schema, expected context and native snapshot before simulating a rename.

45 focused tests passed. Ruff passed on the modified helper/test. This is offline
contract validation, not a live test of SDK attribute modification. No native/APX or
LAB Tools revision is required for this Python/runtime mismatch. The separate dirty
MEP/hotlink/server/write files were preserved and are outside this change.

## Recovery, without bypassing the command

1. Coordinate an idle MCP window with every model operator. Reconnect only the MCP
   connection configured for the intended editable checkout. Do not kill arbitrary
   Python processes, restart Archicad, run uv sync during writes, use generic HTTP,
   raw rename commands or Computer Use to force the operation.
2. Prepare a fresh rename preview after reconnection. New previews expose
   `rename_contract = native-surface-state-v1` and `runtime_process_id`.
   Require that marker and a valid `native_state` on every row. A ready preview
   without those fields is not evidence that the corrected helper is loaded.
3. Discard all previous confirmation tokens. Confirm the intended project/session,
   explicit port, GUIDs, names, indices, native context/state and backup plan again.
   No earlier unknown receipt is converted retroactively into success.
4. Native SDK mutation/read-back still needs coordinated acceptance in a disposable
   project before repeating the client write. Preserve the existing backup and the
   owner-provided reconciliation. Do not apply the client rename from this diagnosis.

The tool catalog used for this investigation exposes no MCP reconnection action.
Reconnection must be performed through the configured MCP host when operators are idle.
