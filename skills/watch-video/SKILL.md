---
name: watch-video
description: Watch a video from a link (Instagram reel or post, TikTok, YouTube, Facebook, X) or a local file, so it can be described, analysed or recreated. Downloads it, pulls frames at every cut and every beat, contact sheets, a timed transcript and a shot list into a WATCH.md. Use when the user sends a video link, says "watch this", "recreate / remake / copy this video", "make one like this", or in Burmese "ဒီ video ကိုကြည့်", "ဒီလို video လုပ်ပေး", "recreate လုပ်ပေး".
---

# Watch a video

You cannot play video, but you can read images and text. This skill turns any video into frames, contact sheets and a transcript you can look at.

## 1. Run the script

Run it from the project folder the work belongs to (output goes to `./video-watch/<id>/`):

```bash
python3 ~/.claude/skills/watch-video/scripts/watch_video.py "<link or file>"
```

Windows: `py "$HOME\.claude\skills\watch-video\scripts\watch_video.py" "<link or file>"`. Codex has the same file under `~/.codex/skills/watch-video/`.

It takes 20–60 s for a reel (transcription is most of it). Useful options:

| Option | When |
|---|---|
| `--lang my` (or `en`, `th` ...) | Auto-detect picked the wrong language. Burmese transcripts from whisper are rough: trust on-screen text over them. |
| `--every 0.25` | Fast edits or text that flashes: more beat frames. |
| `--scene 0.2` | Cuts were missed (lower finds more; 0.4 if it finds too many). |
| `--item 2` | Second video of a carousel post. |
| `--no-transcript` | Music-only video, or you only need visuals. |
| `--cookies-from-browser chrome` | Download failed asking for login/cookies, or the post is private. This reads the user's signed-in browser session: ask the user first, and tell them which browser it will read. |

If several links are sent, run them one after another, each into its own folder.

## 2. Watch it, in this order

1. Read `WATCH.md` (format, pace, caption, transcript, shot list).
2. Look at every `sheets/timeline_*.jpg`: tiles go left to right, top to bottom, at the times WATCH.md lists.
3. Look at `sheets/shots_*.jpg`: the first frame of every shot.
4. Open single frames in `frames/` where detail matters: on-screen text, fonts, colours, layout, product shots, faces, transitions. Frame names carry their time (`t0012.50.jpg` = 12.5 s).
5. Need a moment the frames skipped: `ffmpeg -ss <seconds> -i <video> -frames:v 1 -vf scale=540:-2 frame.jpg`, then read it.

## 3. Report back before recreating

Give the user a short breakdown, in their language (Burmese if they wrote in Burmese):
- Hook: what happens in the first 1–3 s and why it stops the scroll.
- Shot by shot: time, what is on screen, camera (angle, movement, distance), on-screen text, transition.
- Sound: voice-over/dialogue (from the transcript), music feel, sound effects you can infer.
- Style: colour/grade, fonts and caption style, pace (average shot length), aspect ratio.
- What the user needs to make their version: shots to film, assets, text, music.

Then recreate with whatever the user wants: a shot list/script to film, or a built video with the `hyperframes` or `remotion-*` skills. Make the user's own version (their brand, their product, their footage); don't re-upload the original or pass its footage off as theirs.

## Housekeeping

- If the project is a git repo, add `video-watch/` to `.gitignore` before committing: it holds video files.
- Needs `yt-dlp` and `ffmpeg` (Mac: `brew install yt-dlp ffmpeg`; Windows: `winget install yt-dlp.yt-dlp Gyan.FFmpeg`). Transcripts use `whisper-cli` (whisper.cpp, `brew install whisper-cpp`) with the first multilingual `ggml-*.bin` model it finds (HyperFrames' `~/.cache/hyperframes/whisper/models/` included), or `WATCH_VIDEO_WHISPER_MODEL=<path>`; `mlx_whisper` or `openai-whisper` also work. With none, it still makes frames and says the transcript is missing.
- Instagram changes often. If downloads start failing, update first: `brew upgrade yt-dlp` (Windows: `winget upgrade yt-dlp.yt-dlp`).
