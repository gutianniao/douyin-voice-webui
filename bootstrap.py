import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
DATA = ROOT / ".runtime"
PYPI = "https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple"
PART_SIZE = 64 * 1024 * 1024
WINDOWS = os.name == "nt"
CURL = "curl.exe" if WINDOWS else "curl"
VENV_BIN = "Scripts" if WINDOWS else "bin"
PYTHON_NAME = "python.exe" if WINDOWS else "python"

def command(*args, **kwargs):
    return subprocess.run([os.fspath(arg) for arg in args], check=True, **kwargs)

def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(2**20), b""):
            digest.update(block)
    return digest.hexdigest()

def size_matches(path, size):
    return path.is_file() and path.stat().st_size == size

def download_range(urls, path, start, stop):
    size = stop - start + 1
    if size_matches(path, size):
        return
    temporary = path.with_suffix(".part")
    for url in urls:
        result = subprocess.run(
            [CURL, "-fsSL", "--retry", "3", "--retry-delay", "2",
             "--connect-timeout", "15", "--max-time", "180", "--speed-time", "35",
             "--speed-limit", "8192", "--range", f"{start}-{stop}", "--max-filesize", str(size),
             "--output", str(temporary), "--write-out", "%{http_code}", url],
            text=True, stdout=subprocess.PIPE,
        )
        if result.returncode == 0 and result.stdout == "206" and size_matches(temporary, size):
            temporary.replace(path)
            return
    raise RuntimeError(f"Download stalled at byte range {start}-{stop}. Rerun the launcher to resume.")

def fetch_file(directory, entry):
    target = directory / entry["path"]
    size = entry["size"]
    if size_matches(target, size):
        return
    print(f"Downloading {entry['path']} ({size / 1024**2:.1f} MiB)", flush=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".download")
    parts = []
    if size > PART_SIZE:
        folder = DATA / "parts" / entry["sha256"]
        folder.mkdir(parents=True, exist_ok=True)
        parts = [(folder / f"{start}.complete", start, min(start + PART_SIZE, size) - 1)
                 for start in range(0, size, PART_SIZE)]
        with ThreadPoolExecutor(max_workers=6) as pool:
            jobs = [pool.submit(download_range, entry["urls"], *part) for part in parts]
            for job in jobs:
                job.result()
        with temporary.open("wb") as output:
            for part, _, _ in parts:
                with part.open("rb") as source:
                    shutil.copyfileobj(source, output, length=2**20)
    else:
        for url in entry["urls"]:
            result = subprocess.run([CURL, "-fsSL", "--retry", "3", "--connect-timeout", "15",
                                     "--max-time", "180", "--output", str(temporary), url])
            if result.returncode == 0 and size_matches(temporary, size):
                break
    if not size_matches(temporary, size) or sha256(temporary) != entry["sha256"]:
        for part, _, _ in parts:
            part.unlink(missing_ok=True)
        temporary.unlink(missing_ok=True)
        raise RuntimeError(f"Size or SHA-256 check failed for {entry['path']}. Rerun the launcher to retry.")
    temporary.replace(target)
    for part, _, _ in parts:
        part.unlink()

def prepare_source(revision):
    repo = DATA / "upstream" / f"index-tts-{revision}"
    stamp = repo / ".source-complete"
    if stamp.is_file() and (repo / "indextts/infer_v2_modded.py").is_file():
        return repo
    repo.parent.mkdir(parents=True, exist_ok=True)
    archive = DATA / f"jarodmica-{revision}.zip"
    if not archive.is_file():
        print("Downloading JarodMica IndexTTS source...", flush=True)
        temporary = archive.with_suffix(".download")
        command(CURL, "-fLsS", "--retry", "3", "--connect-timeout", "15", "--max-time", "900",
                "--output", temporary, f"https://codeload.github.com/JarodMica/index-tts/zip/{revision}")
        with zipfile.ZipFile(temporary) as source:
            expected = f"{repo.name}/indextts/infer_v2_modded.py"
            if expected not in source.namelist():
                raise RuntimeError("The upstream archive is missing the inference module.")
        temporary.replace(archive)
    with zipfile.ZipFile(archive) as source:
        source.extractall(repo.parent)
    if not (repo / "indextts/infer_v2_modded.py").is_file():
        raise FileNotFoundError(repo / "indextts/infer_v2_modded.py")
    stamp.write_text(revision, encoding="ascii")
    return repo

def prepare_python():
    venv = ROOT / ".venv"
    python = venv / VENV_BIN / PYTHON_NAME
    uv = python.with_name("uv.exe" if WINDOWS else "uv")
    new_venv = not python.is_file()
    if new_venv:
        command(sys.executable, "-m", "venv", venv)
    env = {name: value for name, value in os.environ.items() if not name.upper().startswith(("PIP_", "UV_"))}
    env.pop("PYTHONHOME", None)
    env.update(VIRTUAL_ENV=str(venv), PATH=str(python.parent) + os.pathsep + env.get("PATH", ""),
               PIP_CONFIG_FILE=os.devnull, PIP_REQUIRE_VIRTUALENV="1", UV_NO_CONFIG="1",
               UV_CACHE_DIR=str(DATA / "uv-cache"), UV_LINK_MODE="copy")
    if not uv.is_file():
        command(python, "-m", "pip", "--disable-pip-version-check", "install", "--index-url", PYPI,
                "uv==0.12.17", env=env)
    requirements = ROOT / "requirements.txt"
    stamp = DATA / "installed-requirements"
    signature = sha256(requirements)
    if new_venv or not stamp.is_file() or stamp.read_text(encoding="ascii") != signature:
        command(uv, "pip", "install", "--python", python, "--no-sources", "--default-index", PYPI,
                "-r", requirements, env=env)
        command(uv, "pip", "check", "--python", python, env=env)
        stamp.write_text(signature, encoding="ascii")
    return python

