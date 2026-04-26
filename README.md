# 高考试卷生成技能

> 支持作为SKILL调用或手动使用，作为SKILL使用，将`gaokao-exam-generator`放入你的Agent的skills文件夹内或直接导入。

一个面向高考风格试卷场景的 PDF 生成工具技能。通过 YAML 描述试卷结构、题型、分值、视觉元素与参考答案，再输出可打印的试卷、答题卡和参考答案文件。


> 生成结果是“高考风格试卷”，不是官方试卷版式复刻。如需贴近某个地区或年份的真题样式，请基于模板继续微调。

## 特性

- 从 YAML 生成 `exam-paper.pdf`、`answer-sheet.pdf`、`reference-answers.pdf`、`reference-answers.json` 和 `bundle-summary.json`
- 内置数学、语文、英语和空白模板，支持快速起卷
- 支持 `choice`、`multiple_choice`、`fill_blank`、`short_answer`、`essay` 等题型
- 支持 `visuals` 插入图片、几何图、坐标图和表格
- 支持公式渲染与常见 AI LaTeX 写法兼容
- 支持首次运行自动自举 `.venv` 运行环境
- 同时适合人工编写 YAML 和 AI 自动组卷工作流


## 快速使用

```powershell
cd gaokao-exam-generator
python scripts/install_deps.py
python scripts/validate_exam_spec.py --spec assets/templates/demo_math_exam.yaml
python scripts/generate_exam_bundle.py --spec assets/templates/demo_math_exam.yaml --output-dir output/demo
```

生成完成后，默认会在你指定的输出目录中得到：

- `exam-paper.pdf`
- `answer-sheet.pdf`
- `reference-answers.pdf`
- `reference-answers.json`
- `bundle-summary.json`

## 工作流

### 1. 选择起点

- 需要快速生成配置骨架：运行 `scripts/create_exam_spec.py`
- 已有明确结构：直接编辑 YAML
- 只想基于现成模板改写：从 `assets/templates/` 开始

### 2. 校验配置

```powershell
python scripts/validate_exam_spec.py --spec assets/templates/demo_math_exam.yaml
```

### 3. 生成试卷套件

```powershell
python scripts/generate_exam_bundle.py --spec assets/templates/demo_math_exam.yaml --output-dir output/demo
```

## 模板列表

- `gaokao-exam-generator/assets/templates/blank_exam.yaml`：空白模板
- `gaokao-exam-generator/assets/templates/demo_math_exam.yaml`：数学示例
- `gaokao-exam-generator/assets/templates/gaokao_chinese_exam.yaml`：语文风格模板
- `gaokao-exam-generator/assets/templates/gaokao_english_exam.yaml`：英语风格模板

也可以通过交互式脚本生成 YAML：

```powershell
python scripts/create_exam_spec.py --preset gaokao-math --output work/math.yaml
python scripts/create_exam_spec.py --preset gaokao-chinese --output work/chinese.yaml
python scripts/create_exam_spec.py --preset gaokao-english --output work/english.yaml
```

## 规范

- `gaokao-exam-generator/references/spec-guide.md`：字段与结构说明
- `gaokao-exam-generator/references/style-guide.md`：版式与风格说明
- `gaokao-exam-generator/references/formula-guide.md`：公式写法约束
- `gaokao-exam-generator/references/ai-generation-guide.md`：AI 组卷提示建议

## Skill Packaging

这个仓库中的 `gaokao-exam-generator/` 同时是一个可分发的 skill 目录：

- `SKILL.md` 提供给智能体使用
- `agents/openai.yaml` 提供 UI 元数据
- `assets/`、`references/`、`scripts/` 分别承载模板、参考资料和执行脚本


## 注意事项

如果要贡献代码：
- 中文内容请统一使用 UTF-8 编码保存
- 仓库不提交 `.venv`、`output/`、`tmp/`、`.python-packages/`、`__pycache__/` 等运行产物
- CREATED BY ALKY
