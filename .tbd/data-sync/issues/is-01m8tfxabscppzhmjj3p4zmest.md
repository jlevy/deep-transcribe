---
type: is
id: is-01m8tfxabscppzhmjj3p4zmest
title: Add --html PATH to write the page under a chosen name
kind: feature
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
created_at: 2026-12-02T04:23:54.484Z
updated_at: 2026-12-02T06:18:40.175Z
started_at: 2026-12-02T04:24:32.150Z
closed_at: 2026-12-02T06:18:40.175Z
close_reason: "Merged to main via PRs #25, #26, #27 and verified"
resolution: null
duplicate_of: null
---
Exports are named after kash store paths (watch_1_step14_...html). Mirror --pdf PATH: write the page to PATH with a sibling <stem>.assets folder, rewrite references, report it in --json, serve it with --open, document in --help, docs and skill.
