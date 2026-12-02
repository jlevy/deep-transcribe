---
type: is
id: is-01m8tj4c7d8f2yzrq55wnpfsjc
title: Accept a role label without its performer in speaker correction
kind: bug
status: closed
priority: 1
version: 3
delegate: claude-code@spud10.local
labels: []
dependencies: []
parent_id: is-01m8tfx2fkftty0g8ppadgr4yk
hold: null
hold_until: null
review: null
created_at: 2026-12-02T05:02:42.920Z
updated_at: 2026-12-02T06:18:40.199Z
started_at: 2026-12-02T05:02:44.966Z
closed_at: 2026-12-02T06:18:40.199Z
close_reason: "Merged to main via PRs #25, #26, #27 and verified"
resolution: null
duplicate_of: null
---
The README Steering the Output command failed: roster inference produced 'Government Representative (Beck Bennett)' and the correction model answered 'Government Representative', which _parse_assignments rejected as an unknown roster label. Accept the role without a trailing parenthetical when it names exactly one roster entry.
