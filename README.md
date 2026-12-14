# 抖音配音样本 · IndexTTS 2

Windows 一键启动的本地配音网页。输入文字，提供一段参考音频，即可生成 WAV。可使用官方 IndexTTS 2 权重，也可加载已有的 IndexTTS 2 微调 GPT 权重。

## 快速开始

1. 安装 [64 位 Python 3.10](https://www.python.org/downloads/release/python-31011/)，安装时保留 Windows Python Launcher。建议留出至少 25 GB 磁盘空间。需要上传非 WAV 格式时，请先安装 FFmpeg 并加入 `PATH`。
2. 在 GitHub 选择 **Code → Download ZIP**，把 ZIP 完整解压到本机。双击解压后的 `start.cmd`。首次运行会创建项目内的 `.venv`，用清华 PyPI 镜像安装 Python 依赖，然后下载 IndexTTS 2 源码和官方模型。首次下载约 9 GB，速度取决于网络。保留目录再运行可复用已有文件，以及大文件中已下载完的分段。
3. 模型加载后会打开 [本地配音网页](http://127.0.0.1:7860/)。输入要朗读的文案，上传一段干净的单人参考音频，点击 **生成配音**。结果可在网页试听、下载，也会保存在项目的 `outputs` 文件夹。使用时请保留启动窗口。

Python 包从[清华 PyPI 镜像](https://mirrors.tuna.tsinghua.edu.cn/help/pypi/)安装。官方权重由 IndexTeam 及 Hugging Face 上的各辅助模型发布方提供。脚本校验下载文件的 SHA-256。网页仅监听 `127.0.0.1`，合成在本机 CPU 上进行，长文案耗时较长。 [IndexTeam 模型页](https://modelscope.cn/models/IndexTeam/IndexTTS-2)

## 使用已有的微调模型

在解压目录创建 `models` 文件夹，将自己的 IndexTTS 2 GPT 微调文件放为 `models\gpt-finetuned.pth`。如果希望网页自动使用某段参考音频，再将该音频放为 `models\reference.wav`。双击 `start.cmd` 后，网页标题会显示「微调版」。未放入微调文件时会加载官方底模，浏览器内仍可上传参考音频。

也可在 PowerShell 指定文件或端口。双引号内请换成自己的路径。

~~~powershell
.\start.cmd --checkpoint "D:\models\my-gpt.pth" --reference "D:\audio\voice.wav"
.\start.cmd --base --port 7862
~~~

如果把本仓库放在已有 `peiying_tts` 目录下，并且它的同级目录有 `index-tts-jarodmica` 和 `.venv-train`，脚本会复用已有安装。也会自动查找该项目当前的微调权重和参考音频。可用 `--fresh` 单独安装。

## 常见问题

- **7860 已在使用**。保留现有应用，用 `.\start.cmd --port 7862` 启动，并访问 [7862 的本地网页](http://127.0.0.1:7862/)。
- **下载失败**。重新运行 `start.cmd`。校验通过的模型和已完成的大文件分段会复用。
- **需要先安装环境**。运行 `.\start.cmd --prepare-only`，准备完成后再双击启动。
- **启动后页面要求参考音频**。上传一段自己的音频，或将 WAV 存为 `models\reference.wav` 后重启。
- **已有 IndexTTS 2.5**。本脚本中的微调 GPT 权重与 IndexTTS 2 配套。已经训练好的 2.5 权重需要使用对应版本的推理程序。

## 上游项目

本仓库包含启动脚本、网页和下载清单。模型和用户音频保存在本地。 [JarodMica 推理分支](https://github.com/JarodMica/index-tts/tree/4e62343587ec6a2663e195b1fe6811d3f44f1d8e) · [IndexTTS 官方项目](https://github.com/index-tts/index-tts) · [模型许可](https://modelscope.cn/models/IndexTeam/IndexTTS-2/file/view/master/LICENSE_ZH.txt)
