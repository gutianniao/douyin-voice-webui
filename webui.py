import argparse
from pathlib import Path
import sys
from uuid import uuid4

import gradio as gr
import torch

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser(description="Start the local IndexTTS 2 WebUI")
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--variant", choices=("base", "finetuned"), required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--threads", type=int, default=10)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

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
        device="cpu",
        use_cuda_kernel=False,
        use_deepspeed=False,
        gpt_checkpoint_path=str(args.checkpoint.resolve()),
    )
    print(f"Loaded checkpoint: {args.checkpoint}", flush=True)
    outputs = ROOT / "outputs"
    outputs.mkdir(exist_ok=True)

    def synthesize(text, uploaded_audio):
        text = (text or "").strip()
        if not text:
            raise gr.Error("请输入配音文案。")
        reference = uploaded_audio or args.reference
        if not reference:
            raise gr.Error("请先上传参考音频。")
        output = outputs / f"{uuid4().hex}.wav"
        engine.infer(spk_audio_prompt=str(reference), text=text, output_path=str(output), num_beams=1)
        return str(output)

    variant = "微调版" if args.variant == "finetuned" else "官方底模"
    title = f"抖音配音样本 · IndexTTS 2 {variant}"
    with gr.Blocks(title=title, analytics_enabled=False) as demo:
        gr.Markdown(f"# {title}")
        with gr.Row():
            with gr.Column():
                text = gr.Textbox(label="配音文案", lines=7, placeholder="输入要朗读的内容")
                label = "参考音频（留空使用默认样本）" if args.reference else "参考音频"
                prompt = gr.Audio(label=label, type="filepath", sources=["upload"])
                button = gr.Button("生成配音", variant="primary")
            result = gr.Audio(label="生成结果", interactive=False)
        button.click(synthesize, inputs=[text, prompt], outputs=result, api_name="synthesize")
    demo.queue(default_concurrency_limit=1)
    demo.launch(server_name="127.0.0.1", server_port=args.port, share=False,
                inbrowser=not args.no_browser, allowed_paths=[str(outputs)])

if __name__ == "__main__":
    main()
