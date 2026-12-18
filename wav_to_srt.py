import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile


ROOT = Path(__file__).resolve().parent


def milliseconds(timestamp):
    hours, minutes, rest = timestamp.split(":")
    seconds, fraction = rest.split(",")
    return ((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(fraction)


def render_srt(cues):
    blocks = []
    previous_end = "00:00:00,000"
    for start, end, text in cues:
        start = max(start, previous_end, key=milliseconds)
        text = text.strip().replace("-->", "->")
        letters = sum(char.isalnum() for char in text)
        # Tiny gaps can be reported with a long hallucinated caption near the end.
        if not text or milliseconds(end) - milliseconds(start) < max(100, 40 * letters):
            continue
        blocks.append(f"{len(blocks) + 1}\n{start} --> {end}\n{text}\n\n")
        previous_end = end
    return "".join(blocks)


def main():
    parser = argparse.ArgumentParser(description="Convert WAV speech into timestamped SRT subtitles.")
    parser.add_argument("audio", nargs="*", type=Path, help="WAV files. Uses the latest output if omitted.")
    parser.add_argument("--model", choices=("large-v3-turbo", "tiny"), help="Default: use the best available local model")
    parser.add_argument("--language", default="zh", help="Spoken language, e.g. zh or en")
    args = parser.parse_args()

    inputs = args.audio
    if not inputs:
        latest = max((ROOT / "outputs").glob("*.wav"), key=lambda path: path.stat().st_mtime_ns, default=None)
        if latest is None:
            parser.error("No WAV outputs found. Pass a WAV path on the command line.")
        inputs = [latest]
    inputs = [path.resolve() for path in inputs]
    for audio in inputs:
        if not audio.is_file() or audio.suffix.lower() != ".wav":
            parser.error(f"Expected an existing WAV file: {audio}")

    pending = [audio for audio in dict.fromkeys(inputs) if not audio.with_suffix(".srt").exists()]
    if not pending:
        for audio in inputs:
            print(f"Existing subtitle: {audio.with_suffix('.srt')}", flush=True)
        return

    cache = Path.home() / ".cache" / "whisper"
    names = (args.model,) if args.model else ("large-v3-turbo", "tiny")
    model_path = next((cache / f"{name}.pt" for name in names if (cache / f"{name}.pt").is_file()), None)
    model_name = args.model or "tiny"
    import torch
    import whisper
    from whisper.utils import WriteSRT

    torch.set_num_threads(8)
    torch.set_num_interop_threads(1)
    print(f"Loading Whisper {model_path.stem if model_path else model_name} (CPU)...", flush=True)
    model = whisper.load_model(str(model_path) if model_path else model_name, device="cpu")

    for audio in pending:
        print(f"Transcribing {audio.name}...", flush=True)
        result = model.transcribe(str(audio), language=args.language, task="transcribe",
                                  word_timestamps=True, fp16=False, verbose=None)
        subtitles = WriteSRT(str(audio.parent)).iterate_result(
            result, max_line_width=20, max_line_count=1)
        content = render_srt(subtitles)
        if not content:
            raise RuntimeError(f"No speech recognized in {audio.name}")
        destination = audio.with_suffix(".srt")
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                dir=destination.parent, suffix=".srt.tmp", delete=False) as stream:
            temporary = Path(stream.name)
            try:
                stream.write(content)
            except Exception:
                stream.close()
                temporary.unlink(missing_ok=True)
                raise
        temporary.replace(destination)
        print(f"Saved: {destination}", flush=True)

if __name__ == "__main__":
    main()
