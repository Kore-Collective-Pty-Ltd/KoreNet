# 06 — CitiDirect BE users and approval matrix

User provisioning data for CitiDirect Banking Evolution, Citi's
institutional online banking portal. CitiDirect is a separate workflow
from CitiConnect API (`07_CitiConnect`); both can be requested in
parallel.

## Required artefacts (per `Section D` of the parent checklist)

- `CitiDirect_User_Matrix.xlsx` — for each authorized user:
  - Full name.
  - Title and department.
  - Email (business address).
  - Mobile number (for SafeWord / MobilePASS provisioning).
  - Postal address for hardware-token delivery.
  - Role: initiator / approver / viewer / admin.
  - Entitlement scope per account.
- Approval matrix:
  - Minimum 2 approvers for outbound payments above defined thresholds.
  - Recommended: 2-of-3 above USD 100k, 3-of-N above USD 1M.
  - Document thresholds and quorum as a table.
- Egress IP allow-list for CitiDirect access (optional but recommended):
  the public IP ranges of Kore Collective treasury workstations and any
  VPN gateways.

## Owner

Kore Collective — Treasury + IT.

## Do not commit

- The populated user matrix containing real personal mobile numbers
  and home/courier addresses.
- Anything that reveals which named individual approves which threshold
  bracket.

## May commit

- An unsigned `CitiDirect_User_Matrix_TEMPLATE.md` with the column
  headers and a worked example using placeholder rows.
- An approved approval-matrix policy document if it is generic (uses
  roles, not named individuals).
