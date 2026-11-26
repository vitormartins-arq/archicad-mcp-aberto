# Ventilation creation investigation — 26 November 2026

Status: **not accepted for client projects**. The Python candidate fails closed in
saved projects and when the native readers needed for verification are missing.
It must not replace a ventilation system with ordinary objects or isolated grilles.

## Real disposable-project findings

Archicad 30 build 3001 BRA, Tapir 1.7.3, untitled project on explicit port 19725.
No client project or installed APX was changed.

- `CreateObjects` failed for both Duct Straight and Tubular In-line Fan, with
  APIERR_BADPARS (-2130313112). Receipt: 913a6711-9f8e-4f5d-922f-aad289f6bffd.
- Native commands `CreateMEPElements`, `CreateMEPRoutingElements` and
  `ConnectMEPElements` are registered, as checked with IsAddOnCommandAvailable.
- `GetMEPToolDefaults` and `GetMEPElementDetails` are **not** registered.
- The explicit Equipment request failed JSON schema validation on
  `#/elementsData/0/libraryPartId`; receipt f49f1692-4db8-433c-8b7c-1e2d12c486ce.
- The explicit rectangular ventilation route failed schema validation on
  `#/routingElementsData/0/floorIndex`; receipt 9ae17b4d-8211-412b-b786-7e10e3c56700.
- MEP inventory remained empty after the equipment attempt. No fan/duct connection
  has been demonstrated. A registered command does not imply the newer schema.

These calls used a genuine MCP ClientSession, preview/apply tokens and receipts.
The installed schema differs from the source investigated at Tapir commit
53649759ed8cedf5fdf18fad158eb39d00d67b1e. Do not silently remove the explicit
library/story/system fields or claim a different tool-default component is the
requested fan. The current candidate blocks retries on these capabilities.

## Required acceptance

Provide supported explicit native defaults/placement and independent readers,
then prove one fan and route connected in a disposable project. Check exact
library, system, home story, layer, New renovation state, XYZ/orientation, section,
ports and reciprocal connections. Also test duplicates, stale/consumed tokens,
Undo and persistence. Creation alone is not a complete exhaust design or an
engineering airflow/pressure-loss validation.
