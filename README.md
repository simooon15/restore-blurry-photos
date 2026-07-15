# restore-blurry-photos

> Codex Skill · v1.0

用于修复人物照片中的失焦、人物动态模糊、相机抖动和局部细节缺失。
技能采用“生成式局部重建 + 精确对齐 + 蒙版合成”的工作流，不把普通锐化、降噪或清晰度滤镜当作修复结果。

## 适用场景

- 单人照、合照、毕业照、活动照和连拍照片
- 人物脸部、头发、耳朵、手、衣服或配饰的局部模糊
- 有同一人物清晰参考照片的修复任务

## 核心原则

- 始终使用原始最高分辨率照片作为底图，并保留原图尺寸、构图、方向和背景。
- 每位主题人物独立生成、对齐、制作蒙版和检查。
- 头部补丁覆盖完整头部、可见头发、耳朵、头饰、脖子上部及少量外围环境。
- 头部主体内部保持完全不透明，羽化边缘放在主体外侧的背景或稳定衣物区域。
- 保留人物身份、五官比例、表情、视线、姿势、服装和配饰。
- 不重新生成整张照片，也不覆盖原文件。

## 在 Codex 中使用

安装后，可直接调用：

```text
使用 $restore-blurry-photos 自动修复上传照片中的模糊主题人物，并保留原图尺寸、身份和背景。
```

技能会先读取以下规范，再按顺序执行检查、局部生成、对齐、蒙版合成和输出验证：

- `references/restoration-spec.md`：输入处理、人物识别、模糊判断和身份保护
- `references/patch-and-compositing.md`：补丁生成、关键点对齐、蒙版和遮挡处理
- `references/quality-checklist.md`：100%/200% 检查、失败条件和返工流程

## 辅助脚本

脚本负责输入检查、补丁合成和结果验证；生成式局部补丁需要使用可用的图像编辑工具完成。

### 检查输入

安全解压 ZIP 中的支持图片，读取尺寸、格式、ICC 和 EXIF，并按像素面积选择最高分辨率原图：

```bash
python3 scripts/inspect_input.py input.zip \
  --extract-dir extracted_images \
  --json-out input-report.json
```

### 合成补丁

将已经对齐的补丁按灰度蒙版合成回原图：

```bash
python3 scripts/composite_patch.py \
  --base original.jpg \
  --patch aligned_patch.png \
  --mask composite_mask.png \
  --subject-mask subject_mask.png \
  --x 100 --y 200 \
  --out original_restored.jpg
```

### 验证输出

检查输出尺寸、蒙版主体不透明度、背景变化和补丁清晰度保留情况：

```bash
python3 scripts/verify_output.py \
  --base original.jpg \
  --output original_restored.jpg \
  --patch aligned_patch.png \
  --mask composite_mask.png \
  --subject-mask subject_mask.png \
  --x 100 --y 200 \
  --json-out verification.json
```

## 依赖

辅助脚本需要 Pillow 和 NumPy：

```bash
python3 -m pip install pillow numpy
```

## 输出要求

- 默认命名为 `<原文件名>_restored.jpg`。
- 保持原图宽度、高度、方向和画幅完全一致。
- 使用 JPG 质量 99，或可用的最高质量。
- 尽量保留原始 ICC、EXIF 和拍摄信息。
- 交付前必须在 100% 和 200% 下检查原图、独立补丁和最终成品。

## 目录结构

```text
restore-blurry-photos/
├── SKILL.md
├── agents/openai.yaml
├── references/
│   ├── patch-and-compositing.md
│   ├── quality-checklist.md
│   └── restoration-spec.md
└── scripts/
    ├── composite_patch.py
    ├── inspect_input.py
    └── verify_output.py
```
