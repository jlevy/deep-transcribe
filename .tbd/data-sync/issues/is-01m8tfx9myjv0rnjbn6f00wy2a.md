---
type: is
id: is-01m8tfx9myjv0rnjbn6f00wy2a
title: Explain the player fallback when a page is opened from disk
kind: bug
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
created_at: 2026-12-02T04:23:53.754Z
updated_at: 2026-12-02T04:24:30.639Z
started_at: 2026-12-02T04:24:30.637Z
---
YouTube error 153 ('Video player configuration error') happens without a Referer, as on file://. 0.3.0 silently opens YouTube in a new tab. Add a visible one-line notice pointing to --open, widen the check to any non-http(s) protocol, add referrerpolicy to the iframe.
