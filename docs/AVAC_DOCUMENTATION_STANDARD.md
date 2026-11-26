# LAB AVAC plan annotation standard

Approved by Vitor on 26 November 2026. Apply this rule to future AVAC documentation;
do not change existing client drawings merely because this document was updated.

- Use the automatic, associative equipment ID label. Preserve its native owner.
- Keep the label parallel to the equipment/symbol's longitudinal axis: horizontal
  for a horizontal axis and vertical for a vertical axis. Read the actual placed
  symbol and inspect the image; do not infer this axis from an arbitrary A/B name
  or assume the insertion angle alone determines the visible longitudinal axis.
- Place the text at the **midpoint of an edge** of that symbol. Prefer an existing
  native midpoint hotspot when available.
  Read `list_element_hotspots` first. Do not substitute the body center, object
  origin, nearest arbitrary point or bounding-box center. If no native midpoint
  hotspot exists, the exact midpoint of two confirmed native corner hotspots of
  the same edge may be used. Record the two corner identities and coordinates
  and mark the target as a **derived edge midpoint**, not a native hotspot.
  If the edge or its endpoints are ambiguous, stop that placement.
- For stacked units, use opposite edges to separate the IDs, preserving the same
  longitudinal alignment and the chosen edge midpoint anchors.
- Keep the text **outside the equipment outline**. If it enters the equipment,
  rotate the label around its selected edge-midpoint anchor, preserving that
  point, readable text and longitudinal horizontal/vertical alignment. Do not
  move the equipment to repair its label. Preserve manually approved examples.
- IDs contain only the classification prefix and number, such as `SP01`, `CA01`,
  `CD01` and `PA01`. Do not append room names or other suffixes. Determine the
  prefix from the actual equipment classification; do not guess from appearance.
- The ID identifies an **equipment type, not a unique instance**. Equal
  classification, model, specification and dimensions share the same repeated
  ID. Advance the number only for a genuinely different type. Room, location and
  installation height do not create a new type by themselves. Intentional repeated
  type IDs are valid; schedules aggregate their quantities rather than renumbering
  each instance. If specification data is incomplete, retain that uncertainty;
  never present a capacity copied from a favorite as validated sizing.
- After any orientation/position change, reread the native label, owner and
  coordinates and inspect an MCP image for alignment, readable text, edge anchor,
  overlaps and the correct ID. A successful write or an element count is not QA.

## Current capability boundary

The owning WG chat supplied this typology grouping for its 42 units: SP01 (5,
81.5 x 23 x 29.5 cm), SP02 (4, 140 x 32 x 40 cm), CA01 (10, 84 x 84 x 28 cm),
CD01 (10, 80 x 33 x 68 cm), PA01 (13, panel 41 x 21 x 13 cm). These are project
observations, not universal product specifications or fixed numbering rules.
Capacities remain to be determined; this grouping does not validate HVAC sizing.

Production observations supplied by the WG chat (not independently inspected here):
Split hotspot 1 is a rear-edge midpoint; PA diffuser hotspot 6 is a long-edge
midpoint; condenser hotspot 1 is a front-edge midpoint. The cassette exposes
center/corner hotspots, so its target was derived from corners 2/3. For stacked
condensers, the opposite-edge target was derived from corners 5/6. These indices
are library/configuration-specific examples, never universal hardcoded rules.
The owning chat reports all 42 Symbol orientations independently reread correctly,
and an MCP image confirmed vertical condenser IDs on opposite edges without
overlap. These are production observations from that chat, not tests run here.
The user's requirement is the visual placement pattern and an associative owner;
persistent binding to a particular hotspot is not an additional user requirement.

The owning chat also reports CA07 as Vitor's manually approved outside-text
example and CA08 matched by a pi rotation plus Symbol `text_way: General`, with
image verification. This is an observed operation for that symbol, not a universal
recipe. A Label's begin-to-end guide direction is **not necessarily its rendered
Symbol text angle**: a guide near 35.264 degrees was observed with vertical text
at 90 degrees. Read a native rendered-angle field when supported and always
inspect an MCP image; guide-coordinate read-back alone is not visual certification.

`modify_labels` exposes Symbol `text_way` (Parallel, Horizontal, Vertical, General)
and `always_readable`, with read-back. It does not expose a native owner-hotspot
anchor setter. `move_elements` has been tested on an associated Text label using
native coordinates and owner/style preservation, but that test does **not** prove
Symbol edge-hotspot anchoring or persistent following of a moved equipment edge.
Attached `create_labels` can have its requested position recomputed by Archicad.

Consequently, this version records the placement **policy**. Point placement by
translation with preserved owner can satisfy the visual rule; absence of a native
edge-midpoint hotspot does not prohibit using the explicitly derived midpoint.
Do not claim semantic hotspot binding from a translated coordinate alone. A
future persistent-hotspot implementation must use
explicit owner/label/hotspot identities, preview/token, editability and backup
guards, preserve Symbol content/style, and verify the effective text anchor and
orientation after rebuild. Validate equipment movement/rotation, stacked units,
Undo and persistence in a disposable project before certifying it.
