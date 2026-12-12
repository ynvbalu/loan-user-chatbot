---
name: loan-analysis
description: Check whether one user owns loans and count their current assignments.
version: 1.0.0
allowed-tools: [check_user_loans]
triggers: [loan, loans, assignments, "how many does", "how many do they"]
---
# Loan analysis
Identify one owner from the current question or a clear verified reference.
If the owner is unclear, ask for their username before looking anything up.
Use check_user_loans for the current count. Distinguish zero loans from an unknown user.
Report only the ownership facts the tool returned. Never change assignments or status.
