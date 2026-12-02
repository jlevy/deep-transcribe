---
type: is
id: is-01m8tfxemaxa0jyymxvd670w3s
title: Separate speakers when metadata names only some roles
kind: bug
status: open
priority: 1
version: 1
labels: []
dependencies: []
parent_id: is-01m8tfx2fkftty0g8ppadgr4yk
created_at: 2026-12-02T04:23:58.857Z
updated_at: 2026-12-02T04:23:58.857Z
---
Bare --annotated on the SNL sketch gives 2 labels and 6 turns: roster inference sees only metadata (speaker_correction.py:160-180), fails closed (:51-52), and turn correction is gated on complete:true (:135-136). Let a partial roster drive correction with an Other Speaker label; update README.md:44-54. Proposed as its own session.
