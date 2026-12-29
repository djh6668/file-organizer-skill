# 电脑文件整理大师 v1.3.0

下载目录里，画着山的海报应该放进风景还是展板？这个 Windows 本地工具先生成离线预览，让你看大图、改分类，再决定哪些文件纳入计划。可独立启动，也可由 Codex 读取 [Skill 操作说明](file-organizer/SKILL.md)。

## 安装

下载源码并解压到待整理目录以外的独立文件夹。建议 Windows 11、64 位 Python 3.12。在项目根目录打开 PowerShell，先安装依赖。仓库不包含运行库和模型。

```powershell
python -m pip install -r requirements.txt --target lib
```

如需图片和文档语义建议，请先查看 [CLIP](https://huggingface.co/Xenova/clip-vit-base-patch32) 和 [多语言 MiniLM](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2) 的使用条款，再在全新目录运行以下命令下载固定版本。脚本在本地加载时检查 SHA-256，校验值见 [local_ai.py](file-organizer/scripts/local_ai.py)。OCR 需要相应的 Windows 语言组件。缺少依赖或模型会影响识别，请检查预览中的提示。

```powershell
New-Item -ItemType Directory models -ErrorAction Stop
$clip = "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523"
$text = "https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/2c4055b12046f11709e9df2c122e59ffbdc2f900"
Invoke-WebRequest "$clip/tokenizer.json" -OutFile models/tokenizer.json
Invoke-WebRequest "$clip/onnx/model_quantized.onnx" -OutFile models/model_quantized.onnx
Invoke-WebRequest "$text/tokenizer.json" -OutFile models/text_tokenizer.json
Invoke-WebRequest "$text/onnx/model_quantized.onnx" -OutFile models/text_model_quantized.onnx
```

## 第一次使用

1. 先把一个只含几张测试图片的文件夹拖到「一键预览.cmd」上。直接双击会扫描系统登记的下载目录。启动器优先使用本机 Codex Python，如遇版本不匹配，可用安装依赖时的解释器执行 `python -X utf8 -B launch.py "D:\示例素材"`。
2. 只扫描顶层普通文件。在图片画廊点击缩略图查看大图，改分类后单独检查「纳入整理」。模型无法知道文件的实际用途。
3. 生成选择清单并复制完整 JSON，在关闭页面前另存。清单还需交给 preview 生成计划。看到具体路径、核对范围并备份后，再决定是否单独授权移动。启动器本身不会移动或删除源文件。
4. private 下的 HTML 内嵌文件名和图片，留在本机。切勿上传预览、计划或日志。分享时可另用 audit 生成脱敏报告并自行复核。

```powershell
# 完整测试需要上述依赖和四个模型文件。
python -X utf8 -B -m unittest test_v12 test_v13
```

一次只读样本中，90 个顶层文件有 39 个默认勾选、26 个待复核、21 个受保护、4 个跳过。这组数字描述处理状态，不能推算分类准确率。

小工具研究所 · 开发与文档使用了 AI 辅助。

