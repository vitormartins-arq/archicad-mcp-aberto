# LAB hydrosanitary dimension placement

## Approved reference (1 December 2026)

Vitor manually corrected WG Formosa. Preserve that project as the reference:
do not move, recreate or save its dimensions while developing this policy.
The observations below were supplied by the project chat after MCP inspection;
they are not a new live test performed by this development chat.

Place the first dimension line exactly **0.50 m perpendicular to the native
hotspot at the end of the 2D symbol facing that line**. Identify the semantic
symbol contour/end for its current configuration, scale, reflection and rotation.
Do not substitute the physical insertion point, body center, a bounding box that
includes text, or the indiscriminate extremum of all hotspots in a group.
For a chain, identify the facing symbol-contour references before coordinating
its line; do not claim all differently projecting symbols are exactly 0.50 m away.

The contour hotspot positions the line. Do not silently change the physical
dimension witness to that contour: measured plumbing locations and the line's
graphical clearance are separate responsibilities.

## Observed fixtures (library 1.2.21)

| Configuration | Object GUID | Physical origin XY | Facing contour XY | Observed hotspot | Dimension GUID / line Y |
|---|---|---|---|---|---|
| AF alone | 1BE7B3BA-F5F5-452B-B59B-33E7BF2E20E6 | 65.850611483, 14.746375087 | 65.850611543, 14.446375087 | 8 | 6FE51869-FCB2-4C87-8ED1-D643C84DA195 / 13.946375087 |
| AF + RAF | A40BE9BA-CC0A-422D-9C69-97470CBC3A08 | 67.350611487, 14.726375087 | 67.350611603, 14.146375087 | 3/4/8 coincide | 2701D3AA-D4E5-4EE2-A141-C22525E4F717 / 13.646375087 |

Both have downward-facing normal `(0,-1)`. The signed perpendicular clearance
`dot(line_point - contour_point, outward_unit_normal)` is 0.500000000 m in each.
The line Y values differ by 0.30 m because the symbols have different extents.
The indices are observations, **not universal rules** for other configurations.
Coincident hotspots do not prove that an arbitrary one is the semantic contour.

The drawn horizontal 0.50 dimension segments are measured locations, not proof
of the perpendicular line clearance. A second parallel line has its own spacing
from the first: never report 0.70 m as a verified 0.50 m contour clearance.

## Planner/auditor acceptance contract

Before automation, study the complete user-corrected pattern, not just these two
fixtures. Record the source Object GUID, chosen native hotspot ID/inIndex and XY,
why it represents the facing contour, line direction/normal and side. Read the
actual line and current hotspot back and verify perpendicular clearance and an
MCP image. Counts, positive segments, `static=false` and a successful API response
are insufficient to certify the drawing.

Required future cases: AF alone, AF+RAF, mirrored symbols, rotated symbols, changed
story/elevation, shifted labels/text, differing 2D scales and configurations.
Re-resolve the semantic contour in each case; do not reuse a hotspot ordinal or
calculate a global min/max over physical, symbolic and text hotspots. Refuse to
certify placement when the contour cannot be identified reliably.

Status: documented policy and fixtures only. No hydrosanitary planner/auditor
algorithm has been implemented or live-validated by this change. No customer
model was queried, changed or saved here.
