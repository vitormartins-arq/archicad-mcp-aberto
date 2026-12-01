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
