# UI motion video kit

Everything needed to make clean UI-motion explainer and promo videos with Claude Code (or Codex) on a Mac or a Windows PC: the plugins, the skills, the command-line tools, and the `ui-motion-explainer` skill with its starter template.

Paste this repo's link into Claude on a new machine and say "set this up". Claude follows the steps below.

## For Claude / Codex: set this up when the user pastes this link

Do every step yourself. Ask the user only where a step says so.

1. **Clone or update** into the home folder (public repo, no sign-in needed):
   - Mac: `git clone https://github.com/<owner>/<repo> ~/ui-motion-video-kit`, or `git -C ~/ui-motion-video-kit pull` if it is already there
   - Windows (PowerShell): `git clone https://github.com/<owner>/<repo> "$HOME\ui-motion-video-kit"`, or `git -C "$HOME\ui-motion-video-kit" pull`

   Take `<owner>/<repo>` from the link the user gave you. No Git yet on Windows: `winget install --id Git.Git -e` first.
2. **Run the installer** in the background (it takes several minutes):
   - Mac: `bash ~/ui-motion-video-kit/install.sh`
   - Windows: `powershell -ExecutionPolicy Bypass -File "$HOME\ui-motion-video-kit\install.ps1"`
3. **Read the Summary** at the end. `failed` lines: look at the output above them and fix. `todo` lines: do them, or tell the user.
4. **Ask the user before** any of these:
   - Windows: winget stops because it needs package agreements accepted. Ask once in chat, and if they say yes, re-run with `--accept-agreements`.
   - The Whisper model for Burmese transcripts is a 3.1 GB download. Offer it; run with `--whisper` only on a yes.
   - Mac without Homebrew: the user installs it from https://brew.sh (it needs their password), then re-run.
5. Run the installer again with `--check`: every line should say `ok`.
6. Tell the user to **restart Claude Code** (and the desktop app) so the new plugins and skills load. Then they can ask for a video: the `ui-motion-explainer` skill takes it from there.

Installer options: `--check` (report only), `--dry-run` (print commands), `--extras` (Higgsfield CLI and Playwright), `--whisper` (3.1 GB model), `--accept-agreements` (Windows winget), `--skip-tools`.

## What gets installed

| Group | What |
|---|---|
| Claude Code plugins | hyperframes, gsap-skills, claude-animation, impeccable, taste-skill, stitch-kit |
| GitHub skills | 9 HyperFrames skills (v0.10.15), 14 Remotion skills (pinned commit) |
| Pinned video skills | onetake, explainer-video, diagram-animation, isometric-animation, whiteboard-animation, wrapped-video, business-motion-film, explainroo, adu-motion-video |
| This repo's skills | `ui-motion-explainer` (the video style), `watch-video` (watch a link or file: frames, contact sheets, transcript) |
| Tools | Git (Git Bash on Windows), Node.js, FFmpeg, yt-dlp, whisper.cpp |
| Optional | Higgsfield CLI and Playwright (`--extras`), Whisper large-v3 model (`--whisper`) |

The full list with versions and sources is in [PLUGINS.md](PLUGINS.md).

Skills are copied, not linked, so the clone can live anywhere. Anything already installed is left alone, so it is safe to run on a machine that already has some of this.

## Credits

The third-party plugins and skills are not copied into this repo: the installer fetches them from their own GitHub repos (listed in [PLUGINS.md](PLUGINS.md)), under their own licences. `onetake` is for noncommercial use only. `patches/adu-chrome-viewport.patch` changes a few lines of the MIT-licensed adunext/adu-motion-video.

## Files

| Path | What |
|---|---|
| `install.sh` / `install.ps1` | entry points for Mac / Windows; install Python if needed, then run `install.py` |
| `install.py` | the installer (Python 3.9+, standard library only) |
| `skills/ui-motion-explainer/` | the video-style skill and `template/index.html` (HyperFrames starter, three looks) |
| `skills/watch-video/` | watch a video from a link or file |
| `patches/` | a fix applied to one pinned skill during install |
| `PLUGINS.md` | everything installed, with versions and sources |
| `NOTES.md` | status and next steps |
