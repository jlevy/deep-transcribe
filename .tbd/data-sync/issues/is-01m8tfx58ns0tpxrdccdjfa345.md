---
type: is
id: is-01m8tfx58ns0tpxrdccdjfa345
title: Publish the SNL HTML and PDF on GitHub Pages
kind: feature
status: closed
priority: 1
version: 3
delegate: claude-code@spud10.local
labels: []
dependencies: []
parent_id: is-01m8tfx2fkftty0g8ppadgr4yk
hold: null
hold_until: null
review: null
created_at: 2026-12-02T04:23:49.267Z
updated_at: 2026-12-02T06:18:40.137Z
started_at: 2026-12-02T04:24:26.509Z
closed_at: 2026-12-02T06:18:40.137Z
close_reason: "Merged to main via PRs #25, #26, #27 and verified"
resolution: null
duplicate_of: null
---
Workflow .github/workflows/pages.yml stages docs/site and docs/examples into _site (SHA-pinned, modeled on jlevy/thinking). Pages enabled with build_type=workflow. Draft PR jlevy/deep-transcribe#25. Done when the live site serves the homepage, HTML (text/html) and PDF (application/pdf) and every frame asset resolves.
