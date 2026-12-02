---
type: is
id: is-01m8t7ersqch3jfdn8k218npyh
title: Recognize git push after standalone arithmetic shifts in tbd closing hooks
kind: bug
status: open
priority: 3
version: 1
labels: []
dependencies: []
parent_id: is-01m8t66zkyeyr6sn6hj8553g0h
created_at: 2026-12-02T01:56:09.142Z
updated_at: 2026-12-02T01:56:09.142Z
---
PR 22 follow-up D1. The closing reminder treats shift syntax as a heredoc and can miss a later push. Scope the next fix to tested shell syntax; merge, CI, and explicit tbd closing still work.
