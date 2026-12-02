---
type: is
id: is-01m8t6bxzmc4bkgdhays2jpzzv
title: Route optional OpenAI web search through a supported provider API
kind: bug
status: open
priority: 2
version: 1
labels: []
dependencies: []
created_at: 2026-12-02T01:37:07.570Z
updated_at: 2026-12-02T01:37:07.570Z
---
Both the previous GPT-5.6 Terra and current GPT-6.1 Terra work for annotation without web search. Kash/LiteLLM sends web_search_options through Chat Completions, and both versions reject it. The Anthropic profile uses its server-side search tool successfully.
