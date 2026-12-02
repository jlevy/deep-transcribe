---
name: deep-transcribe
description: Transcribe and analyze audio, video, podcasts, and YouTube URLs with Deepgram plus Anthropic or OpenAI models. Use for transcripts, speaker labels, timestamps, sections, summaries, research annotations, frame captures, HTML or print PDF output, or a reviewed result that should be rerun with added context or processing while reusing cached work.
---
# Deep Transcribe

Use Deep Transcribe for media transcription, structured processing, output review, and
cache-aware iteration.
The installed CLI is the source of truth.

## Choose the Runner

In a Deep Transcribe source checkout, prefer the repository environment:

```shell
uv run --locked --extra youtube deep-transcribe --docs
```

This prevents an unrelated or older executable on `PATH` from overriding the checkout.

Outside a source checkout, probe the installed command with `deep-transcribe --docs`.
Use it only when that command succeeds.
A command merely existing on `PATH` is not sufficient because a stale release may have
an incompatible CLI.

If the installed command is missing or rejects `--docs`, use this exact version-pinned
runner:

```shell
uvx \
    --exclude-newer-package yt-dlp=__YTDLP_CUTOFF__ \
    --from "deep-transcribe[youtube]==__DEEP_TRANSCRIBE_VERSION__" \
    deep-transcribe --docs
```

Use the chosen prefix for every later command.
Never substitute `@latest` or an unconstrained package version in an agent workflow.
The per-package cutoff carries Deep Transcribe’s reviewed yt-dlp freshness exception
through uv installations that enforce a global dependency cool-off.
If neither command works, stop and report the missing executable or `uv` prerequisite.

## Read the Executable Documentation

Before acting, run:

- `deep-transcribe --docs` for setup, presets, metadata, iterative reruns, cache reuse,
  output review, privacy, troubleshooting, and skill installation;
- `deep-transcribe --help` for every current transcription option and stage; and
- `deep-transcribe --models` for Anthropic and OpenAI model profiles.

If this skill came from `deep-transcribe --skill`, materialize the complete bundle from
the project root by running `deep-transcribe --install-skill` with the chosen prefix.

## Execute Safely

Check that `ffmpeg` is on `PATH`. Set `DEEPGRAM_API_KEY` for a new transcription.
`--basic` needs only that key. Formatting and analysis also need the selected profile’s
key, `ANTHROPIC_API_KEY` by default or `OPENAI_API_KEY` with `--models openai`.
The CLI loads keys from the environment or a private `.env.local` file. It reports
missing key names with `--json`. Keep values out of chat, logs, and version control.
The `youtube` extra supplies the Deno runtime yt-dlp needs for YouTube sources.

Use `--models --workspace PATH` to inspect the target workspace. For a new workflow with
only an OpenAI key, add `--models openai` to the first formatted or annotated run. This
saves the selection for that workspace. Preserve saved models on an existing workspace
unless the user requests a change.
Use the Anthropic profile for `--web-search`; the current OpenAI integration rejects
optional search requests.

Choose the least expensive preset that meets the request and use `--json` when artifact
paths will be consumed programmatically.
When names, roles, terminology, or chronology are known, supply them with a private
metadata file or the context flags documented by `deep-transcribe --help`. Put
output-shape, emphasis, and level-of-detail requests in `processing_instructions`,
`--instructions`, or `--instructions-file`. If the prose clearly names every speaking
role, Deep Transcribe can derive the internal roster needed to correct merged
diarization boundaries.
Use exact speaker overrides only after reviewing the result.
Do not guess unsupported names.

## Choose Browser or PDF Output

For an interactive browser view, add `--open`. It serves the HTML locally so the embedded
player can seek. For a PDF, use `--pdf PATH`. For a cached result, reuse its workspace and
source with `--export-only --pdf PATH --json`. Use both options when the user wants both
outputs.

To give the page a clean name instead of the workspace's `watch_*.html`, add
`--html PATH`. It writes the page to PATH with its frames in a sibling `<PATH stem>.assets/`
folder and keeps the workspace export. With `--json`, `html` is PATH and `workspace_html`
is the workspace copy; `--open` serves PATH and `--pdf` prints it. Share the page and its
assets folder together.

Chromium prints the same HTML and stylesheet as the browser’s print dialog. Use
`--pdf-browser PATH` when a dedicated headless executable is available. The timeline,
speaker table, and transcript use the shared stylesheet. If `--help` has no `--pdf`
option, follow the browser print steps in `--docs`.

Read the returned `pdf` path. Render and inspect the opening page, a page with frames if
present, and the closing page. Check readable timestamps, visible frames, page numbers, and
closing remarks. Report the PDF alongside the transcript and HTML.

## Iterate on a Reviewed Result

After each run, read `--report` (add `--json` to get it as data) before opening the page;
it names the headings, themes, segments, speakers, frames, and spelling variants an
agent needs to choose the next correction. Keep a source's recipe in one directory
(`--metadata` file, `--segments` file, README with the command), as
`docs/examples/lex-501/` does, and rebuild the page alone with `--export-only`. View
settings such as `--grouping on|off|MINUTES` (whether the outline, concepts, claims,
and graph group by theme; automatic from 45 minutes) take effect on a re-export, so
change them and re-export rather than rerun.

Preserve the exact source and workspace.
Inspect the current transcript and HTML, update the private metadata or add requested
processing instructions or stages, then run the same command normally.
That normal rerun resumes at the first affected action and reuses compatible media,
speech-to-text, and model output.

Use `--rerun-processing` only for a deliberate regeneration of every post-transcription
stage, such as a model-profile comparison.
Use `--rerun` only when a new paid speech-to-text request is wanted.
Changing key terms, language, transcription model, or diarization model intentionally
creates a new transcript cache entry.

For a semantic-only correction, verify from the workspace log that the Deepgram request
count did not increase.
Review speaker continuity and output quality at the beginning, middle, and end; a zero
exit status is not a quality review.

Keep source-specific names, paths, transcript content, metadata, and credentials out of
repository code, tests, docs, commits, pull requests, and issue records.

After completion, report the workspace, transcript, and HTML paths.

<!-- This document follows common-doc-guidelines.md.
See github.com/jlevy/practical-prose and review guidelines before editing.
-->
