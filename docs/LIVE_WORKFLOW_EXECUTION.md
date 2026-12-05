# Live workflow execution

Use this protocol for coordinated Archicad work that repeats a workflow across rooms,
views, drawings, or layouts. Keep one executor per live PLN and delegate independent
read-only checks with explicit project and file scope.

The server exports the core rules in its MCP initialization instructions. These rules guide the
executor. They do not implement a shared timer, retry ledger, or publication lock across clients.

## Readiness

| Gate | Evidence required |
| --- | --- |
| Target | Confirm the port, project identity, active view/database and executor. Reconfirm before the next write if any of those changes. |
| Reference | Inspect a real template view and its placed drawing. Record the actual favorite, ID rule, reference points, annotation positions and layout frame. Use an approved example when the template has alternatives. |
| Capability | For each essential step, identify a verified MCP command or a usable native fallback. Exercise any unproven or crash-prone path in a disposable PLN first. |
| Recovery | Verify the authorized backup and identify the last accepted checkpoint. Make the save and publication scope explicit. |

Use only GUIDs read or selected in the confirmed project and database. Record their source.
Reserve the last 20% of the time budget for view and layout checks and the authorized save.

## Pilot before repetition

1. Inspect one representative room and record its source viewpoints, floor and ceiling references,
   saved views, and target layout.
2. Apply the changes in that room. Read back the settings and annotation witnesses from the
   intended database. For model or documentation writes, verify again after commit.
3. Inspect an image of each affected saved view and inspect the **placed drawings on the layout**
   separately. Verify viewport identity, IDs, scale, frame size and position; check that annotations
   are inside or outside the drawing as specified in the template. A view image cannot verify a frame on paper.
4. Save within the authorized scope and record the save receipt. Repeat by room only after the pilot
   passes these checks. Use native hydraulic axis witnesses, or evidence that the selected point is
   the actual axis. A geometry extremum alone does not identify it.

## Failure and time budget

- Allow one attempt and at most one corrective attempt supported by new evidence for the same
  failure. After a timeout or an unknown result, reconcile against the original target and receipt
  before considering another write. Never retry a write with unknown effects. Switching between
  MCP and the native interface does not reset the attempt count for the same failure.
- If the corrective attempt fails, use the proven fallback or switch to independent work. Record
  the operation, item index, stage, original error, observed state and next verification. Identify
  actual evidence of a busy instance before labeling the failure as busy.
- Set an elapsed-time budget and a pilot checkpoint before starting. At checkpoints record elapsed
  time, rooms accepted, rooms partially saved, remaining work and any regression. Recheck earlier
  drawings when a view or drawing refresh can affect their frames or links.
- If a capture surface renders blank, use a verified capture or native inspection with known
  targets. Do not infer click coordinates from a blank canvas. Prefer a single PNG artifact with a
  stable path for review. Keep layout QA pending if there is no reliable layout evidence.
- If a drawing or layout regresses, restore its last verified state where authorized and feasible.
  Otherwise record it as invalid with a reversible checkpoint. Do not publish a partial save or a
  layout that failed its checks.
