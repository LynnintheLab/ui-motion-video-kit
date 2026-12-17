#!/usr/bin/env python3
"""Turn a video link (Instagram, TikTok, YouTube, Facebook, X ...) or a local
video file into something an AI agent can "watch": the video file, frames at
every cut and on a regular beat, contact sheets, a timed transcript, a shot
list and a WATCH.md report.

Needs: yt-dlp (for links), ffmpeg + ffprobe, and optionally whisper-cli
(whisper.cpp) or mlx_whisper / openai-whisper for the transcript.
Standard library only, works on macOS and Windows.

  python3 watch_video.py <url-or-file> [--out DIR] [options]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HOME = Path.home()


# ---------------------------------------------------------------- helpers
def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and p.returncode != 0:
        tail = "\n".join((p.stderr or p.stdout).strip().splitlines()[-25:])
        raise RuntimeError(f"command failed ({p.returncode}): {' '.join(cmd[:3])} ...\n{tail}")
    return p


def need(tool: str) -> str:
    path = shutil.which(tool)
    if not path:
        hint = {
            "yt-dlp": "Mac: brew install yt-dlp   Windows: winget install yt-dlp.yt-dlp",
            "ffmpeg": "Mac: brew install ffmpeg   Windows: winget install Gyan.FFmpeg",
            "ffprobe": "comes with ffmpeg",
        }.get(tool, "")
        sys.exit(f"ERROR: '{tool}' is not installed. {hint}")
    return path


def ts(t: float) -> str:
    """Seconds -> m:ss.ss for humans."""
    m, s = divmod(max(t, 0.0), 60)
    return f"{int(m)}:{s:05.2f}"


def fname_t(t: float) -> str:
    return f"t{t:07.2f}"


def slugify(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_-]+", "-", s).strip("-")
    return s[:60] or "video"


def is_url(s: str) -> bool:
    return bool(re.match(r"^https?://", s, re.I))


# ---------------------------------------------------------------- download
def download(url: str, src_dir: Path, args) -> tuple[Path, dict]:
    ytdlp = need("yt-dlp")
    src_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        ytdlp, url,
        "-f", "bv*+ba/b",
        "--merge-output-format", "mp4",
        "-o", str(src_dir / "video.%(ext)s"),
        "--write-info-json", "--write-thumbnail", "--convert-thumbnails", "jpg",
        "--no-progress", "--no-warnings", "--restrict-filenames",
        "--playlist-items", str(args.item),
    ]
    if args.cookies_from_browser:
        cmd += ["--cookies-from-browser", args.cookies_from_browser]
    if args.cookies:
        cmd += ["--cookies", args.cookies]
    p = run(cmd, check=False)
    vids = [f for f in src_dir.iterdir() if f.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov")]
    if p.returncode != 0 or not vids:
        err = (p.stderr or p.stdout).strip()
        msg = "\n".join(err.splitlines()[-12:])
        login = re.search(r"login|log in|cookies|rate-limit|not available|private", err, re.I)
        extra = ""
        if login and not (args.cookies_from_browser or args.cookies):
            extra = ("\n\nThis site wants a signed-in session. Sign in to it in your browser, "
                     "then re-run with:  --cookies-from-browser chrome   (or safari / firefox / edge)")
        sys.exit(f"ERROR: download failed.\n{msg}{extra}")
    video = sorted(vids, key=lambda f: f.stat().st_size, reverse=True)[0]
    info = {}
    infos = list(src_dir.glob("*.info.json"))
    if infos:
        try:
            info = json.loads(infos[0].read_text(encoding="utf-8"))
        except Exception:
            info = {}
    return video, info


def slim_info(info: dict) -> dict:
    keep = ["id", "title", "description", "uploader", "uploader_id", "channel", "webpage_url",
            "upload_date", "timestamp", "duration", "like_count", "comment_count", "view_count",
            "track", "artist", "album", "extractor_key"]
    return {k: info[k] for k in keep if info.get(k) not in (None, "", [])}


# ---------------------------------------------------------------- analysis
def probe(video: Path) -> dict:
    ffprobe = need("ffprobe")
    p = run([ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(video)])
    d = json.loads(p.stdout)
    v = next((s for s in d["streams"] if s.get("codec_type") == "video"), {})
    a = next((s for s in d["streams"] if s.get("codec_type") == "audio"), None)
    w, h = int(v.get("width", 0)), int(v.get("height", 0))
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    if abs(rot) in (90, 270):
        w, h = h, w
    fr = v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1"
    try:
        n, dd = fr.split("/")
        fps = float(n) / float(dd) if float(dd) else 0.0
    except Exception:
        fps = 0.0
    dur = float(d.get("format", {}).get("duration") or v.get("duration") or 0)
    return {
        "width": w, "height": h, "fps": round(fps, 3), "fps_raw": fr, "duration": round(dur, 3),
        "video_codec": v.get("codec_name"), "has_audio": a is not None,
        "audio_codec": a.get("codec_name") if a else None,
        "size_mb": round(video.stat().st_size / 1e6, 2),
    }


def detect_cuts(video: Path, threshold: float) -> list[float]:
    ffmpeg = need("ffmpeg")
    p = run([ffmpeg, "-hide_banner", "-nostats", "-i", str(video), "-an",
             "-vf", f"scale=320:-2,select='gt(scene,{threshold})',showinfo",
             "-f", "null", "-"], check=False)
    cuts = [float(m) for m in re.findall(r"pts_time:([0-9.]+)", p.stderr)]
    out: list[float] = []
    for c in cuts:  # drop cuts closer than 0.15 s to the previous one (flashes count once)
        if not out or c - out[-1] > 0.15:
            out.append(round(c, 3))
    return out


def audio_stats(video: Path) -> dict:
    ffmpeg = need("ffmpeg")
    p = run([ffmpeg, "-hide_banner", "-nostats", "-i", str(video), "-vn",
             "-af", "silencedetect=noise=-35dB:d=0.35,volumedetect", "-f", "null", "-"], check=False)
    starts = [float(x) for x in re.findall(r"silence_start: (-?[0-9.]+)", p.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", p.stderr)]
    sil = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else None
        sil.append([round(max(s, 0), 2), round(e, 2) if e is not None else None])
    mean = re.search(r"mean_volume: (-?[0-9.]+) dB", p.stderr)
    peak = re.search(r"max_volume: (-?[0-9.]+) dB", p.stderr)
    return {"silences": sil,
            "mean_db": float(mean.group(1)) if mean else None,
            "peak_db": float(peak.group(1)) if peak else None}


# ---------------------------------------------------------------- frames
def grab(video: Path, t: float, out: Path, width: int) -> bool:
    ffmpeg = need("ffmpeg")
    p = run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video),
             "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "3", str(out)], check=False)
    return p.returncode == 0 and out.exists() and out.stat().st_size > 0


def contact_sheets(frames: list[Path], out_dir: Path, prefix: str, cols: int, rows: int,
                   tile_w: int) -> list[tuple[Path, list[Path]]]:
    """Grid sheets with ffmpeg's tile filter. Returns [(sheet, frames_in_it)]."""
    ffmpeg = need("ffmpeg")
    per = cols * rows
    sheets = []
    for i in range(0, len(frames), per):
        chunk = frames[i:i + per]
        n = len(chunk)
        c = min(cols, n)
        r = (n + c - 1) // c
        sheet = out_dir / f"{prefix}_{i // per + 1:02d}.jpg"
        with tempfile.TemporaryDirectory() as tmp:
            for j, f in enumerate(chunk):
                shutil.copy(f, Path(tmp) / f"{j:04d}.jpg")
            p = run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                     "-start_number", "0", "-i", str(Path(tmp) / "%04d.jpg"),
                     "-vf", f"scale={tile_w}:-2,tile={c}x{r}:margin=8:padding=8:color=0x1e1e1e",
                     "-frames:v", "1", "-q:v", "3", str(sheet)], check=False)
        if p.returncode == 0 and sheet.exists():
            sheets.append((sheet, chunk))
    return sheets


