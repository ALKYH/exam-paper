# AI 组卷提示指南

把 AI 作为出题助手时，建议让它直接输出符合本项目 schema 的 YAML。这样可以同时生成试卷、答题卡和参考答案，避免后续手工搬运。

## 推荐提示词骨架

```text
请生成一份符合 gaokao-exam-generator YAML schema 的高考风格试卷。

要求：
1. paper 中填写 title、subject、year、region、layout_profile、paper_type、total_score、duration_minutes。
2. paper.ai_guidance 写明目标卷式、难度、知识范围和命题规则。
3. sections 按真实高考卷结构组织，每个 section 填写 title、instruction、question_type、score_per_question、content_hint。
4. 每道题必须包含 stem、score、answer；选择题必须包含 options 且 answer 为唯一选项字母。
5. 主观题必须包含 explanation；综合题补充 scoring_rubric。
6. 出现图形、表格、立体几何或函数图像时，使用 visuals，不要用纯文本模拟。
7. 题干、选项、解析中的数学公式使用 `$...$`、`$$...$$`、`\(...\)` 或 `\[...\]` 标记，便于直接渲染为 PDF 公式。
7.1 公式内容尽量只放符号表达式，不要把整句中文放进公式定界符；例如写成 `已知函数 $f(x)$ 在区间 $[0,1]$ 上单调递增`。
7.2 优先使用 mathtext 兼容命令：推荐 `\frac{...}{...}`、`\sqrt{...}`、`\sin`、`\cos`、`\lim`、`\infty`、`\leq`、`\geq`、`\neq`；` \dfrac`、`\tfrac`、`\left...\right` 虽会自动兼容，但仍建议直接写成规范形式。
7.3 不要使用 `\begin{aligned}`、`\begin{matrix}`、`\begin{cases}`、`\newcommand`、`\boxed{}`、`&`、`\\` 这类完整 LaTeX 环境、宏定义或对齐/换行写法。
7.4 完整规范见 `references/formula-guide.md`，如让 AI 直接出题，建议明确要求“输出 mathtext 兼容公式”。
8. 若需要复刻标准样张式答题卡，请设置 answer_sheet.page_size=A3_LANDSCAPE、answer_sheet.template=gaokao_2024、answer_sheet.scan_color=#ff2d55。
9. 中文内容使用 UTF-8，避免乱码。
```

## 题目字段要求

选择题：

```yaml
- stem: 已知集合 A={1,2,3,4}，B={2,4}，则 A∩B=
  score: 5
  options: ["{1,2}", "{2,4}", "{1,3}", "{1,2,3,4}"]
  answer: B
  explanation: B 是 A 的子集，所以 A∩B=B。
```

带图题：

```yaml
- stem: 如图，在正方体 ABCD-A1B1C1D1 中，求异面直线所成角。
  score: 12
  visuals:
    - type: geometry
      shape: cube
      labels: [A, B, C, D, A1, B1, C1, D1]
      width_mm: 58
      height_mm: 42
      caption: 正方体示意图
  answer: 45°
  explanation: 通过平移异面直线转化为空间角计算。
  scoring_rubric:
    - 正确作辅助线得 4 分。
    - 正确计算角度得 6 分。
    - 书写结论得 2 分。
```

表格题：

```yaml
- stem: 根据表中数据判断函数模型。
  score: 10
  visuals:
    - type: table
      headers: [x, 0, 1, 2, 3]
      rows:
        - [f(x), 1, 3, 7, 15]
      caption: 函数取值表
  answer: 指数型增长
  explanation: 相邻差值呈倍增趋势。
```

## 审核清单

- `paper.total_score` 与题目分值累计一致
- 所有选择题选项数与 `option_labels` 一致
- 所有题目都有 `answer`
- 主观题有足够的 `answer_lines` 或 `answer_box_height_mm`
- 图片路径相对 YAML 文件可访问
- 需要 OCR 扫描辅助时保留 `answer_sheet.ocr_guide: true`
- 需要 A3 横版三列答题卡时设置 `answer_sheet.page_size: A3_LANDSCAPE` 和 `answer_sheet.template: gaokao_2024`
- 公式尽量避免夹带中文自然语言，点名、线段名、区间、极限、分式等符号内容再放入 `$...$`
