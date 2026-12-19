# 抖音配音样本 · IndexTTS 2

本地配音网页，支持官方 IndexTTS 2 和自备的 GPT 微调权重。生成后可试听、下载 WAV，也可以用附带的转写脚本生成 SRT。

## 在 Mac 上接着编辑

~~~sh
git clone https://github.com/gutianniao/douyin-voice-webui.git
cd douyin-voice-webui
git switch -c your-feature
~~~

用编辑器打开仓库目录。网页和情绪预设在 `webui.py`，环境准备与模型下载在 `bootstrap.py`，字幕导出在 `wav_to_srt.py`。

### 在 Apple Silicon Mac 上启动

用原生 arm64 终端和 Python 3.10。下面的命令使用 Homebrew 安装 Python 和音频解码工具。

~~~sh
brew install python@3.10 ffmpeg
./start.sh
~~~

脚本在仓库内创建 `.venv`，从清华 PyPI 镜像安装依赖，再下载推理代码和模型。这套启动配置在 Mac 上选择 CPU。Intel Mac 可以继续编辑，当前 PyTorch 2.8 依赖集的 macOS 启动目标是 Apple Silicon。

## 在 Windows 上启动

安装 [64 位 Python 3.10](https://www.python.org/downloads/release/python-31011/)，保留 Windows Python Launcher。克隆仓库或解压 GitHub ZIP，双击 `start.cmd`。需要处理非 WAV 格式时，安装 FFmpeg 并加入 `PATH`。

装过本项目的 Windows 电脑，如果仓库同级有 `index-tts-jarodmica` 和 `.venv-train`，启动时会复用该环境。已有配套 CUDA 环境 `.venv-gpu` 时可以运行 `.\start.cmd --device cuda:0 --port 7862`。使用 `--fresh` 可以建立独立的 CPU 环境。

## 生成配音

模型加载后打开 [本地配音网页](http://127.0.0.1:7860/)。填入文案、选取参考音频，点击「生成配音」。默认情绪跟随参考音频，也可以选激动、生气、开心、平静、惊讶、悲伤等预设。情绪强度默认 0.65，仅在选中预设时生效。语速倍率支持 0.50× 至 2.00×，默认 1.00×。使用其他倍率时，请安装 FFmpeg 并将它加入 PATH。导出的 WAV 会保留原音高。输出保存在 `outputs/`。

首次完整下载约 9 GB，建议预留 25 GB 磁盘空间。下载中断时重新运行启动脚本即可复用已完成的文件和分段。端口占用时可加 `--port 7862`。只准备环境时可加 `--prepare-only`。

## 在另一台电脑上使用同一微调音色

把原电脑上的 IndexTTS 2 GPT 微调权重和对应的参考录音复制到仓库内的 `models/` 目录，再运行所在系统的启动脚本。

- `models/gpt-finetuned.pth` 是微调权重。未提供时，启动脚本会准备官方底模。
- `models/reference.wav` 是可选的默认参考音频。也可以在网页上传。

~~~sh
./start.sh --checkpoint /path/to/gpt-finetuned.pth --reference /path/to/reference.wav
~~~

公开仓库包含可编辑源代码和模型下载清单。微调权重、参考录音和生成文件通过本地文件传输迁移。

## 从 WAV 导出字幕

启动脚本准备好 `.venv` 后，先安装可选字幕依赖。macOS 命令如下。Windows 使用 `.\.venv\Scripts\python.exe` 运行对应命令。

~~~sh
.venv/bin/python -m pip install --index-url https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple -r requirements-srt.txt
.venv/bin/python wav_to_srt.py "/path/to/audio.wav"
~~~

字幕保存为 WAV 旁的 UTF-8 同名 `.srt`。省略 WAV 路径时，转换 `outputs/` 中最新的 WAV。首次使用时，脚本会按需下载 Whisper 权重。默认识别中文，英文可加 `--language en`。

## 上游项目

[JarodMica 推理分支](https://github.com/JarodMica/index-tts/tree/4e62343587ec6a2663e195b1fe6811d3f44f1d8e) · [IndexTTS 官方项目](https://github.com/index-tts/index-tts) · [模型许可](https://modelscope.cn/models/IndexTeam/IndexTTS-2/file/view/master/LICENSE_ZH.txt)