# ---------------------------------------------------------------- transcript
def find_whisper_model() -> Path | None:
    env = os.environ.get("WATCH_VIDEO_WHISPER_MODEL")
    if env and Path(env).is_file():
        return Path(env)
    dirs = [HOME / ".cache/hyperframes/whisper/models", HOME / ".cache/whisper.cpp",
            HOME / ".cache/whisper-cpp", HOME / ".cache/whisper", HOME / "whisper.cpp/models",
            Path("/opt/homebrew/share/whisper-cpp"), Path("/usr/local/share/whisper-cpp")]
    prefs = ["large-v3-turbo", "large-v3", "large-v2", "large", "medium", "small", "base"]
    found = [f for d in dirs if d.is_dir() for f in d.glob("ggml-*.bin")]
    multi = [f for f in found if ".en" not in f.name]  # multilingual first (Burmese etc.)
    for pool in (multi, found):
        for pref in prefs:
            for f in pool:
                if pref in f.name:
                    return f
    return None


def transcribe(video: Path, out_dir: Path, lang: str) -> dict:
    ffmpeg = need("ffmpeg")
    wav = out_dir / "_audio16k.wav"
    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-vn",
         "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)])
    try:
        cli = shutil.which("whisper-cli") or shutil.which("whisper-cpp")
        model = find_whisper_model()
        if cli and model:
            base = out_dir / "transcript"
            run([cli, "-m", str(model), "-f", str(wav), "-l", lang, "-oj", "-osrt",
                 "-of", str(base), "-np"])
            d = json.loads((out_dir / "transcript.json").read_text(encoding="utf-8"))
            segs = [{"start": s["offsets"]["from"] / 1000, "end": s["offsets"]["to"] / 1000,
                     "text": s["text"].strip()} for s in d.get("transcription", []) if s["text"].strip()]
            return {"engine": f"whisper.cpp ({model.name})",
                    "language": d.get("result", {}).get("language"), "segments": segs}
        if shutil.which("mlx_whisper"):
            run(["mlx_whisper", str(wav), "--model", "mlx-community/whisper-large-v3-turbo",
                 "--output-dir", str(out_dir), "--output-name", "transcript", "--output-format", "json"]
                + ([] if lang == "auto" else ["--language", lang]))
            d = json.loads((out_dir / "transcript.json").read_text(encoding="utf-8"))
            segs = [{"start": s["start"], "end": s["end"], "text": s["text"].strip()} for s in d["segments"]]
            return {"engine": "mlx_whisper", "language": d.get("language"), "segments": segs}
        if shutil.which("whisper"):
            run(["whisper", str(wav), "--model", "turbo", "--output_dir", str(out_dir),
                 "--output_format", "json"] + ([] if lang == "auto" else ["--language", lang]))
            d = json.loads((out_dir / "_audio16k.json").read_text(encoding="utf-8"))
            segs = [{"start": s["start"], "end": s["end"], "text": s["text"].strip()} for s in d["segments"]]
            return {"engine": "openai-whisper", "language": d.get("language"), "segments": segs}
        return {"engine": None, "error": "no whisper engine or model found", "segments": []}
    except Exception as e:  # transcript is optional; keep going
        return {"engine": None, "error": str(e)[:400], "segments": []}
    finally:
        wav.unlink(missing_ok=True)


