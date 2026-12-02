---
type: is
id: is-01m8tfx3tfeb5aag1gmb4shr2x
title: Open the README example PDF inline instead of GitHub's file viewer
kind: bug
status: in_progress
priority: 1
version: 2
delegate: claude-code@spud10.local
labels: []
dependencies: []
parent_id: is-01m8tfx2fkftty0g8ppadgr4yk
hold: null
hold_until: null
created_at: 2026-12-02T04:23:47.790Z
updated_at: 2026-12-02T04:24:24.185Z
started_at: 2026-12-02T04:24:24.183Z
---
Relative link opened GitHub's blob page and raw URLs serve application/octet-stream with nosniff, so browsers download. Interim fix: jsDelivr URL (jlevy/deep-transcribe#24). Final: GitHub Pages URL in jlevy/deep-transcribe#25.
