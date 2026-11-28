# Technical lessons — historical migration candidate

Prepared 2026-11-28. This is a deliberately sanitized technical digest of the historical Archicad API and MCP Community records (2026-10-05 to 2026-10-26). It is not a complete transcript or current capability matrix. Original records are retained by the maintainer in read-only historical storage; private project names, paths, identifiers, configuration and case-specific data are excluded. Current AGENTS.md, distribution contract, code and verified state take precedence. Historical test results below were not rerun during this migration. IDs belong to the original MCP Community register, not other projects. Do not renumber or reuse IDs.

## Early Archicad API research — 2026-10-05

- JSON Interface and Python wrapper are not themselves an MCP server. The wrapper does not extend native capabilities. Native add-ons fill proven gaps; use correct developer-issued MDID and SDK/toolset for each major version.
- Read selection and changing selection are distinct operations. Resolve project/instance explicitly, invalidate caches on context switches, and use SI units. Compensation is not proof of atomic undo.
- Initial read-only bridge and simulated tests preceded native writing. A four-wall square in an untitled test project was created and read back; undo and saving were not confirmed in that test. The 0.3 bridge reused HTTP connections; see LA-006.
- Earlier integration research also compared existing community MCP implementations; command count alone is not a performance benchmark. Historical feature availability and plan restrictions require contemporary verification.
- Separate historical Archicad API ID LA-001 (2026-10-26): installer replacement must identify the same MDID, preserve recoverable backups and validate Include migration; temporary tests do not establish live installation. This is a different namespace from MCP Community LA-001.

## MCP Community — lesson index

### 2026-10-11

- **LA-001:** Graphisoft's MCP availability was observed as beta/plan-limited at that date; verify current support rather than treating the historical claim as current.
- **LA-002:** Native localhost JSON server already exists; add-on commands use ExecuteAddOnCommand rather than requiring another socket.
- **LA-003:** Existing community implementations motivated a focus on safe writes, bilingual documentation and GDL tooling; historical project survey, not a current count.
- **LA-004:** Use Graphisoft-issued MDID, not sample or borrowed IDs.
- **LA-005:** Error 4001 indicates interaction/busy state, not proof of missing add-on. Never pick the first instance for writes.
- **LA-006:** Reused HTTP connection measured 216.6 ms versus 4.1 ms median in small AC29 calls on 2026-10-05; not an end-to-end benchmark.
- **LA-007:** Toolchain and git operations can fail inside shared/synced folders; use an isolated checkout.
- **LA-008:** Historical cloud session could not create the repository; do not assume this is a current connector restriction.
- **LA-009:** GetAllPropertyIds returns propertyIds, not properties. Fixtures should reflect actual response shapes; PR #1 corrected the discrepancy.
- **LA-010:** Git was unavailable on the historical workstation; a ZIP is a snapshot, not a canonical working copy.
- **LA-011:** Initial empty-project experiment linked missing floorPlanPolygons with invisible cut fills. See correction LA-015; do not generalize.
- **LA-012:** Graphic overrides may obscure diagnostic interpretation; see LA-015.
- **LA-013:** CreateWalls reports elements with elementId.guid or error per entry; use per-item receipts. Simulated tests in PR #4 were not new live tests.
- **LA-014:** Lost response does not prove a failed write; consume confirmation and record unknown outcome, never retry the entire batch blindly.
- **LA-015:** Corrects LA-011/012: visible cut fill and disabling overrides did not explain all absent polygons. Cause of remaining cases unresolved in that experiment.
- **LA-016:** Concurrent synchronization overwrote historical entries; verify remote revision and preserve concurrent changes. The 28 November GitHub storage policy supersedes writing logs to Drive.
- **LA-017:** CreateSlabs uses absolute level; details can return relative level and absolute zCoordinate, and polygonOutline closes the contour. Documentation-derived fixture.
- **LA-018:** Operation-bound confirmation token and contour comparisons allow cyclic starts/reversed orientation; 119 simulated tests and Ruff passed historically.
- **LA-019:** Ambiguous-target cases include omitted/null port, reversed ordering and busy/unavailable second instance; discovery is inventory, not target selection.
- **LA-020:** A 12-second timeout on CreateSlabs still produced an element; record unknown, never blindly retry. Longer/configurable write timeout was proposed.
- **LA-021:** Tapir GetBuildingMaterials provides cutFillIndex, cutFillPen and cutFillBackgroundPen; cutFill index is not polygon visibility.
- **LA-022:** Check native process exit status after every test/lint step; a shell can continue after failure. Detect conflict markers before push.
- **LA-023:** A live smoke test may estimate a clear location from valid bounds, but a visual check is still necessary. Missing/invalid bounds must block writes.
- **LA-024:** CreateColumns coordinates Z absolute; rectangular width/depth independent when unlinked; circular width/depth represent diameter. Verify base relative to story.
- **LA-025:** Inherited slanted/profile column settings prevent verified basic-column results; do not silently change tool defaults.
- **LA-026:** Bounding box APIs return per-GUID results or errors; historical tool accepted 1–500 GUIDs, global meters. Verify current code limits.
- **LA-027:** Live circular column returned isWidthAndHeightLinked=true even when false was supplied; floorPlanPolygons returned a four-vertex diamond plus closure.
- **LA-028:** Filter type, story/layer, then properties in bounded batches; pagination after filtering, unavailable values do not match.
- **LA-029:** DeleteElements and FilterElements(IsEditable) are Tapir commands. Recheck target and editability, reject unknown IDs/hotlinks, verify absence; native removal may affect owned subelements. Historical test-only constraint is not current authorization.
- **LA-030:** Layer/story display names are not stable identities; bind relevant indices/elevations, use null for unknown names.
- **LA-031:** CreateBeams zCoordinate absolute, detail level relative; verify section, width/height, endpoints and straight geometry. First segment alone does not certify complex beams.
- **LA-032:** Manual zones use zonesData/name/numberStr/geometry.polygonCoordinates; validate contour, story and identity. Category/stamp/base may be inherited.
- **LA-033:** GetAvailableLibraryParts lists available parts and skippedCount; GetLibraries lists libraries, not parts. Initial strict refusal of unconfirmed part names was refined in LA-034.
- **LA-034:** Partial inventory is not proof of absence. Preview unconfirmed items with explicit warning; preserve per-item error/readback. Complete inventory can reject unknown names.
- **LA-035:** A rotated axis-aligned bounding box does not predict exact arbitrary-angle geometry. Verify points/angles where available; reject unverifiable cases.
- **LA-036:** GDL parameter types, flags and locks matter; the historical scalar-only policy rejected Fixed/Hidden/HiddenFromScript/Disabled/locked parameters. Check current code for narrowly authorized exceptions. Length/Angle in meters/radians, LightSwitch On/Off.
- **LA-037:** ModifyWalls uses native fields, thickness read as begThickness, explicit height can reset relativeTopStory. Refuse incompatible geometry/structure or noneditable elements; verify result.

