# UI motion video kit

Installs everything for making UI-motion explainer and promo videos with Claude Code or Codex, on Mac and Windows, and holds the `ui-motion-explainer` skill.

## When the user pastes this repo's link or asks to set it up

Follow "For Claude / Codex" in `README.md`: clone to `~/ui-motion-video-kit`, run `install.sh` (Mac) or `install.ps1` (Windows) in the background, read the Summary, ask the user only about winget agreements (`--accept-agreements`), the 3.1 GB Whisper model (`--whisper`) and a missing Homebrew, then re-run with `--check` and tell them to restart Claude Code.

## Making a video

Use the `ui-motion-explainer` skill (installed into `~/.claude/skills`). Its starter is `skills/ui-motion-explainer/template/index.html`. Keep the skill brand-free: brand details come from the user per project.

## Working on this repo

- Test the installer without changing anything: `python3 install.py --check` and `python3 install.py --dry-run`.
- A real test that leaves this machine alone: `HOME=<empty temp folder> python3 install.py --skip-tools` (plugins need the real Claude config, so check them with `--check`).
- When you add a plugin, skill or tool: add it to `install.py` and `PLUGINS.md`.
- Edit skills here, then re-run the installer: it updates the copies it made (marked with `.installed-from`).

## Sync rules (Mac <-> Windows via GitHub)

This project is worked on from both a Mac and a Windows PC. GitHub is the source of truth.

- **Start of every session:** run `git pull` before changing anything.
- **Before ending a session:** update `NOTES.md` (Current status, Last thing done, Next steps), then commit and push:
  `git add -A && git commit -m "<what changed>" && git push`
- Use **relative paths only**. Never hardcode `C:\...` or `/Users/...` paths in code, config or docs.
- Never commit secrets. Real values live in `.env` files (git-ignored); `.env.example` lists the keys with empty or placeholder values. When you add a new env var, add its key to `.env.example`.
- Line endings are handled by `.gitattributes` (LF everywhere, CRLF for .bat/.cmd/.ps1). Do not change it.
- After pulling on a new machine, reinstall dependencies (they are not in git).
