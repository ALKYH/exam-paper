# 排版风格说明

## 目标风格

本技能输出的是“中国高考试卷风格参考模板”，强调下面几点：

- A4 单栏排版
- 试卷页参考真实高考卷：左上密级、居中标题、居中科目、右侧试卷类型、正文注意事项
- 题型分区清晰，题号连续
- 试卷正文默认使用 2.5 厘米上下左右等边距
- 正文默认按五号字（10.5pt）和 1.5 倍行距排版
- 答题卡参考扫描卡样式：A3 横版三列答题框、红色边框、顶部黑色识别块、条形码区、缺考标记、客观题填涂区和主观题作答框
- 答题区域默认带 OCR 扫描定位黑块，便于后续识别或裁切

## 字体建议

默认策略：

- 试卷标题：黑体，小二号（18pt）
- 正文：宋体，五号（10.5pt），1.5 倍行距
- 分区标题与强调文字：黑体或宋体加粗风格
- 英文和数字：优先 Times New Roman；缺失时随系统字体回退
- 数学公式：优先使用传统衬线数学字体渲染，保持与 Times 风格正文协调

如果机器字体环境特殊，可在 YAML 中补充：

```yaml
paper:
  fonts:
    title: simhei.ttf
    body: simsun.ttc
    emphasis: simhei.ttf
    english: times.ttf
```

## 试卷生成建议

- 题干尽量控制为规范书面语。
- 选择题选项长度相差不要过大，否则视觉会不均衡。
- 数学、物理等理科卷可使用 `layout_profile: math`，题区层级建议为“单项选择题、多项选择题、填空题、解答题”。
- 单项选择题使用 `question_type: choice`；多项选择题使用 `question_type: multiple_choice`。
- 语文卷可使用 `layout_profile: chinese`，作文题建议配置为 `essay`，答题卡会默认使用方格作答区。
- 英语卷可使用 `layout_profile: english`，客观题较多时建议将 `answer_sheet.objective_columns` 设为 5。
- 解答题可用 `subquestions` 表示第 1 问、第 2 问。
- 立体几何、函数图像、插图和数据表请使用 `visuals`，避免用空格和文本模拟图形。
- 每道题建议提供 `answer`；主观题建议补充 `explanation` 和 `scoring_rubric`，生成器会输出参考答案 PDF/JSON。
- 若用户需要“只出结构不出内容”，保留占位题即可。
- 若用户要 AI 自动出题，先在 YAML 里补完整题干和选项，再导出 PDF。
- 公式中只放符号表达式，中文提示语尽量写在公式外。
- 优先使用 `\frac`、`\sqrt`、`\sin`、`\cos`、`\lim` 等 mathtext 兼容命令，避免完整 LaTeX 环境。

## 答题卡生成建议

- 若要贴近标准高考答题卡样张，设置 `answer_sheet.page_size: A3_LANDSCAPE` 与 `answer_sheet.template: gaokao_2024`，答题卡会按 A3 横版两页、三列大作答区输出。
- 选择题尽量使用统一选项数。
- 客观题较多时使用 `answer_sheet.objective_groups` 控制选择题区纵向分组。
- 选择题区每三组构成一整行；若需要版面更舒展，可通过 `answer_sheet.objective_group_row_gap_mm` 适度增加组行之间的留白。
- 主观题通过 `answer_lines` 或 `answer_box_height_mm` 控制作答空间。
- 数学、物理、化学等理科卷默认使用传统空白大题作答框；如确需横线样式，可设置 `answer_sheet.subjective_style: lines`。
- 默认会将连续的同类型主观题按列合并到同一个圆角框内，并让圆角框填满该列剩余可用高度；如需逐题单独框出，可设置 `answer_sheet.subjective_group_same_type: false`。
- 语文作文题建议使用 `essay_grid: true`、`essay_grid_cell_mm: 8`、`essay_grid_row_gap_mm: 1.5`，并在 A3 横版答题卡中启用 `essay_full_span: true`，让作文格以三列方格列表形式占满一页。
- 作文格应表现为“多行方格列表”而不是整块连通网格；每一行内部是连续方格，行与行之间留出稳定间距。
- 偏难、很难、极难等卷子建议开启难题增强布局：最后 2 道主观题适当加高，最后 1 道压轴题独占整列；可用 `hard_question_count`、`hard_question_extra_height_mm`、`full_column_question_count` 微调。
- 如果需要精确控制，不必依赖自动识别，可直接配置 `hard_question_numbers` 和 `full_column_question_numbers`，或在题目 `note` 中写明“难题”“压轴题”“整列作答”等标记。
- 填空题答题卡默认不回显题干；只有在需要提示原文时再设置 `answer_sheet.fill_blank_show_stem: true`。
- OCR 识别需要更明显时，保留 `ocr_guide: true`、`top_code_blocks: true` 和 `crop_line: true`。
- 大作文、长证明题建议直接给 `answer_box_height_mm`，这样版式更稳定。
- 分值与题量变化较大时，先跑 `validate_exam_spec.py` 检查总分与题型统计。

## 适用边界

该模板适合：

- 模拟考试
- 学校内部命题
- 练习卷
- AI 自动组卷

如果用户提供了某地官方真题扫描件并要求高度还原，应把当前模板作为基础版，再根据样张逐页微调。
