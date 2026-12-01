# Blocking Archicad dialogs

Requested by Vitor on 1 December 2026: resolve routine blocking dialogs without
mistaking them for a frozen application; keep modeling and verification in MCP.

1. Pin the requested instance by project/path, port and session. Busy/4001 means
   active interaction. A timeout can also have other causes; neither proves a modal.
   Stop repeating blocked calls and inspect the target's current dialog/state.
2. Prefer an actually available, documented MCP action for that specific dialog.
   Do not invent a native close-dialog command. The companion currently schedules
   commands on Archicad's main thread; API availability must not be assumed while
   a modal blocks it. This policy adds no generic native popup controller.
3. When MCP cannot inspect or resolve the modal, use Computer Use to read its full
   message and buttons in the exact target window. Observe before input, coordinate
   with other chats/user activity, and stop on manual takeover or cancellation.
   Use UI only for this recovery; resume modeling through MCP afterward.
4. Acknowledge routine informational notices only when their meaning and consequence
   fit the authorized task. Do not use blanket Enter/Escape, dismiss every window,
   discard work, accept deletion/overwrite, license/security prompts or project-wide
   changes blindly. Ask only when a real decision or required manual step remains.
5. For "layer is protected" (the supplied example names
   `ANT - ANOTAÇÃO (AMPLIAÇÃO).ANT`), cancel the pending blocked command first when
   that safely abandons only the pending operation. Read the exact layer through MCP
   and inspect the intended tool/favorite. Unlock only that layer when the task
   authorizes it, record its prior state and restore temporary changes afterward.
   Do not expose hidden layers, unlock the entire project or pick another layer
   arbitrarily. If the user is actively editing, coordinate instead of cancelling
   their command. Explicit authorization to unlock that layer can justify the
   dialog's Unlock action; it is not the universal response.
6. Recheck target identity/session and readiness. A popup acknowledgement does not
   prove the previous write failed or succeeded. Read its receipt and affected
   elements, then reuse a verified outcome or prepare a fresh preview/token. Never
   replay an unknown write or reuse a stale token blindly. Verify the intended
   result and image through MCP; preserve backup/save policy.

Validation: policy and server instructions only. No dialog was clicked and no
customer project was modified to validate this change. Actual UI recovery depends
on the connected Computer Use tools and the observed dialog; no new APX is needed.