def assets(model_dir, checkpoint, manifest, reuse):
    entries = [entry for entry in manifest["index_tts_2"] if entry["path"] != "gpt.pth" or checkpoint is None]
    cache = model_dir / "hf_cache"
    groups = []
    for repo, info in manifest["auxiliary"].items():
        repo_cache = cache / ("models--" + repo.replace("/", "--"))
        snapshot = repo_cache / "snapshots" / info["revision"]
        groups.append((snapshot, info["files"]))
        if not reuse:
            ref = repo_cache / "refs/main"
            ref.parent.mkdir(parents=True, exist_ok=True)
            ref.write_text(info["revision"], encoding="ascii")
    for folder, files in [(model_dir, entries), *groups]:
        for entry in files:
            if reuse:
                if not size_matches(folder / entry["path"], entry["size"]):
                    raise RuntimeError(f"Existing install is missing {entry['path']}. Rerun with --fresh to install a separate copy.")
            else:
                fetch_file(folder, entry)

def read_local_reference(run):
    summary = run / "dataset_summary.json"
    if summary.is_file():
        path = Path(json.loads(summary.read_text(encoding="utf-8"))["reference_audio"])
        return path if path.is_file() else None
    return None

def main():
    parser = argparse.ArgumentParser(description="Install and launch the local Douyin voice sample WebUI.")
    parser.add_argument("--checkpoint", type=Path, help="Local fine-tuned IndexTTS 2 GPT checkpoint")
    parser.add_argument("--reference", type=Path, help="Default local reference recording")
    parser.add_argument("--base", action="store_true", help="Use the official GPT weights")
    parser.add_argument("--fresh", action="store_true", help="Create a separate runtime even alongside an existing install")
    parser.add_argument("--prepare-only", action="store_true", help="Prepare the environment without starting the WebUI")
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser automatically")
    parser.add_argument("--port", type=int, default=7860)
    parser.add_argument("--threads", type=int, default=10)
    parser.add_argument("--device", choices=("cpu", "cuda:0"), default="cpu",
                        help="Use cuda:0 with the adjacent Windows .venv-gpu installation")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.threads < 1:
        parser.error("--port must be 1–65535 and --threads must be positive")
    if args.base and args.checkpoint:
        parser.error("--base and --checkpoint are mutually exclusive")
    if sys.platform == "darwin" and platform.machine() != "arm64":
        parser.error("macOS inference requires native Apple Silicon Python for PyTorch 2.8. The source can be edited on any Mac.")
    if sys.version_info[:2] != (3, 10):
        parser.error("Install and use Python 3.10 for this dependency set.")
    if shutil.which(CURL) is None:
        parser.error("curl is required to download the source and models.")
    DATA.mkdir(exist_ok=True)

    manifest = json.loads((ROOT / "model-files.json").read_text(encoding="utf-8"))
    run = ROOT.parent / "finetune/zheda-mao"
    parent_repo = ROOT.parent / "index-tts-jarodmica"
    env_name = ".venv-gpu" if args.device == "cuda:0" else ".venv-train"
    parent_python = ROOT.parent / env_name / VENV_BIN / PYTHON_NAME
    reuse = (WINDOWS and not args.fresh and parent_python.is_file()
             and (parent_repo / "indextts/infer_v2_modded.py").is_file())
    if args.device == "cuda:0" and not reuse:
        parser.error("CUDA requires the adjacent Windows IndexTTS 2 installation and .venv-gpu.")

    checkpoint = args.checkpoint
    if checkpoint is None and not args.base:
        candidates = [ROOT / "models/gpt-finetuned.pth"]
        if reuse:
            candidates.append(run / "checkpoints/gpt-finetuned.pth")
        checkpoint = next((file for file in candidates if file.is_file()), None)
    reference = args.reference
    if reference is None:
        local = ROOT / "models/reference.wav"
        reference = local if local.is_file() else read_local_reference(run) if reuse else None
    for path in (checkpoint, reference):
        if path and not path.is_file():
            parser.error(f"File not found: {path}")

    if reuse:
        print("Using the adjacent IndexTTS 2 installation.", flush=True)
        python, repo = parent_python, parent_repo
    else:
        python = prepare_python()
        repo = prepare_source(manifest["jarodmica_commit"])
    model_dir = repo / "checkpoints"
    assets(model_dir, checkpoint, manifest, reuse)
    if args.prepare_only:
        print(f"Ready: {python}", flush=True)
        return

    if checkpoint is None:
        checkpoint = model_dir / "gpt.pth"
    env = os.environ.copy()
    env.update(HF_HOME=str(DATA / "huggingface"), HF_HUB_CACHE=str(model_dir / "hf_cache"), HF_HUB_OFFLINE="1",
               NLTK_DATA=str(DATA / "nltk"), GRADIO_TEMP_DIR=str(DATA / "gradio"),
               MPLCONFIGDIR=str(DATA / "matplotlib"), GRADIO_ANALYTICS_ENABLED="False", PYTHONIOENCODING="utf-8")
    options = ["--repo", repo, "--checkpoint", checkpoint.resolve(), "--port", str(args.port),
               "--threads", str(args.threads), "--device", args.device,
               "--variant", "base" if checkpoint == model_dir / "gpt.pth" else "finetuned"]
    if reference:
        options.extend(["--reference", reference.resolve()])
    if args.no_browser:
        options.append("--no-browser")
    command(python, "-u", ROOT / "webui.py", *options, cwd=repo, env=env)

if __name__ == "__main__":
    main()
