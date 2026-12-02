---
type: is
id: is-01m8tfxdeg9byf2nzbq5k45pcp
title: Let the video player be dragged and resized
kind: feature
status: closed
priority: 2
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
created_at: 2026-12-02T04:23:57.630Z
updated_at: 2026-12-02T06:18:40.195Z
started_at: 2026-12-02T04:24:35.959Z
closed_at: 2026-12-02T06:18:40.195Z
close_reason: "Merged to main via PRs #25, #26, #27 and verified"
resolution: null
duplicate_of: null
---
kash #yt-popover is fixed with maximize and close only. Add header drag, corner resize keeping 16:9, iframe pointer shield during gestures, keyboard moves, localStorage geometry, reset on double-click; off on narrow screens.
