# LAB AVAC plan annotation standard

Approved by Vitor on 26 November 2026. Apply this rule to future AVAC documentation;
do not change existing client drawings merely because this document was updated.

- Use the automatic, associative equipment ID label. Preserve its native owner.
- Keep the label parallel to the equipment/symbol's longitudinal axis: horizontal
  for a horizontal axis and vertical for a vertical axis. Read the actual placed
  symbol and inspect the image; do not infer this axis from an arbitrary A/B name
  or assume the insertion angle alone determines the visible longitudinal axis.
- Place the text at the **native midpoint hotspot of an edge** of that symbol.
  Read `list_element_hotspots` first. Do not substitute the body center, object
  origin, nearest arbitrary point, bounding-box center or a computed edge midpoint
  that is not an actual native hotspot. If the hotspot is ambiguous or absent,
  stop that placement and report the missing supported anchor.
- For stacked units, use opposite edges to separate the IDs, preserving the same
  longitudinal alignment and the chosen edge midpoint anchors.
- IDs contain only the classification prefix and number, such as `SP01`, `CA01`,
  `CD01` and `PA01`. Do not append room names or other suffixes. Determine the
  prefix from the actual equipment classification; do not guess from appearance.
- After any orientation/position change, reread the native label, owner and
  coordinates and inspect an MCP image for alignment, readable text, edge anchor,
  overlaps and the correct ID. A successful write or an element count is not QA.

## Current capability boundary

`modify_labels` exposes Symbol `text_way` (Parallel, Horizontal, Vertical, General)
and `always_readable`, with read-back. It does not expose a native owner-hotspot
anchor setter. `move_elements` has been tested on an associated Text label using
native coordinates and owner/style preservation, but that test does **not** prove
Symbol edge-hotspot anchoring or persistent following of a moved equipment edge.
Attached `create_labels` can have its requested position recomputed by Archicad.

Consequently, this version records the placement **policy**, not a certified
automatic Symbol-label anchoring implementation. Do not claim semantic hotspot
binding from a translated coordinate alone. A supported placement tool must use
explicit owner/label/hotspot identities, preview/token, editability and backup
guards, preserve Symbol content/style, and verify the effective text anchor and
orientation after rebuild. Validate equipment movement/rotation, stacked units,
Undo and persistence in a disposable project before certifying it.
