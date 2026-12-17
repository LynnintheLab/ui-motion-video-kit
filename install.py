#!/usr/bin/env python3
"""Install everything this kit needs to make UI motion videos with Claude Code (and Codex).

  Mac:      bash install.sh          (or: python3 install.py)
  Windows:  powershell -ExecutionPolicy Bypass -File install.ps1   (or: py -3 install.py)

Options:
  --check               only report what is installed and what is missing
  --dry-run             print what would run, change nothing
  --extras              also install the Higgsfield CLI and Playwright (npm, global)
  --whisper             also download the Whisper large-v3 model (3.1 GB) for Burmese transcripts
  --accept-agreements   Windows: let winget accept package agreements (ask the user first)
  --skip-tools          skip the command-line tools step (ffmpeg, yt-dlp, whisper.cpp, node)

Safe to re-run: anything already installed is skipped. Needs Python 3.9+.
"""
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from urllib.request import urlopen
from zipfile import ZipFile

ARGS = set(sys.argv[1:])
DRY = "--dry-run" in ARGS
CHECK = "--check" in ARGS
WINDOWS = os.name == "nt"
MAC = platform.system() == "Darwin"
KIT = Path(__file__).resolve().parent
HOME = Path.home()
CLAUDE_HOME = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude").expanduser()
CODEX_HOME = Path(os.environ.get("CODEX_HOME") or HOME / ".codex").expanduser()
MARK = "ui-motion-video-kit\n"

# ---------------------------------------------------------------- what this kit installs
# Claude Code plugins: (marketplace GitHub repo, plugin@marketplace)
PLUGINS = [
    ("heygen-com/hyperframes", "hyperframes@hyperframes"),            # the video engine skills
    ("greensock/gsap-skills", "gsap-skills@gsap-skills"),             # GSAP animation
    ("buildwithhanif/claude-animation-skill", "claude-animation@claude-animation-skill"),
    ("pbakaus/impeccable", "impeccable@impeccable"),                  # design review
    ("leonxlnx/taste-skill", "taste-skill@taste-skill"),              # design taste
    ("gabelul/stitch-kit", "stitch-kit@stitch-kit"),                  # Stitch screens, stitch-remotion
]

REMOTION = ["best-practices", "captions", "create", "docs", "elements", "interactivity", "license", "maps",
            "markup", "multimedia", "render", "saas", "studio", "upgrade"]

# GitHub skills through the `skills` CLI: (source, --skill arguments, names to look for)
GITHUB_SKILLS = [
    ("https://github.com/heygen-com/hyperframes/tree/v0.10.15",
     ["hyperframes", "hyperframes-cli", "hyperframes-registry", "media-use", "reverse-any-video", "style-sampling",
      "figma", "slideshow", "remotion-to-hyperframes"], None),
    ("https://github.com/remotion-dev/skills/tree/10b5cd071dbddba63e0cf14f651a0dea529eae53",
     ["remotion-*"], [f"remotion-{n}" for n in REMOTION]),
]

# Video skills pinned to a commit: (repo, commit, {skill: folder in repo}, shared files)
PINNED = [
    ("feitangyuan/onetake", "10ca725efa17697e31fd48394df0921b18509d97", {"onetake": "."}, ()),
    ("iart-ai/explainer-video-skills", "3c13a1bc360c08503f24f9c9a99fda6d3d35de56",
     {n: f"skills/{n}" for n in ("explainer-video", "diagram-animation", "isometric-animation",
                                 "whiteboard-animation", "wrapped-video")}, ("LICENSE", "scripts")),
    ("echris6/motion-video-kit", "e4b1c0004080fe6a0deb883631bad5eba1e5f339",
     {"business-motion-film": "business-motion-film"}, ("LICENSE",)),
    ("vincentsch/explainroo", "5dbd3af80c278d3646afd0da0a4e524032cf52d8", {"explainroo": "skills/explainroo"}, ("LICENSE",)),
    ("adunext/adu-motion-video", "4ae737a04107083288c02eab5c0861834fcc0364", {"adu-motion-video": "."}, ()),
]

# This kit's own skills (copied, so the clone can live anywhere)
OWN_SKILLS = ["ui-motion-explainer", "watch-video"]

