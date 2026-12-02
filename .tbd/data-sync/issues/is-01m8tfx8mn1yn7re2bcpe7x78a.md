---
type: is
id: is-01m8tfx8mn1yn7re2bcpe7x78a
title: Make the top thumbnail play the video from 0:00
kind: bug
status: in_progress
priority: 1
version: 3
delegate: claude-code@spud10.local
labels: []
dependencies:
  - type: blocks
    target: is-01m8tfx73mg04shptva25bxvfg
parent_id: is-01m8tfx2fkftty0g8ppadgr4yk
hold: null
hold_until: null
created_at: 2026-12-02T04:23:52.723Z
updated_at: 2026-12-02T04:24:29.641Z
started_at: 2026-12-02T04:24:29.634Z
---
kash simple_webpage renders a bare <img class=thumbnail>; clicking does nothing. Wrap it in a YouTube link with no timestamp so the in-page player opens at 0:00 (file:// falls back to a new tab). Branch fix/html-thumbnail-player.
