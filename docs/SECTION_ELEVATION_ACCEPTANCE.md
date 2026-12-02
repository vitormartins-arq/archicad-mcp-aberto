# External elevation creation and section initialization

Status on 1 December 2026: investigation only. Not implemented, live-tested,
packaged, published or installed as a correction.

## Confirmed boundaries

LAB Tools R61 packages companion R46 (29126b4). It has
RenameSectionElevationSource, which reads/renames an existing linked source
marker. It does not create an elevation or repair a marker/database/Project Map
relationship. The public Python server has create_sections and
create_interior_elevations, but no create_elevations tool.

The reported WG failure concerns CutPlane
51152854-F802-406B-8C2B-1E7DBB26EECF and Project Map item
1F837821-3117-4B3A-A283-A2B83894E00E, with an empty name and failed
ChangeWindow. This investigation made no WG model calls, changes or retries.

## Source inspection, not a proven runtime cause

The official Tapir 1.7.3 implementation in
archicad-addon/Sources/ExtendedElementCommands.cpp (CreateSectionsCommand)
reads Section defaults with GetDefaultsExt, copies the supplied name into
segment.cutPlName, sets sourceMarker, allocates main/depth coordinates and
calls CreateExt with a main marker. Therefore it is incorrect to claim that
the official implementation simply ignores the name. Its return value only
contains the created element GUID; successful creation does not by itself prove
an openable, named source database.

The local wrapper verifies CutPlane type/story and matches a SectionItem by
name. This can detect a mismatch, but is not a native readback of the complete
marker/database linkage or a test that the source window opens and rebuilds.
The SDK 30 Element_Test example Do_CreateCutPlane also initializes a reference
ID. That difference is an investigation lead, not a confirmed cause.

Primary source:
https://github.com/ENZYME-APD/tapir-archicad-automation/blob/1.7.3/archicad-addon/Sources/ExtendedElementCommands.cpp

## Required isolated acceptance

Use an explicitly authorized disposable project, not a client session or REV68.
Read the intended Section/Elevation favorite and marker library identity first.
Keep section and external elevation element types separate. A future native
implementation must expose name/reference ID, endpoints, normal, depth and
vertical/horizontal limits, and preserve favorite settings.

After guarded creation, read back the exact marker GUID, memo/coordinates,
source database and Project Map GUID/type/name/ID. Match by native linkage,
not only a display name. Open that database, rebuild it, read its contents and
capture an MCP image. Check failure rollback/Undo and save the disposable test
with a verified receipt. Do not recreate the WG marker, delete it or change
client defaults to force the test.

No disposable session was present at discovery: only Formosa, Rose, Aura Global
and REV68. The current tool catalog has no create/open-empty-project command.
Opening a new empty session is a real prerequisite for live acceptance; Save As
of a working client session is not a substitute.

Any eventual companion delivery must be integrated into a new LAB Tools suite
revision. Updating R61 cannot deliver a correction that does not exist there.


## Reported first-generation evidence from WG

The project executor reported a native Elevation created through the UI with
favorite ELEVAÇÃO TÉCNICA (NBR6492), reference ID F01 and name
FACHADA-ACESSO, Project Map GUID3FB3EB47-270D-43BC-A72E-426D3AE5959A.
Before its first UI opening, open_navigator_item failed at ChangeWindow and
get_section_cut_elements returned AddOnError. The executor opened the SAME
Project Map elevation by double-click in the UI. After generation, an MCP plan
window image showed the elevation and get_section_cut_elements returned154
section elements with parent elements and hotspots.

This is executor-reported model evidence, not independently reproduced by this
integration chat. It demonstrates that the observed failure is not specific to
a marker created by Tapir CreateSections. First-generation/initialization is a
stronger investigation lead; the exact SDK cause or supported programmatic
replacement for the UI opening has not been demonstrated. Do not recreate the
marker to hide an opening failure or claim ChangeWindow plus rebuild already
solves initial generation.

Add a fresh UI-created Elevation and a fresh API-created Elevation to disposable
acceptance. Before any UI opening, record marker/database/Project Map linkage,
name/reference ID/favorite and window/database status. Test a supported native
first-open/generate/rebuild sequence, then verify the same source GUID, nonempty
section elements, parent/hotspot mappings and an MCP image. Compare to first UI
opening on the same source as a control. Distinguish source opening from a saved
View Map clone. No SDK code, binary, installation or live test was added by this
report. Do not operate WG while its executor owns the session.


## Section-dimension verification gap

Offline audit of receiptb18aa34d-e517-430e-97d9-9bfb64641927 found two
verified rows, dimensions9881A87C-83C5-4DBF-910D-7DB0AE61CFCF and
1BE5913F-D55A-438F-B0F2-C0B0E57D42DC, targeting the same F01 source
3FB3EB47-270D-43BC-A72E-426D3AE5959A. The returned rows include reference,
direction, witnesses, favorite settings and textDifferences, but no database
identity, transaction outcome, post-restore reread or visibility proof.

In companionR46 DimensionCommands.cpp, SectionDatabase resolves the source
item.db and DatabaseSwitch changes current database to it. The destructor
attempts restoration but ignores the restoration result. Creation reads the
new dimension with AddDimension INSIDE the Undo callback. Unlike
CreateLinearDimensions, CreateSectionDimensions ignores the return value of
ACAPI_CallUndoableCommand. Consequently an in-callback read cannot certify
successful transaction completion/persistence. This is a verified code gap,
not evidence that this particular transaction actually failed or rolled back.

The Python _mismatches checks witness count/GUIDs/location.y, selected favorite
settings and textDifferences. It does not verify database identity, actual
visibility, a post-transaction reread or the cloned View Map result. Preserve
the original receipt; do not turn it into proof of final rendered annotations.

GetDimensions accepts element GUIDs and reads the current database without a
navigator switch. A failure there does not by itself establish deletion.
The existing GetSectionCutElements contextual reader can includeDimensions in
the selected source database; it returns database type/GUID and attempts to
read dimensions plus drawn extents there. It silently omits dimensions whose
AddDimension read fails, so even an empty list is not a universal deletion proof.
No contextual reread, rebuild, PDF or image was executed by this audit.

Required correction/acceptance: check native transaction return; reread created
GUIDs AFTER successful transaction in the explicit source database; expose and
verify source/database identity and restoration outcome. Reconcile the exact
same GUIDs through source-context enumeration after rebuild, then inspect source,
View Map clone and PDF/image. Keep favorite/layer/view filters and coordinate
extents separate from persistence. Do not retry creation or delete dimensions
until that reconciliation. No code fix/build/publication was made in this audit.

Receipt SHA256: 78f45f1c1568896c68490416b3a5cf16800e875f81857125bb21de4277073cce.


## Offline post-commit candidate prepared after the audit

A matching native/Python correction now exists in source. Native SDK30 Release
compilation passed; no new APX revision was distributed or installed. The creator
checks transaction return and source database identity, enumerates ownership and
rereads each dimension after commit, then explicitly reports restoration outcome.
Python requires the new proof before verified; old replies retain IDs as unverified.
Seventeen focused tests passed, including legacy/missing proof, transaction/context/
restore failure, wrong or malformed database identity and failed post-commit read.
Ruff passed. These fake-endpoint tests and native compilation are not live SDK
acceptance, and do not identify the cause of the reported WG disappearance.
No migration, repair, replay, save, installation, runtime restart or project call
was performed. Disposable rebuild/reopen/image/PDF/save/Undo acceptance remains
required before an integrated LAB Tools release. Do not apply the Python candidate
to an active client session just to change receipt wording.
