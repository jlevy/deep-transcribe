---
type: is
id: is-01m8tmtrtwshbwbh3khh3hdvmf
title: Harden the Pages staging step and fix homepage review nits
kind: task
status: closed
priority: 2
version: 3
delegate: claude-code@spud10.local
labels: []
dependencies: []
parent_id: is-01m8tfx2fkftty0g8ppadgr4yk
hold: null
hold_until: null
review: null
created_at: 2026-12-02T05:49:53.870Z
updated_at: 2026-12-02T06:18:40.204Z
started_at: 2026-12-02T05:49:54.504Z
closed_at: 2026-12-02T06:18:40.204Z
close_reason: "Merged to main via PRs #25, #26, #27 and verified"
resolution: null
duplicate_of: null
---
From the Fable review of jlevy/deep-transcribe#25: staging failed open for a missing HTML page or preview PNG and published anything under docs/examples. Switch to an allowlist, require all files, check every relative link on both pages, and add a job timeout. Also: letterbox the cropped video thumbnail, use one link per preview card, fix stale alt text, make the command block focusable, and document the --html/--pdf refresh.
