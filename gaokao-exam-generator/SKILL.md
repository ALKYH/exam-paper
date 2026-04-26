---
name: gaokao-exam-generator
description: 生成高考风格的试卷 PDF、答题卡 PDF 与参考答案文件。适用于需要基于 YAML 模板或交互式脚本快速组卷、校验试卷结构、输出 A4 或 A3 考试文档的场景；当请求涉及高考风格排版、答题卡布局、考试模板、试卷 YAML 配置，或先采集出题要求再生成 PDF 时使用此技能。
---

# 高考试卷生成

按“收集需求 -> 形成 YAML -> 校验配置 -> 生成 PDF 套件”的顺序工作。优先让 AI 或用户先明确试卷结构、题型和输出要求，再调用脚本生成文件。

## 工作流

### 1. 收集试卷需求

优先确认这些信息：

- 科目、年份、地区或卷别风格
- 试卷标题、副标题、时长、总分
- 题型结构、题量、分值
- 内容范围、难度、是否需要原创题
- 输出目录与文件命名

如果用户只说“生成一份高考风格试卷”，优先给出精简选项，而不是一次性追问太多细节。

### 2. 选择配置方式

- 需要快速起稿：运行 `scripts/create_exam_spec.py`
- 已有明确结构：直接编辑 YAML
- 需要从现成模板改写：使用 `assets/templates/`

若用户希望 AI 直接组卷，优先让 AI 产出完整 YAML，再运行校验和生成脚本。

### 3. 先校验，再生成

```powershell
python scripts/validate_exam_spec.py --spec <配置文件>
python scripts/generate_exam_bundle.py --spec <配置文件> --output-dir <输出目录>
```

默认输出通常包括：

- `exam-paper.pdf`
- `answer-sheet.pdf`
- `reference-answers.pdf`
- `reference-answers.json`
- `bundle-summary.json`

### 4. 依赖与运行环境

首次使用前可先运行：

```powershell
python scripts/install_deps.py
```

- `create_exam_spec.py`、`validate_exam_spec.py`、`generate_exam_bundle.py` 支持首次运行时自动创建 `.venv`
- 不要依赖或分发 `.python-packages` 之类的本地运行产物
- 文档和示例中使用相对路径，不要写本机绝对路径

## 常用资源

### 模板

- `assets/templates/blank_exam.yaml`
- `assets/templates/demo_math_exam.yaml`
- `assets/templates/gaokao_chinese_exam.yaml`
- `assets/templates/gaokao_english_exam.yaml`

### 参考资料

- `references/spec-guide.md`
- `references/style-guide.md`
- `references/formula-guide.md`
- `references/ai-generation-guide.md`

## YAML 编写要求

- 所有中文内容使用 UTF-8 保存
- 使用 `paper` 定义卷面信息、版式和答题卡配置
- 使用 `sections` 定义大题结构
- 选择题提供 `options`
- 填空题可提供 `blanks`、`answer_lines`
- 解答题和作文题可提供 `subquestions`、`answer_lines` 或 `answer_box_height_mm`
- 若只给出 `question_count` 而未写 `questions`，脚本会自动补占位题目

## 公式与排版要求

- 优先使用 mathtext 兼容写法，如 `\\frac{...}{...}`、`\\sqrt{...}`、`\\leq`
- 不要使用完整 LaTeX 环境写法，如 `\\begin{aligned}`、`\\newcommand`
- 中文自然语言放在公式定界符外，只把符号表达式放进 `$...$` 或 `$$...$$`
- 如需详细约束，读取 `references/formula-guide.md`

## 输出标准

输出应尽量贴近高考风格参考模板，通常包括：

- A4 试卷
- 独立答题卡
- 标准化考生信息区
- 客观题填涂区与主观题作答区

这是高考风格参考模板，不是官方版式复刻。若用户要求高度贴近某地真题，先明确当前输出属于参考样式，再基于用户给定样张继续调整。