# Command-line tools: (command, Homebrew formula, winget id or None)
TOOLS = [
    ("git", "git", "Git.Git"),                  # Windows: also gives Git Bash, which Claude Code and some skills need
    ("node", "node", "OpenJS.NodeJS.LTS"),
    ("ffmpeg", "ffmpeg", "Gyan.FFmpeg"),
    ("yt-dlp", "yt-dlp", "yt-dlp.yt-dlp"),
    ("whisper-cli", "whisper-cpp", None),
]
NPM_EXTRAS = [("@higgsfield/cli", "higgsfield"), ("playwright", "playwright")]  # (package, command)
WHISPER_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3.bin"
WHISPER_DIR = HOME / ".cache" / "hyperframes" / "whisper" / "models"

# ---------------------------------------------------------------- helpers
results = {"done": [], "skipped": [], "failed": [], "todo": []}


def say(text):
    print(text, flush=True)


def which(name):
    return shutil.which(name) or (shutil.which(name + ".cmd") if WINDOWS else None)


def refresh_path():
    """Windows: winget changes PATH in the registry only; read it back so later steps find new tools."""
    if not WINDOWS:
        return
    import winreg
    parts = []
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                      (winreg.HKEY_CURRENT_USER, "Environment")):
        try:
            with winreg.OpenKey(root, key) as handle:
                parts.append(os.path.expandvars(winreg.QueryValueEx(handle, "Path")[0]))
        except OSError:
            pass
    links = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links")
    os.environ["PATH"] = os.pathsep.join(parts + [links, os.environ.get("PATH", "")])


def run(cmd, cwd=None):
    shown = " ".join(c if " " not in str(c) else f'"{c}"' for c in map(str, cmd))
    say(f"  $ {shown}")
    if DRY:
        return 0
    # no stdin: a tool that wants to ask something (winget agreements) fails at once instead of hanging
    return subprocess.run([str(c) for c in cmd], cwd=cwd, stdin=subprocess.DEVNULL).returncode


def has_skill(name):
    return (CLAUDE_HOME / "skills" / name / "SKILL.md").is_file()


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def version(cmd):
    try:
        out = subprocess.run([cmd, "-version" if cmd == "ffmpeg" else "--version"], capture_output=True, text=True, timeout=20)
        return (out.stdout or out.stderr).strip().splitlines()[0][:60]
    except Exception:
        return "installed"


# ---------------------------------------------------------------- steps
def step_tools():
    say("\n== Command-line tools")
    brew, winget = which("brew"), which("winget")
    for cmd, formula, winget_id in TOOLS:
        if which(cmd):
            say(f"  ok  {cmd}: {version(cmd) if cmd != 'whisper-cli' else 'installed'}")
            continue
        if CHECK:
            results["todo"].append(f"install {cmd}")
            say(f"  --  {cmd}: missing")
            continue
        if MAC and brew:
            code = run([brew, "install", formula])
        elif WINDOWS and winget and winget_id:
            extra = ["--accept-source-agreements", "--accept-package-agreements"] if "--accept-agreements" in ARGS else []
            code = run([winget, "install", "--id", winget_id, "-e", *extra])
        else:
            code = None
        if code == 0:
            results["done"].append(cmd)
        elif cmd == "whisper-cli" and WINDOWS:
            results["todo"].append("whisper-cli: download whisper-bin-x64.zip from the ggml-org/whisper.cpp GitHub "
                                   "releases and put whisper-cli.exe on PATH (only needed for transcripts)")
        elif code is None:
            results["todo"].append(f"install {cmd} by hand (no Homebrew/winget found)")
        elif WINDOWS and "--accept-agreements" not in ARGS:
            results["failed"].append(f"{cmd} (exit {code}): if winget asked to accept agreements, "
                                     "ask the user, then re-run with --accept-agreements")
        else:
            results["failed"].append(f"{cmd} (exit {code})")
    if WINDOWS and not DRY and not CHECK:
        refresh_path()
    if WINDOWS and not which("bash") and not Path(r"C:\Program Files\Git\bin\bash.exe").is_file():
        results["todo"].append("Git Bash not found: install Git for Windows (winget install Git.Git)")


def step_plugins():
    say("\n== Claude Code plugins")
    claude = which("claude")
    installed = set(read_json(CLAUDE_HOME / "plugins" / "installed_plugins.json").get("plugins", {}))
    markets = set(read_json(CLAUDE_HOME / "plugins" / "known_marketplaces.json"))
    for repo, plugin in PLUGINS:
        if plugin in installed:
            say(f"  ok  {plugin}")
            results["skipped"].append(plugin)
            continue
        if CHECK or not claude:
            say(f"  --  {plugin}: missing")
            results["todo"].append(f"plugin {plugin}" + ("" if claude else " (Claude Code CLI not found)"))
            continue
        if plugin.split("@")[1] not in markets:
            run([claude, "plugin", "marketplace", "add", repo])
        code = run([claude, "plugin", "install", plugin, "--scope", "user"])
        (results["done"] if code == 0 else results["failed"]).append(plugin)


