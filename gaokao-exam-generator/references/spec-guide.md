# 配置说明

## 目录

1. 顶层结构
2. `paper` 字段
3. `sections` 字段
4. `questions` 字段
5. 最小示例

## 顶层结构

配置文件使用 UTF-8 编码的 YAML，对象结构如下：

```yaml
paper:
  ...
sections:
  - ...
```

## `paper` 字段

常用字段：

- `title`: 试卷标题
- `subject`: 科目
- `subtitle`: 副标题，可为空
- `year`: 年份或考试批次
- `region`: 卷别、地区或风格说明
- `layout_profile`: 版式 profile，可选 `math`、`chinese`、`english`、`standard`。不填时会根据 `subject` 自动推断。
- `security_label`: 卷首密级标识，默认 `绝密★启用前`
- `paper_type`: 试卷类型，如 `A`、`B`
- `paper_pages`: 试卷声明页数。填写后卷首显示该页数；不填时按题量粗略估算。
- `total_score`: 卷面总分
- `duration_minutes`: 考试时长
- `candidate_fields`: 考生信息字段列表，如 `["姓名", "考生号", "考场号", "座位号"]`
- `notices`: 注意事项列表
- `fonts`: 可选字体覆盖，如 `title`, `body`, `emphasis`
- `answer_sheet`: 答题卡配置
- `answer_key`: 参考答案配置
- `ai_guidance`: 给 AI 组卷用的提示元信息，不直接渲染，但会保留在 YAML 中

`answer_sheet` 支持的常用字段：

- `page_size`: 答题卡纸型，默认 `A4`；若需复刻标准样张式三列横版答题卡，使用 `A3_LANDSCAPE`
- `template`: 答题卡模板，默认 `standard`；`gaokao_2024` 会启用 A3 横版、三列答题框、顶部黑色定位块和红色扫描框线
- `objective_columns`: 选择题涂卡区每行多少列
- `objective_groups`: 答题卡选择题区按多少个纵向组排布
- `objective_group_row_gap_mm`: 选择题区每三组构成的一整行之间额外留白，默认 `1`
- `subjective_default_lines`: 主观题默认横线数
- `subjective_line_gap_mm`: 主观题横线间距
- `subjective_style`: 主观题作答区样式，支持 `auto`、`blank`、`lines`；默认 `auto`，数学/理科卷默认空白作答框，英语等默认横线作答区
- `subjective_group_same_type`: 同类型主观题是否按列合并到同一个圆角框内，默认 `true`；启用后每列会优先使用一个圆角框填满该列剩余作答高度
- `essay_grid_cell_mm`: 作文方格边长，默认 `8`；语文作文可用该值控制更接近标准答题卡的格距
- `essay_grid_row_gap_mm`: 作文方格行与行之间的垂直留白，默认 `1.5`
- `essay_full_span`: 作文题是否在 A3 横版答题卡中占满三列，支持 `auto`、`true`、`false`；默认 `auto`，语文 profile 自动启用
- `hard_question_layout`: 难题版式增强开关，支持 `auto`、`true`、`false`；默认 `auto`，当 `paper.ai_guidance.difficulty` 含“难/压轴”等字样时自动启用
- `hard_question_count`: 自动识别为“难题”的主观题数量，默认取最后 2 道主观题
- `hard_question_extra_height_mm`: 难题在默认作答框基础上额外增加的高度，默认 `12`
- `hard_question_numbers`: 显式指定哪些题按“难题加高”处理，可写成列表或逗号分隔题号
- `full_column_question_count`: 自动识别为“压轴题整列作答”的主观题数量，默认取最后 1 道主观题
- `full_column_question_numbers`: 显式指定哪些题独占整列作答，可写成列表或逗号分隔题号
- `fill_blank_show_stem`: 填空题答题卡是否显示题干提示，默认 `false`；不配置时仅显示题号与作答横线
- `admission_digits`: 考生号/准考证号填涂位数，默认 10
- `ocr_guide`: 是否为客观题/主观题区域绘制 OCR 扫描定位黑块，默认 `true`
- `scan_color`: 答题卡扫描引导色，默认 `#c00072`；A3 样张可使用更接近实物的 `#ff2d55`
- `crop_line`: 是否绘制左侧虚线裁切/扫描参考线
- `side_bar`: 是否绘制左侧竖排考生信息引导栏
- `top_code_blocks`: 是否绘制顶部黑色识别块
- `essay_grid`: 作文题是否使用方格作答区。语文 profile 默认开启。

