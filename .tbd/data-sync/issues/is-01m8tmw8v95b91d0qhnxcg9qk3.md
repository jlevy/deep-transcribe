---
type: is
id: is-01m8tmw8v95b91d0qhnxcg9qk3
title: Fix --html and --open issues from the code review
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
created_at: 2026-12-02T05:50:43.047Z
updated_at: 2026-12-02T05:50:43.968Z
started_at: 2026-12-02T05:50:43.967Z
---
Fable review of jlevy/deep-transcribe#26. Important: --html deletes a foreign <stem>.assets folder; --html --open serves the whole parent dir (listings, dotfiles, symlinks, no Host check); assets name unescaped in HTML and used as a re.sub template; assets dir created 0700; case-insensitive bypass of the workspace-overwrite guard. Nits: file notice on pages without YouTube links, asset name collisions, prose rewrite, Windows traversal, video-id newline, duplicate roster labels, Esc mid-drag, per-port geometry, data-src workspace path leak.