### 2026-10-13 to 2026-10-15

- **LA-038 (10-13):** Composite roof inherited thickness differing from requested value; verification correctly failed. Do not change defaults silently to make a test pass.
- **LA-039 (10-13):** Object creation may fail or GDL may normalize requested dimensions; successful position change does not prove dimensional success. Cause was unresolved in the historical test.
- **LA-040 (10-14):** Repository is canonical; previous local delivery layout is historical and superseded by current storage policy.
- **LA-041 (10-15):** CreateSections failed with APIERR_BADID under initial tool defaults, then succeeded after explicit operator-selected valid marker/favorite. This shows dependency on defaults, not a universal fix.
- **LA-042 (10-15):** Navigator tree can expose artificial FolderItem root; actual project/subfolder must be resolved before creation.
- **LA-043 (10-15):** Numeric properties may read back with trailing zeros; compare exact Decimal only for unambiguous numeric types, not text or values with ambiguous separators/units.

### 2026-10-26

- **LA-044:** Revision-derived material names, source commit/hash receipts, immutable deliveries; any tracked source change is subject to the current revision gate. Do not rename old binaries to simulate a new revision.
- **LA-045:** Later delivery-layout decision superseded earlier storage locations. Current AGENTS.md and distribution contract govern; independent servers are not independent native APXs.

## Historical pending-item index

These are source-record statuses, not a current task queue. Reconcile with current issues, FILA.md and ESTADO.md before executing or closing any item.

| ID | Historical issue and last recorded state |
|---|---|
| P-001 | Live Phase 0 AC29/30 validation: AC30 read-only checks recorded; full cross-version status not established. |
| P-002 | Repository identity: resolved in 2026-10-11 entry. |
| P-003 | JSON API support by edition: historical open question. |
| P-004 | Missing wall floorPlanPolygons; initial hypothesis revised by LA-015. |
| P-005 | Ambiguous target: simulated coverage delivered, live validation pending in record. |
| P-006 | Remaining missing wall polygons: cause not established after fill/override checks. |
| P-007 | Wall creation verified in test project; undo not confirmed in record. |
| P-008 | Earlier temporary wall restoration confirmed resolved in subsequent check. |
| P-009 | Slabs verified in test project; undo pending in record. |
| P-010 | Longer/configurable write timeout; check current implementation. |
| P-011 | Live material reads following PR #7. |
| P-012 | Authorized live smoke and manual undo following PR #9. |
| P-013 | Column PR #10 and live defaults/undo review. |
| P-014 | Bounding-box PR #11 and live validation. |
| P-015 | PRs #20/#21 review and authorized live testing. |
| P-016 | PRs #22–#25 review and live tests of defaults/contours/library inventory. |
| P-017 | PRs #31–#33 review and authorized live tests. |
| P-018 | Investigate GDL dimensions and composite roofs; visual approval pending in historical record. |
| P-019 | PRs #61/#62 visual inspection and untested subcases/undo. |

No product, installation or test-project state was changed by this migration. The original private records remain preserved; this public digest intentionally omits internal context and is not a byte-for-byte migration. New entries require checking the existing IDs and current evidence first.
