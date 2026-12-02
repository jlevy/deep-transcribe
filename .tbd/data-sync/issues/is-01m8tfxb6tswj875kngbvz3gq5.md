---
type: is
id: is-01m8tfxb6tswj875kngbvz3gq5
title: Keep speaker name colors in the PDF
kind: bug
status: closed
priority: 1
version: 4
delegate: claude-code@spud10.local
labels: []
dependencies:
  - type: blocks
    target: is-01m8tfx73mg04shptva25bxvfg
parent_id: is-01m8tfx2fkftty0g8ppadgr4yk
hold: null
hold_until: null
review: null
created_at: 2026-12-02T04:23:55.351Z
updated_at: 2026-12-02T06:18:40.182Z
started_at: 2026-12-02T04:24:33.787Z
closed_at: 2026-12-02T06:18:40.182Z
close_reason: "Merged to main via PRs #25, #26, #27 and verified"
resolution: null
duplicate_of: null
---
On screen, names are colored per speaker. A print-only rule forces .dt-claim-speaker, .dt-name-ref, .dt-stats .dt-speaker-name and strong.dt-speaker-label to var(--dt-text), so the PDF prints them black while the bars keep color. Remove the override, add print-color-adjust: exact, check contrast on white.
