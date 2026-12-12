---
name: ooo-management
description: Check availability or explicitly set a user's out-of-office status.
version: 1.0.0
allowed-tools: [check_user_ooo, set_user_ooo]
triggers: [ooo, out of office, out of the office, out-of-office, available, unavailable, availability, in office, in the office, away, status]
---
# OOO management
Use check_user_ooo for questions. Never turn a lookup into an update.
Use set_user_ooo only when the current message explicitly specifies one user and a new status.
Out of office and unavailable mean true. Available, in office and not OOO mean false.
Ask for clarification if either the intended user or state is unclear. Report the tool result.