`answer_key` 支持：

- `include_explanations`: 参考答案 PDF 是否包含解析
- `include_rubric`: 参考答案 PDF 是否包含评分参考

## `sections` 字段

每个 section 对应试卷中的一个大题部分。常用字段：

- `title`: 部分标题
- `instruction`: 部分说明
- `question_type`: 默认题型，可选 `choice`、`multiple_choice`、`fill_blank`、`short_answer`、`essay`
- `score_per_question`: 默认每题分值
- `question_count`: 仅生成占位题时可用
- `option_labels`: 选择题选项标签，默认 `A-D`
- `content_hint`: 给 AI 生成题目时使用的知识范围提示
- `questions`: 题目数组

如果同时给了 `question_count` 和 `questions`，以 `questions` 为准。

## `questions` 字段

每道题的常用字段：

- `stem`: 题干
- `score`: 本题分值
- `type`: 覆盖 section 默认题型
- `options`: 选择题选项数组
- `option_labels`: 覆盖本题选项标签
- `subquestions`: 小问数组
- `answer_lines`: 答题卡默认横线数
- `answer_box_height_mm`: 直接指定答题框高度
- `blanks`: 填空题空数
- `note`: 附加说明
- `visuals`: 插图、表格、几何示意图、坐标图等结构化视觉元素
- `answer`: 参考答案。选择题建议填写选项字母，主观题可用列表
- `explanation`: 解析
- `scoring_rubric`: 主观题评分参考列表

文本字段中的公式可直接使用 LaTeX 风格定界符：

- 行内公式：`$...$` 或 `\(...\)`
- 独立公式：`$$...$$` 或 `\[...\]`

PDF 渲染时，英文、数字、字母与常见 ASCII 数学符号会自动切换到 Roman 字体。
公式请优先写成 mathtext 兼容的规范形式，例如 `\frac{1}{2}`、`\sqrt{2}`、`\leq`；不要在公式中使用 `\begin{aligned}`、`\newcommand`、`&`、`\\`。详细说明见 `references/formula-guide.md`。

### `visuals` 字段

`visuals` 是数组，每个元素使用 `type` 指定类型：

```yaml
visuals:
  - type: image
    path: ../assets/my-figure.png
    width_mm: 70
    caption: 插图说明
  - type: geometry
    shape: cube
    width_mm: 56
    height_mm: 42
    caption: 立体几何示意图
  - type: coordinate
    width_mm: 62
    height_mm: 38
    points:
      - {x: 0, y: 1, label: P}
    caption: 函数图像示意坐标系
  - type: table
    headers: [项目, 数据一, 数据二]
    rows:
      - [样例, 12, 18]
    caption: 数据表格
```

当前支持的几何图 `shape` 包括 `cube`、`pyramid`、`cylinder`、`cone`、`sphere`。图片路径相对当前 YAML 文件所在目录解析。

### AI 生成建议

要求 AI 输出 YAML 时，建议明确：

- 每道题必须包含 `stem`、`score`、题型所需字段和 `answer`
- 单项选择题使用 `choice`，必须保证唯一正确答案，并在 `answer` 中写选项字母
- 多项选择题使用 `multiple_choice`，在 `answer` 中写选项字母列表，如 `[A, B, C]`
- 主观题必须包含 `explanation`，较复杂题目补充 `scoring_rubric`
- 需要图形时优先使用 `visuals`，不要把表格或图形塞进纯文本题干
- 语文作文使用 `type: essay` 并设置较大的 `answer_box_height_mm`

## 最小示例

```yaml
paper:
  title: 2026年普通高等学校招生全国统一考试模拟卷
  subject: 数学
  subtitle: 全国卷风格示例
  year: 2026
  region: 全国卷风格
  total_score: 100
  duration_minutes: 90
sections:
  - title: 第I卷 选择题
    instruction: 本部分共 4 小题，每小题 5 分。
    question_type: choice
    score_per_question: 5
    questions:
      - stem: 已知集合 A={1,2,3}，则 A 的元素个数为
        options: ["1", "2", "3", "4"]
  - title: 第II卷 解答题
    instruction: 解答应写出必要步骤。
    question_type: short_answer
    score_per_question: 10
    questions:
      - stem: 已知数列 {an} 满足 a1=1，an+1=an+2，求通项公式。
        answer_lines: 10
```

如果需要一个现成的起点，优先复制 `assets/templates/blank_exam.yaml` 或 `assets/templates/demo_math_exam.yaml`。
