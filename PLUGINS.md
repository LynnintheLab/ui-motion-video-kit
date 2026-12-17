# Everything this kit installs

Versions are what the source Mac had on 2026-12-17. `install.py` is the source of truth: when you add something, add it there and here.

## Claude Code plugins

| Plugin | Marketplace (GitHub) | Version | What it gives |
|---|---|---|---|
| hyperframes | heygen-com/hyperframes | 0.6.121 | the video engine skills: hyperframes, -core, -animation, -creative, -media, -cli, -registry, motion-graphics, faceless-explainer, product-launch-video, general-video, website-to-video, pr-to-video, slideshow, embedded-captions, graphic-overlays, remotion-to-hyperframes |
| gsap-skills | greensock/gsap-skills | 1.0.0 | GSAP core, timeline, plugins, utils, performance, React, frameworks, ScrollTrigger |
| claude-animation | buildwithhanif/claude-animation-skill | 1.0.0 | hand-drawn 2D animation in JavaScript |
| impeccable | pbakaus/impeccable | 3.8.0 | design review and polish (its hook flags fonts and contrast) |
| taste-skill | leonxlnx/taste-skill | 1.0.0 | layout and visual taste rules |
| stitch-kit | gabelul/stitch-kit | 1.11.0 | Google Stitch screens, including `stitch-remotion`. Optional sign-in: run the `stitch-kit:stitch-setup` skill once. |

## Skills

| Skills | Source | How |
|---|---|---|
| hyperframes, hyperframes-cli, hyperframes-registry, media-use, reverse-any-video, style-sampling, slideshow, figma, remotion-to-hyperframes | heygen-com/hyperframes @ v0.10.15 | `npx skills add` |
| remotion-best-practices, -captions, -create, -docs, -elements, -interactivity, -license, -maps, -markup, -multimedia, -render, -saas, -studio, -upgrade | remotion-dev/skills @ 10b5cd07 | `npx skills add` |
| onetake (noncommercial use only) | feitangyuan/onetake @ 10ca725e | downloaded at that commit |
| explainer-video, diagram-animation, isometric-animation, whiteboard-animation, wrapped-video | iart-ai/explainer-video-skills @ 3c13a1bc | downloaded at that commit |
| business-motion-film | echris6/motion-video-kit @ e4b1c000 | downloaded at that commit |
| explainroo | vincentsch/explainroo @ 5dbd3af8 | downloaded at that commit |
| adu-motion-video | adunext/adu-motion-video @ 4ae737a0 | downloaded, then `patches/adu-chrome-viewport.patch` applied |
| ui-motion-explainer, watch-video | this repo | copied |

The pinned skills go to `~/.codex/skills/` and are linked into `~/.claude/skills/` (a junction on Windows), the same layout an existing `ai-config` setup uses, so the two never clash.

## Command-line tools

| Tool | Version on the Mac | Mac (Homebrew) | Windows (winget) |
|---|---|---|---|
| Git (+ Git Bash on Windows) | 2.54.0 | `git` | `Git.Git` |
| Node.js | 25.9.0 | `node` | `OpenJS.NodeJS.LTS` |
| FFmpeg + ffprobe | 9.1 | `ffmpeg` | `Gyan.FFmpeg` |
| yt-dlp | 2026.12.06 | `yt-dlp` | `yt-dlp.yt-dlp` |
| whisper.cpp (`whisper-cli`) | 1.9.6 | `whisper-cpp` | none: get `whisper-bin-x64.zip` from the ggml-org/whisper.cpp GitHub releases and put `whisper-cli.exe` on PATH |
| HyperFrames CLI | 0.10.46 | fetched by `npx` on first use | same |
| Python | 3.12 | `python@3.12` (only if missing) | `Python.Python.3.12` (only if missing) |
| Higgsfield CLI (`--extras`) | 1.2.2 | `npm install -g @higgsfield/cli` | same |
| Playwright (`--extras`) | 1.64.1 | `npm install -g playwright` | same |

## Models and fonts

| What | Notes |
|---|---|
| Whisper `ggml-large-v3.bin` (3.1 GB, multilingual, used for Burmese) | `--whisper` downloads it to `~/.cache/hyperframes/whisper/models/`, where `watch-video` and HyperFrames look |
| Headless Chrome for HyperFrames | downloads itself on the first render |
| Noto Sans Myanmar, Inter | the template loads them from Google Fonts, so nothing to install. Install them locally only for design work. |

## Accounts (come back when you sign in)

| What | Notes |
|---|---|
| Claude Code | `claude auth login` |
| GitHub CLI | `gh auth login` (this repo is private) |
| Higgsfield AI connector | a claude.ai connector, tied to your account |

## Not in this kit

These are on the source Mac but are not part of this kit:
- `directing-stickman-videos` (823 MB, source not recorded): copy the folder by drive or cloud storage without `node_modules`, then run `npm install` inside it.
- The personal Blender plugin for Codex.
- The brand-specific series skill and its media, which live in the separate `ai-config` repo and iCloud.
