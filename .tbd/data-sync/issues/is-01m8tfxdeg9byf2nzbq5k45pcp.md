---
type: is
id: is-01m8tfxdeg9byf2nzbq5k45pcp
title: Let the video player be dragged and resized
kind: feature
status: in_progress
priority: 2
version: 3
delegate: claude-code@spud10.local
labels: []
dependencies:
  - type: blocks
    target: is-01m8tfx73mg04shptva25bxvfg
parent_id: is-01m8tfx2fkftty0g8ppadgr4yk
hold: null
hold_until: null
created_at: 2026-12-02T04:23:57.630Z
updated_at: 2026-12-02T04:24:35.960Z
started_at: 2026-12-02T04:24:35.959Z
---
kash #yt-popover is fixed with maximize and close only. Add header drag, corner resize keeping 16:9, iframe pointer shield during gestures, keyboard moves, localStorage geometry, reset on double-click; off on narrow screens.
