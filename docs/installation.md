## Install the Prerequisites

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and
[ffmpeg](https://ffmpeg.org/download.html), then confirm both are on `PATH`.
Deep Transcribe currently uses Python 3.13. uv can install it on the first run.

On macOS or Linux, if you don’t have `uv` installed, a quick way to install it:

```shell
curl -LsSf https://astral.sh/uv/install.sh | sh
```

On macOS, if you prefer [brew](https://brew.sh/), you can install or upgrade uv with:

```shell
brew update
brew install uv
```

See [uv’s docs](https://docs.astral.sh/uv/getting-started/installation/) for more
installation methods and platforms.

```shell
uv --version
ffmpeg -version
```

## Environment Setup

Set keys in the process environment, a private `.env.local` or `.env` file in the
working directory or a parent, or `~/.env.local`. A source checkout includes
[`.env.template`](../.env.template). Keep secrets out of logs and version control.

Create a fresh key file with owner-only permissions before entering keys:

```shell
(umask 077; touch .env.local)
chmod 600 .env.local
```

The `chmod` also protects an existing file. In a source checkout, copy `.env.template`
to a new `.env.local` under the same `umask 077`, then enter your keys.

- `DEEPGRAM_API_KEY` serves every new transcription, including `--basic`.
  [Deepgram key setup](https://developers.deepgram.com/docs/create-additional-api-keys)
- `ANTHROPIC_API_KEY` enables formatting and analysis with the default profile.
  [Anthropic API keys](https://console.anthropic.com/settings/keys)
- `OPENAI_API_KEY` enables formatting and analysis with `--models openai`.
  [OpenAI API keys](https://platform.openai.com/api-keys)

Choose one LLM provider for a workspace. Use the provider’s API account with billing
and model access enabled.

## Install the CLI or Agent Skill

Run Deep Transcribe without a persistent install:

```shell
uvx "deep-transcribe[youtube]" --help
```

The `youtube` extra supplies the Deno runtime yt-dlp needs for YouTube sources.
Plain `uvx deep-transcribe` is enough for local audio and video files.

For an agent with the discovery skill, follow its exact pinned runner. In a source
checkout, use `uv run --locked --extra youtube deep-transcribe` so the runner uses the
checkout and keeps the YouTube dependencies installed.

For repeated use, install the CLI and let it materialize its own agent skill from the
project where the skill should be available:

```shell
uv tool install "deep-transcribe[youtube]"
deep-transcribe --install-skill
```

The default skill install targets portable agents, Claude Code, and `AGENTS.md`. Run
`deep-transcribe --docs` for target-selection and explicit global-install examples.

## Verify Your First Run

Use a short local audio file and a workspace you can reuse for the second command.

```shell
deep-transcribe --basic --json --workspace ./transcriptions ./sample.mp3
deep-transcribe --annotated --json --workspace ./transcriptions ./sample.mp3
```

For an OpenAI workspace, add `--models openai` to the second command. The second run
reuses speech-to-text and tests your LLM key. A successful JSON result includes the
transcript and HTML paths. If a key is missing, the CLI reports its variable name.
Continue with the same workspace and source when refining the result.

<!-- This document follows common-doc-guidelines.md.
See github.com/jlevy/practical-prose and review guidelines before editing.
-->