def step_github_skills():
    say("\n== GitHub skills (skills CLI)")
    npx = which("npx")
    agents = ["claude-code"] + (["codex"] if CODEX_HOME.exists() or which("codex") else [])
    for src, args, names in GITHUB_SKILLS:
        names = names or args
        missing = [n for n in names if not has_skill(n)]
        label = src.split("github.com/")[1]
        if not missing:
            say(f"  ok  {label}: {len(names)} skills")
            results["skipped"].append(label)
            continue
        if CHECK or not npx:
            say(f"  --  {label}: missing {', '.join(missing)}")
            results["todo"].append(f"skills from {label}" + ("" if npx else " (npx not found: install Node.js)"))
            continue
        code = run([npx, "--yes", "skills", "add", src, "-g", "-a", *agents, "--skill", *args, "--copy", "-y"])
        (results["done"] if code == 0 else results["failed"]).append(label)


def copy_archive_files(archive, source, shared_files, destination):
    prefix, shared = PurePosixPath(source), tuple(PurePosixPath(p) for p in shared_files)
    for entry in archive.infolist():
        if entry.is_dir():
            continue
        path = PurePosixPath(*PurePosixPath(entry.filename).parts[1:])
        if str(prefix) == "." or path.is_relative_to(prefix):
            relative = path if str(prefix) == "." else path.relative_to(prefix)
        elif any(path.is_relative_to(item) for item in shared):
            relative = path
        else:
            continue
        if not relative.parts or ".." in relative.parts or any("\\" in p or ":" in p for p in relative.parts):
            raise ValueError(f"Unsafe archive path: {entry.filename}")
        target = destination.joinpath(*relative.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(entry) as src_file, target.open("wb") as out:
            shutil.copyfileobj(src_file, out)
        if not WINDOWS and (((entry.external_attr >> 16) & 0o111) or relative.suffix == ".sh"):
            target.chmod(0o755)
    if not (destination / "SKILL.md").is_file():
        raise ValueError(f"SKILL.md missing from {source}")


def is_link(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def link_dir(link, target):
    if WINDOWS:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
    else:
        link.symlink_to(target, target_is_directory=True)


def step_pinned():
    say("\n== Pinned video skills (Codex copy, linked for Claude)")
    store, claude_skills = CODEX_HOME / "skills", CLAUDE_HOME / "skills"
    for repo, commit, skills, shared in PINNED:
        marker = f"{repo}@{commit}\n"
        todo = []
        for name, folder in skills.items():
            dest = store / name
            if (dest / ".upstream-revision").is_file() and (dest / ".upstream-revision").read_text(encoding="utf-8") == marker:
                say(f"  ok  {name}")
            elif dest.exists() or is_link(dest):
                say(f"  ok  {name} (already present from elsewhere, kept)")
            else:
                todo.append((name, folder, dest))
        if todo and CHECK:
            for name, _, _ in todo:
                say(f"  --  {name}: missing")
                results["todo"].append(f"skill {name}")
        elif todo:
            say(f"  downloading {repo}@{commit[:12]}")
            if not DRY:
                try:
                    store.mkdir(parents=True, exist_ok=True)
                    with tempfile.TemporaryDirectory(prefix=".kit-", dir=store) as tmp:
                        zip_path = Path(tmp) / "src.zip"
                        with urlopen(f"https://codeload.github.com/{repo}/zip/{commit}", timeout=180) as r, zip_path.open("wb") as f:
                            shutil.copyfileobj(r, f)
                        with ZipFile(zip_path) as archive:
                            for name, folder, dest in todo:
                                staged = Path(tmp) / name
                                copy_archive_files(archive, folder, shared, staged)
                                if name == "adu-motion-video":
                                    subprocess.run(["git", "apply", str(KIT / "patches" / "adu-chrome-viewport.patch")],
                                                   cwd=staged, check=True)
                                (staged / ".upstream-revision").write_text(marker, encoding="utf-8")
                                staged.rename(dest)
                                results["done"].append(name)
                except Exception as error:  # keep going with the other repos
                    results["failed"].append(f"{repo}: {error}")
        for name in skills:
            source, link = store / name, claude_skills / name
            if not source.exists() or link.exists() or is_link(link):
                continue
            if CHECK:
                results["todo"].append(f"link {name} for Claude")
                continue
            say(f"  link {link} -> {source}")
            if not DRY:
                claude_skills.mkdir(parents=True, exist_ok=True)
                link_dir(link, source)


def step_own_skills():
    say("\n== This kit's skills")
    targets = [CLAUDE_HOME / "skills"] + ([CODEX_HOME / "skills"] if CODEX_HOME.exists() else [])
    for name in OWN_SKILLS:
        source = KIT / "skills" / name
        for base in targets:
            dest = base / name
            ours = (dest / ".installed-from").is_file()
            if (dest.exists() or is_link(dest)) and not ours:
                say(f"  ok  {dest} (already present from elsewhere, kept)")
                continue
            if CHECK:
                say(f"  {'ok' if ours else '--'}  {dest}" + ("" if ours else ": missing"))
                if not ours:
                    results["todo"].append(f"skill {name} ({base.parent.name})")
                continue
            say(f"  {'update' if ours else 'copy'} {name} -> {dest}")
            if not DRY:
                if ours:
                    shutil.rmtree(dest)
                base.mkdir(parents=True, exist_ok=True)
                shutil.copytree(source, dest, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store", ".hyperframes"))
                (dest / ".installed-from").write_text(MARK, encoding="utf-8")
            results["done"].append(f"{name} ({base.parent.name})")


def step_extras():
    if "--extras" not in ARGS:
        return
    say("\n== Extras (npm global)")
    npm = which("npm")
    missing = [pkg for pkg, cmd in NPM_EXTRAS if not which(cmd)]
    if not missing:
        say("  ok  " + ", ".join(pkg for pkg, _ in NPM_EXTRAS))
    elif CHECK or not npm:
        results["todo"].append("npm install -g " + " ".join(missing))
    else:
        code = run([npm, "install", "-g", *missing])
        (results["done"] if code == 0 else results["failed"]).append("npm extras")


def step_whisper():
    model = WHISPER_DIR / "ggml-large-v3.bin"
    if model.is_file():
        say("\n== Whisper model\n  ok  ggml-large-v3.bin")
        return
    if "--whisper" not in ARGS:
        results["todo"].append("optional: Whisper model for Burmese transcripts (re-run with --whisper, 3.1 GB)")
        return
    say("\n== Whisper model (3.1 GB)")
    if CHECK:
        results["todo"].append("Whisper model")
        return
    say(f"  downloading {WHISPER_URL}")
    if not DRY:
        WHISPER_DIR.mkdir(parents=True, exist_ok=True)
        part = model.with_suffix(".part")
        with urlopen(WHISPER_URL, timeout=600) as r, part.open("wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        part.rename(model)
        results["done"].append("Whisper large-v3 model")


def step_verify():
    say("\n== HyperFrames CLI")
    cli = CLAUDE_HOME / "skills" / "hyperframes" / "scripts" / "plugin-cli.mjs"
    node = which("node")
    if DRY or not (cli.is_file() and node):
        say("  (skipped: needs node and the hyperframes skill)")
        return
    out = subprocess.run([node, str(cli), "--version"], capture_output=True, text=True, timeout=300)
    line = (out.stdout or out.stderr).strip().splitlines()
    say(f"  {'ok' if out.returncode == 0 else '--'}  hyperframes {line[-1] if line else ''}")


def main():
    if sys.version_info < (3, 9):
        sys.exit("Python 3.9 or newer is needed.")
    mode = "check" if CHECK else "dry run" if DRY else "install"
    say(f"UI motion video kit - {mode} on {platform.system()} ({KIT})")
    if "--skip-tools" in ARGS and not which("git"):
        results["todo"].append("install Git")
    if "--skip-tools" not in ARGS:
        step_tools()
    step_plugins()
    step_github_skills()
    step_pinned()
    step_own_skills()
    step_extras()
    step_whisper()
    step_verify()

    say("\n== Summary")
    for key in ("done", "failed", "todo"):
        for item in results[key]:
            say(f"  {key:7} {item}")
    if not any(results[k] for k in ("done", "failed", "todo")):
        say("  everything is already installed")
    if results["done"] and not CHECK and not DRY:
        say("\nRestart Claude Code (and the desktop app) so it loads the new plugins and skills.")
    sys.exit(1 if results["failed"] else 0)


if __name__ == "__main__":
    main()