# ---------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser(description="Make a video watchable for an AI agent.")
    ap.add_argument("source", help="video URL (Instagram, TikTok, YouTube, ...) or local file")
    ap.add_argument("--out", help="output folder (default: ./video-watch/<id>)")
    ap.add_argument("--every", type=float, default=0, help="seconds between beat frames (default: auto)")
    ap.add_argument("--max-frames", type=int, default=120, help="cap on beat frames (default 120)")
    ap.add_argument("--scene", type=float, default=0.3, help="cut sensitivity 0-1, lower finds more (default 0.3)")
    ap.add_argument("--lang", default="auto", help="speech language for the transcript, e.g. en, my (default auto)")
    ap.add_argument("--no-transcript", action="store_true")
    ap.add_argument("--item", type=int, default=1, help="which video of a carousel/playlist (default 1)")
    ap.add_argument("--cookies-from-browser", help="chrome | safari | firefox | edge (for posts that need sign-in)")
    ap.add_argument("--cookies", help="path to a cookies.txt file")
    args = ap.parse_args()

    need("ffmpeg"); need("ffprobe")
    src = args.source.strip()
    info: dict = {}

    if is_url(src):
        m = re.search(r"/(?:reel|reels|p|tv|video|shorts)/([A-Za-z0-9_-]+)", src) or \
            re.search(r"[?&]v=([A-Za-z0-9_-]+)", src)
        guess = m.group(1) if m else slugify(re.sub(r"^https?://(www\.)?", "", src))
        out = Path(args.out) if args.out else Path("video-watch") / guess
        out.mkdir(parents=True, exist_ok=True)
        print(f"downloading {src} ...", flush=True)
        video, info = download(src, out / "source", args)
    else:
        video = Path(src).expanduser()
        if not video.is_file():
            sys.exit(f"ERROR: not a URL and no such file: {src}")
        out = Path(args.out) if args.out else Path("video-watch") / slugify(video.stem)
        out.mkdir(parents=True, exist_ok=True)

    frames_dir = out / "frames"; frames_dir.mkdir(exist_ok=True)
    sheets_dir = out / "sheets"; sheets_dir.mkdir(exist_ok=True)
    for old in list(frames_dir.glob("*.jpg")) + list(sheets_dir.glob("*.jpg")):
        old.unlink()

    print("probing ...", flush=True)
    meta = probe(video)
    dur = meta["duration"]
    W, H = meta["width"], meta["height"]
    portrait = H > W * 1.1
    landscape = W > H * 1.1

    print("finding cuts ...", flush=True)
    cuts = [c for c in detect_cuts(video, args.scene) if 0.05 < c < dur - 0.05]
    bounds = [0.0] + cuts + [dur]
    shots = [{"n": i + 1, "start": round(bounds[i], 3), "end": round(bounds[i + 1], 3),
              "dur": round(bounds[i + 1] - bounds[i], 3)} for i in range(len(bounds) - 1)]

    # beat frames
    every = args.every or (0.5 if dur <= 20 else 1.0 if dur <= 60 else 2.0 if dur <= 180 else 5.0)
    if dur / every > args.max_frames:
        every = dur / args.max_frames
    beat_times, t = [], 0.0
    while t < dur - 0.05:
        beat_times.append(round(t, 2)); t += every

    # frame sizes: detail frames readable, sheet tiles small
    detail_w = 540 if portrait else 720 if not landscape else 960
    tile_w = 240 if portrait else 300 if not landscape else 360
    cols, rows = (4, 3) if portrait else (4, 3) if not landscape else (3, 4)

    print(f"grabbing {len(beat_times)} beat frames + {len(shots)} shot frames ...", flush=True)
    beat_frames = []
    for bt in beat_times:
        f = frames_dir / f"{fname_t(bt)}.jpg"
        if grab(video, bt, f, detail_w):
            beat_frames.append((bt, f))
    shot_frames = []
    for s in shots:
        first = round(s["start"] + min(0.08, s["dur"] / 3), 3)
        mid = round(s["start"] + s["dur"] / 2, 3)
        f1 = frames_dir / f"shot{s['n']:03d}_start_{fname_t(first)}.jpg"
        if grab(video, first, f1, detail_w):
            shot_frames.append((s["n"], first, f1))
        s["start_frame"] = f1.name
        if s["dur"] >= 1.2:
            f2 = frames_dir / f"shot{s['n']:03d}_mid_{fname_t(mid)}.jpg"
            if grab(video, mid, f2, detail_w):
                s["mid_frame"] = f2.name

    print("making contact sheets ...", flush=True)
    beat_sheets = contact_sheets([f for _, f in beat_frames], sheets_dir, "timeline", cols, rows, tile_w)
    shot_sheets = contact_sheets([f for _, _, f in shot_frames], sheets_dir, "shots", cols, rows, tile_w) \
        if len(shot_frames) > 1 else []

    astats = audio_stats(video) if meta["has_audio"] else {}
    tr = {"engine": None, "segments": []}
    if meta["has_audio"] and not args.no_transcript:
        print("transcribing (can take a minute) ...", flush=True)
        tr = transcribe(video, out, args.lang)

    # ---------------------------------------------------------- report
    rel = lambda p: p.relative_to(out).as_posix()
    tmap = {f: t for t, f in beat_frames}
    smap = {f: (n, t) for n, t, f in shot_frames}
    L: list[str] = []
    title = info.get("title") or info.get("description", "")[:80] or video.stem
    L.append(f"# WATCH: {title.strip()}")
    L.append("")
    if info:
        L.append(f"- Source: {info.get('webpage_url', src)}")
        if info.get("uploader") or info.get("channel"):
            L.append(f"- Creator: {info.get('uploader') or info.get('channel')} ({info.get('uploader_id', '')})")
        if info.get("upload_date"):
            d = info["upload_date"]; L.append(f"- Posted: {d[:4]}-{d[4:6]}-{d[6:]}")
        stats = ", ".join(f"{k.split('_')[0]}s {info[k]:,}" for k in ("view_count", "like_count", "comment_count")
                          if isinstance(info.get(k), int))
        if stats:
            L.append(f"- Stats: {stats}")
        if info.get("track") or info.get("artist"):
            L.append(f"- Music: {info.get('track', '?')} by {info.get('artist', '?')}")
    else:
        L.append(f"- Source file: {video}")
    L.append(f"- Video file: `{rel(video) if video.is_relative_to(out) else video}`")
    L.append(f"- Format: {W}x{H} ({'9:16 vertical' if portrait else 'landscape' if landscape else 'square-ish'}), "
             f"{meta['fps']} fps ({meta['fps_raw']}), {dur:.2f} s, {meta['size_mb']} MB, "
             f"audio: {'yes' if meta['has_audio'] else 'none'}")
    avg = dur / len(shots) if shots else dur
    L.append(f"- Editing pace: {len(shots)} shots, {len(cuts)} cuts, average shot {avg:.2f} s "
             f"(cut sensitivity {args.scene})")
    if info.get("description"):
        L.append("")
        L.append("## Caption")
        L.append("")
        L.append(info["description"].strip())

    L.append("")
    L.append("## How to watch this (for the agent)")
    L.append("")
    L.append("1. Look at every `sheets/timeline_*.jpg` in order: the whole video at a glance.")
    L.append("2. Look at `sheets/shots_*.jpg`: the first frame of every shot.")
    L.append("3. Open single frames in `frames/` for detail (text, fonts, colours, faces, UI).")
    L.append("4. Read the transcript and the shot list below, then describe the video shot by shot "
             "before planning a recreation.")
    L.append("5. Need finer timing somewhere? Re-run with `--every 0.25` or grab a frame: "
             "`ffmpeg -ss <t> -i <video> -frames:v 1 out.jpg`.")

    L.append("")
    L.append("## Contact sheets")
    L.append("")
    L.append("Tiles read left to right, top to bottom.")
    for sheet, chunk in beat_sheets:
        times = ", ".join(ts(tmap[f]) for f in chunk)
        L.append(f"- `{rel(sheet)}`: {times}")
    for sheet, chunk in shot_sheets:
        lab = ", ".join(f"#{smap[f][0]}@{ts(smap[f][1])}" for f in chunk)
        L.append(f"- `{rel(sheet)}`: shots {lab}")

    L.append("")
    L.append("## Shot list")
    L.append("")
    L.append("| # | start | end | length | first frame | middle frame |")
    L.append("|---|---|---|---|---|---|")
    for s in shots:
        L.append(f"| {s['n']} | {ts(s['start'])} | {ts(s['end'])} | {s['dur']:.2f} s | "
                 f"`frames/{s.get('start_frame', '')}` | "
                 f"{('`frames/' + s['mid_frame'] + '`') if s.get('mid_frame') else ''} |")

    L.append("")
    L.append("## Transcript")
    L.append("")
    if tr.get("segments"):
        L.append(f"Engine: {tr['engine']}, language: {tr.get('language')}. "
                 "If the video is only music, whisper may invent words: check against the frames.")
        L.append("")
        for sgm in tr["segments"]:
            L.append(f"- [{ts(sgm['start'])} - {ts(sgm['end'])}] {sgm['text']}")
    elif not meta["has_audio"]:
        L.append("No audio track.")
    elif args.no_transcript:
        L.append("Skipped (--no-transcript).")
    else:
        L.append(f"No speech found or transcription unavailable. {tr.get('error', '')}".strip())

    if astats:
        L.append("")
        L.append("## Audio")
        L.append("")
        L.append(f"- Loudness: mean {astats.get('mean_db')} dB, peak {astats.get('peak_db')} dB")
        if astats["silences"]:
            sl = ", ".join(f"{ts(a)}-{ts(b) if b is not None else 'end'}" for a, b in astats["silences"][:40])
            L.append(f"- Quiet stretches (< -35 dB): {sl}")
        else:
            L.append("- No quiet stretches: sound (music or voice) runs the whole time.")

    (out / "WATCH.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (out / "meta.json").write_text(json.dumps({
        "source": src, "info": slim_info(info), "video": str(video), "probe": meta,
        "cuts": cuts, "shots": shots, "beat_every": every,
        "beat_frames": [{"t": t, "file": rel(f)} for t, f in beat_frames],
        "transcript": tr, "audio": astats,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nDONE  {out}/WATCH.md")
    print(f"  {dur:.1f}s  {W}x{H}  {len(shots)} shots  {len(beat_frames)} beat frames  "
          f"{len(beat_sheets) + len(shot_sheets)} sheets  transcript: "
          f"{len(tr.get('segments', []))} lines ({tr.get('engine') or 'none'})")


if __name__ == "__main__":
    main()
