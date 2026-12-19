import argparse
from contextlib import nullcontext
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

import gradio as gr
import torch

ROOT = Path(__file__).resolve().parent
REFERENCE_EMOTION = "跟随参考音频"
# IndexTTS 2 vector order: happy, angry, sad, afraid, disgusted, melancholic, surprised, calm.
EMOTION_PRESETS = {
    "激动": (0.65, 0, 0, 0, 0, 0, 0.35, 0),
    "生气": (0, 1, 0, 0, 0, 0, 0, 0),
    "开心": (1, 0, 0, 0, 0, 0, 0, 0),
    "平静": (0, 0, 0, 0, 0, 0, 0, 1),
    "惊讶": (0, 0, 0, 0, 0, 0, 1, 0),
    "悲伤": (0, 0, 1, 0, 0, 0, 0, 0),
    "低落": (0, 0, 0, 0, 0, 1, 0, 0),
    "害怕": (0, 0, 0, 1, 0, 0, 0, 0),
    "厌恶": (0, 0, 0, 0, 1, 0, 0, 0),
}
DEFAULT_EMOTION_STRENGTH = 0.65
MIN_SPEED, MAX_SPEED = 0.5, 2.0

def main():
    parser = argparse.ArgumentParser(description="Start the local IndexTTS 2 WebUI")
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--variant", choices=("base", "finetuned"), required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--threads", type=int, default=10)
    parser.add_argument("--device", choices=("cpu", "cuda:0"), default="cpu")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if args.device == "cuda:0" and not torch.cuda.is_available():
        parser.error("CUDA is unavailable in this Python environment.")

    sys.path.insert(0, str(args.repo.resolve()))
    from indextts.infer_v2_modded import IndexTTS2

    class LocalIndexTTS2(IndexTTS2):
        @staticmethod
        def _infer_vocab_size(state_dict):
            # UnifiedVoice allocates one extra row beyond the configured vocabulary size.
            rows = IndexTTS2._infer_vocab_size(state_dict)
            return rows - 1 if rows is not None else None

    torch.set_num_threads(args.threads)
    torch.set_num_interop_threads(1)
    model_dir = args.repo.resolve() / "checkpoints"
    engine = LocalIndexTTS2(
        cfg_path=str(model_dir / "config.yaml"),
        model_dir=str(model_dir),
        device=args.device,
        use_cuda_kernel=False,
        use_deepspeed=False,
        gpt_checkpoint_path=str(args.checkpoint.resolve()),
    )
    print(f"Ready on {engine.device} with checkpoint: {args.checkpoint}", flush=True)
    outputs = ROOT / "outputs"
    outputs.mkdir(exist_ok=True)

    def synthesize(text, uploaded_audio, emotion=REFERENCE_EMOTION,
                   strength=DEFAULT_EMOTION_STRENGTH, speed=1.0):
        text = (text or "").strip()
        if not text:
            raise gr.Error("请输入配音文案。")
        reference = uploaded_audio or args.reference
        if not reference:
            raise gr.Error("请先上传参考音频。")
        emo_vector = None
        if emotion != REFERENCE_EMOTION:
            preset = EMOTION_PRESETS.get(emotion)
            if preset is None or not 0 <= strength <= 1:
                raise gr.Error("请选择有效的情绪预设和强度。")
            if strength:
                emo_vector = [weight * strength for weight in preset]
        if not MIN_SPEED <= speed <= MAX_SPEED:
            raise gr.Error("语速倍率须在 0.5 到 2.0 之间。")
        ffmpeg = None
        if speed != 1.0:
            ffmpeg = shutil.which("ffmpeg")
            if ffmpeg is None:
                raise gr.Error("调整语速需要安装 FFmpeg 并将它加入 PATH。")

        output = outputs / f"{uuid4().hex}.wav"
        scratch = TemporaryDirectory(dir=outputs) if ffmpeg else nullcontext(outputs)
        with scratch as directory:
            original = Path(directory) / output.name
            engine.infer(spk_audio_prompt=str(reference), text=text, output_path=str(original),
                         emo_vector=emo_vector, num_beams=1)
            if ffmpeg:
                adjusted = Path(directory) / "adjusted.wav"
                try:
                    subprocess.run(
                        [ffmpeg, "-nostdin", "-v", "error", "-i", str(original), "-af",
                         f"atempo={speed:g}", "-c:a", "pcm_s16le", str(adjusted)],
                        check=True, capture_output=True,
                    )
                except (OSError, subprocess.CalledProcessError) as error:
                    raise gr.Error("语速调整失败，请检查 FFmpeg。") from error
                adjusted.replace(output)
        return str(output)

    variant = "微调版" if args.variant == "finetuned" else "官方底模"
    title = f"抖音配音样本 · IndexTTS 2 {variant}"
    if args.device == "cuda:0":
        title += " · GPU"
    with gr.Blocks(title=title, analytics_enabled=False) as demo:
        gr.Markdown(f"# {title}")
        with gr.Row():
            with gr.Column():
                text = gr.Textbox(label="配音文案", lines=7, placeholder="输入要朗读的内容")
                label = "参考音频（留空使用默认样本）" if args.reference else "参考音频"
                prompt = gr.Audio(label=label, type="filepath", sources=["upload"])
                with gr.Row():
                    emotion = gr.Dropdown([REFERENCE_EMOTION, *EMOTION_PRESETS],
                                          value=REFERENCE_EMOTION, label="配音情绪")
                    strength = gr.Slider(0, 1, value=DEFAULT_EMOTION_STRENGTH, step=0.05,
                                         label="情绪强度", info="仅对情绪预设生效")
                speed = gr.Slider(MIN_SPEED, MAX_SPEED, value=1.0, step=0.05,
                                  label="语速倍率", info="1.00 为原速，调速会保留音高")
                button = gr.Button("生成配音", variant="primary")
            result = gr.Audio(label="生成结果", interactive=False)
        button.click(synthesize, inputs=[text, prompt, emotion, strength, speed], outputs=result, api_name="synthesize")
    demo.queue(default_concurrency_limit=1)
    demo.launch(server_name="127.0.0.1", server_port=args.port, share=False,
                inbrowser=not args.no_browser, allowed_paths=[str(outputs)])

if __name__ == "__main__":
    main()
