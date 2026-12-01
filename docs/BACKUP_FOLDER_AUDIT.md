# Backup folder audit — 1 December 2026

All task disk/state backups and archived PLN revisions must use the existing
`00 - Anteriores` beside the working PLN, creating it only when missing. Never
fall back to `Anteriores`. Do not migrate or delete legacy files as part of a task.

## Proven historical incident

Local receipt `522f5caf-c8be-43d4-bf3a-d90365ada242.result.json` records
`begin_model_task`, verified, from 13 November 2026 11:57:09 to 11:57:22 (-03:00).
Both `WG Formosa_R06_backup_1550192492.pln` and
`WG Formosa_R06_backup_estado_1550192492.pln` were written under `Anteriores`.
This confirms their origin in the historical checkpoint workflow, not today's run.
The receipt does not record the executing source commit; do not invent it.

Git history shows the original literal in a288c2f, correction in 19c425b,
regression to `Anteriores` in b938ba8, and shared-constant correction in 77f4c5f.
This establishes a historical code defect but does not identify which checkout or
long-running process produced the November receipt.

## Current implementation and validation

`project_save.ARCHIVE_FOLDER` is `00 - Anteriores`; `archive_folder(source)` is
shared by revision archival and `model_tasks._checkpoint_plan` for disk/state
backups. Dispatch creates the planned directory with `exist_ok=True`; finish
verifies the task backup and saves the same working PLN. The native save command
receives an explicit destination; it does not select an archive folder. No legacy
fallback was found in the audited server, private wrapper or native save code.

Existing folder-name/revision tests remain. New checkpoint/finish regressions cover
all four combinations of existing/missing correct folder and existing/missing
legacy folder. They check both planned backup paths, verified backup location,
no directory creation during preview, preservation of unrelated archive files and
legacy files, and no creation of `Anteriores` when absent.

42 offline tests (`test_model_tasks.py`, `test_project_save.py`) and Ruff passed.
No customer PLN or legacy folder was opened, moved, deleted or saved in this audit.
No production behavior change or APX installation is required: current main and
the audited runtime already contain the fix. Tests/documentation do not require
MCP reconnection; an older running server would need reconnection to a corrected
checkout before it can inherit the existing fix.
