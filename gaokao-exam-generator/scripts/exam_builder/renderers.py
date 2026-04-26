from __future__ import annotations

from copy import copy
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory

from .bootstrap import ensure_local_packages

ensure_local_packages()

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A3, A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .fonts import register_exam_fonts
from .rich_text import FormulaRenderer, draw_mixed_string, font_name_for_text, rich_text_markup
from .schema import ExamSpec, Question, Section, build_answer_key


SCAN_MAGENTA = colors.HexColor("#c00072")
LIGHT_MAGENTA = colors.HexColor("#f5c4df")
LINE_GRAY = colors.HexColor("#c8c8c8")
TEXT_GRAY = colors.HexColor("#333333")
OBJECTIVE_OPTION_SPACING_A4 = 8.2 * mm
OBJECTIVE_OPTION_SPACING_A3 = 5.8 * mm
OBJECTIVE_QUESTIONS_PER_GROUP = 5
OBJECTIVE_GROUPS_PER_ROW = 3


def format_score(score: float) -> str:
    if float(score).is_integer():
        return str(int(score))
    return f"{score:g}"


def _safe_hex_color(value: str | None, default=SCAN_MAGENTA):
    if not value:
        return default
    try:
        return colors.HexColor(str(value))
    except Exception:
        return default


def _profile_for_spec(spec: ExamSpec) -> str:
    normalized = (getattr(spec.paper, "layout_profile", "") or "").strip().lower()
    aliases = {
        "math": "math",
        "数学": "math",
        "science": "math",
        "理科": "math",
        "chinese": "chinese",
        "语文": "chinese",
        "english": "english",
        "英语": "english",
        "standard": "standard",
        "generic": "standard",
        "通用": "standard",
    }
    if normalized in aliases:
        return aliases[normalized]
    subject = spec.paper.subject
    if "语文" in subject:
        return "chinese"
    if "英语" in subject or "外语" in subject:
        return "english"
    if "数学" in subject or "物理" in subject or "化学" in subject or "生物" in subject:
        return "math"
    return "standard"


def _build_styles(fonts: dict[str, str]) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    body_size = 10.5
    body_leading = body_size * 1.5
    return {
        "security": ParagraphStyle(
            "ExamSecurity",
            parent=base["BodyText"],
            fontName=fonts["body"],
            fontSize=10.5,
            leading=15.75,
            alignment=TA_LEFT,
            wordWrap="CJK",
        ),
        "title": ParagraphStyle(
            "ExamTitle",
            parent=base["Title"],
            fontName=fonts["title"],
            fontSize=18.5,
            leading=25,
            alignment=TA_CENTER,
            spaceAfter=7,
            wordWrap="CJK",
        ),
        "subject": ParagraphStyle(
            "ExamSubject",
            parent=base["Title"],
            fontName=fonts["emphasis"],
            fontSize=21,
            leading=27,
            alignment=TA_CENTER,
            spaceAfter=9,
            wordWrap="CJK",
        ),
        "exam_type": ParagraphStyle(
            "ExamType",
            parent=base["BodyText"],
            fontName=fonts["emphasis"],
            fontSize=10.5,
            leading=15.75,
            alignment=TA_RIGHT,
            wordWrap="CJK",
        ),
        "body": ParagraphStyle(
            "ExamBody",
            parent=base["BodyText"],
            fontName=fonts["body"],
            fontSize=body_size,
            leading=body_leading,
            alignment=TA_JUSTIFY,
            wordWrap="CJK",
        ),
        "notice": ParagraphStyle(
            "ExamNotice",
            parent=base["BodyText"],
            fontName=fonts["body"],
            fontSize=body_size,
            leading=body_leading,
            alignment=TA_JUSTIFY,
            firstLineIndent=0,
            wordWrap="CJK",
        ),
        "section": ParagraphStyle(
            "SectionHeading",
            parent=base["BodyText"],
            fontName=fonts["emphasis"],
            fontSize=body_size,
            leading=body_leading,
            spaceBefore=7,
            spaceAfter=1,
            alignment=TA_LEFT,
            wordWrap="CJK",
        ),
        "question": ParagraphStyle(
            "QuestionText",
            parent=base["BodyText"],
            fontName=fonts["body"],
            fontSize=body_size,
            leading=body_leading,
            alignment=TA_JUSTIFY,
            wordWrap="CJK",
        ),
        "subquestion": ParagraphStyle(
            "SubQuestionText",
            parent=base["BodyText"],
            fontName=fonts["body"],
            fontSize=body_size,
            leading=body_leading,
            leftIndent=11,
            firstLineIndent=-11,
            wordWrap="CJK",
        ),
        "option": ParagraphStyle(
            "QuestionOption",
            parent=base["BodyText"],
            fontName=fonts["body"],
            fontSize=body_size,
            leading=body_leading,
            wordWrap="CJK",
        ),
        "caption": ParagraphStyle(
            "VisualCaption",
            parent=base["BodyText"],
            fontName=fonts["body"],
            fontSize=8.6,
            leading=11,
            alignment=TA_CENTER,
            textColor=TEXT_GRAY,
            wordWrap="CJK",
        ),
        "answer_title": ParagraphStyle(
            "AnswerTitle",
            parent=base["Title"],
            fontName=fonts["title"],
            fontSize=16,
            leading=24,
            alignment=TA_CENTER,
            wordWrap="CJK",
        ),
        "answer_section": ParagraphStyle(
            "AnswerSection",
            parent=base["Heading2"],
            fontName=fonts["title"],
            fontSize=12,
            leading=17,
            spaceBefore=7,
            spaceAfter=4,
            wordWrap="CJK",
        ),
        "answer_body": ParagraphStyle(
            "AnswerBody",
            parent=base["BodyText"],
            fontName=fonts["body"],
            fontSize=10.5,
            leading=15.75,
            wordWrap="CJK",
        ),
    }


def _text_to_markup(
    value: str,
    fonts: dict[str, str],
    formula_renderer: FormulaRenderer | None = None,
    font_size: float = 10.5,
) -> str:
    return rich_text_markup(value, fonts, formula_renderer=formula_renderer, font_size=font_size)


def _paragraph_style(style: ParagraphStyle, markup: str) -> ParagraphStyle:
    if "<img" not in markup or getattr(style, "wordWrap", None) != "CJK":
        return style
    safe_style = copy(style)
    safe_style.name = f"{style.name}FormulaSafe"
    safe_style.wordWrap = "LTR"
    return safe_style


def _paragraph(markup: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(markup, _paragraph_style(style, markup))


def _section_score(section: Section) -> float:
    return round(sum(question.score for question in section.questions), 2)


class GeometryFlowable(Flowable):
    def __init__(self, visual: dict, fonts: dict[str, str], width: float):
        super().__init__()
        self.visual = visual
        self.fonts = fonts
        self.width = min(float(visual.get("width_mm", 58)) * mm, width)
        self.height = float(visual.get("height_mm", 42)) * mm
        self.shape = str(visual.get("shape", "cube")).lower()

    def wrap(self, avail_width, avail_height):
        return self.width, self.height

    def _label(self, text: str, x: float, y: float) -> None:
        self.canv.setFont(font_name_for_text(text, self.fonts), 7.5)
        self.canv.drawCentredString(x, y, text)

    def draw(self) -> None:
        c = self.canv
        c.saveState()
        c.setLineWidth(0.7)
        c.setStrokeColor(colors.black)
        c.setFillColor(colors.black)
        if self.shape in {"cube", "cuboid", "立方体"}:
            self._draw_cube(c)
        elif self.shape in {"pyramid", "棱锥"}:
            self._draw_pyramid(c)
        elif self.shape in {"cylinder", "圆柱"}:
            self._draw_cylinder(c)
        elif self.shape in {"cone", "圆锥"}:
            self._draw_cone(c)
        elif self.shape in {"sphere", "球"}:
            self._draw_sphere(c)
        else:
            self._draw_cube(c)
        caption = self.visual.get("caption")
        if caption:
            c.setFont(font_name_for_text(str(caption), self.fonts), 7.8)
            c.drawCentredString(self.width / 2, 2 * mm, str(caption))
        c.restoreState()

    def _draw_cube(self, c: canvas.Canvas) -> None:
        x0 = self.width * 0.2
        y0 = self.height * 0.18
        side = min(self.width * 0.43, self.height * 0.48)
        dx = side * 0.35
        dy = side * 0.28
        front = [(x0, y0), (x0 + side, y0), (x0 + side, y0 + side), (x0, y0 + side)]
        back = [(x + dx, y + dy) for x, y in front]
        for points in (front, back):
            for start, end in zip(points, points[1:] + points[:1]):
                c.line(start[0], start[1], end[0], end[1])
        for start, end in zip(front, back):
            c.line(start[0], start[1], end[0], end[1])
        labels = self.visual.get("labels") or ["A", "B", "C", "D", "A1", "B1", "C1", "D1"]
        for label, (x, y) in zip(labels, front + back):
            self._label(str(label), x, y - 4 * mm)

    def _draw_pyramid(self, c: canvas.Canvas) -> None:
        base = [
            (self.width * 0.22, self.height * 0.22),
            (self.width * 0.66, self.height * 0.22),
            (self.width * 0.78, self.height * 0.39),
            (self.width * 0.34, self.height * 0.39),
        ]
        top = (self.width * 0.5, self.height * 0.82)
        for start, end in zip(base, base[1:] + base[:1]):
            c.line(start[0], start[1], end[0], end[1])
        for point in base:
            c.line(top[0], top[1], point[0], point[1])
        labels = self.visual.get("labels") or ["A", "B", "C", "D", "P"]
        for label, point in zip(labels[:4], base):
            self._label(str(label), point[0], point[1] - 4 * mm)
        if len(labels) > 4:
            self._label(str(labels[4]), top[0], top[1] + 2 * mm)

    def _draw_cylinder(self, c: canvas.Canvas) -> None:
        x = self.width * 0.5
        top_y = self.height * 0.75
        bottom_y = self.height * 0.22
        rx = self.width * 0.23
        ry = self.height * 0.09
        c.ellipse(x - rx, top_y - ry, x + rx, top_y + ry)
        c.ellipse(x - rx, bottom_y - ry, x + rx, bottom_y + ry)
        c.line(x - rx, top_y, x - rx, bottom_y)
        c.line(x + rx, top_y, x + rx, bottom_y)

    def _draw_cone(self, c: canvas.Canvas) -> None:
        x = self.width * 0.5
        apex = (x, self.height * 0.82)
        bottom_y = self.height * 0.22
        rx = self.width * 0.25
        ry = self.height * 0.09
        c.ellipse(x - rx, bottom_y - ry, x + rx, bottom_y + ry)
        c.line(apex[0], apex[1], x - rx, bottom_y)
        c.line(apex[0], apex[1], x + rx, bottom_y)

    def _draw_sphere(self, c: canvas.Canvas) -> None:
        x = self.width * 0.5
        y = self.height * 0.5
        r = min(self.width, self.height) * 0.28
        c.circle(x, y, r)
        c.ellipse(x - r, y - r * 0.35, x + r, y + r * 0.35)
        c.line(x, y - r, x, y + r)


class CoordinateFlowable(Flowable):
    def __init__(self, visual: dict, fonts: dict[str, str], width: float):
        super().__init__()
        self.visual = visual
        self.fonts = fonts
        self.width = min(float(visual.get("width_mm", 70)) * mm, width)
        self.height = float(visual.get("height_mm", 42)) * mm

    def wrap(self, avail_width, avail_height):
        return self.width, self.height

    def draw(self) -> None:
        c = self.canv
        c.saveState()
        left = 8 * mm
        bottom = 7 * mm
        right = self.width - 5 * mm
        top = self.height - 6 * mm
        ox = left + (right - left) * 0.45
        oy = bottom + (top - bottom) * 0.42
        c.setStrokeColor(LINE_GRAY)
        c.setLineWidth(0.25)
        step = 6 * mm
        x = left
        while x <= right:
            c.line(x, bottom, x, top)
            x += step
        y = bottom
        while y <= top:
            c.line(left, y, right, y)
            y += step
        c.setStrokeColor(colors.black)
        c.setLineWidth(0.7)
        c.line(left, oy, right, oy)
        c.line(ox, bottom, ox, top)
        c.setFont(self.fonts["english"], 8)
        c.drawString(right - 2 * mm, oy + 1.5 * mm, "x")
        c.drawString(ox + 1.5 * mm, top - 2 * mm, "y")
        points = self.visual.get("points") or []
        c.setFillColor(colors.black)
        for item in points:
            if not isinstance(item, dict):
                continue
            px = ox + float(item.get("x", 0)) * step
            py = oy + float(item.get("y", 0)) * step
            c.circle(px, py, 1.1 * mm, stroke=1, fill=1)
            label = item.get("label")
            if label:
                c.setFont(font_name_for_text(str(label), self.fonts), 7.2)
                c.drawString(px + 1.6 * mm, py + 1.2 * mm, str(label))
        caption = self.visual.get("caption")
        if caption:
            c.setFont(font_name_for_text(str(caption), self.fonts), 7.8)
            c.drawCentredString(self.width / 2, 1.8 * mm, str(caption))
        c.restoreState()


def _resolve_asset(spec: ExamSpec, path_value: str) -> Path:
    path = Path(path_value)
    if path.is_absolute():
        return path
    return (spec.source_dir / path).resolve()


def _visual_flowables(
    spec: ExamSpec,
    question: Question,
    styles: dict[str, ParagraphStyle],
    fonts: dict[str, str],
    width: float,
    formula_renderer: FormulaRenderer | None = None,
) -> list:
    blocks = []
    for visual in question.visuals:
        visual_type = str(visual.get("type", "")).lower()
        if visual_type == "image":
            image_path = _resolve_asset(spec, str(visual.get("path", "")))
            if image_path.exists():
                draw_width = min(float(visual.get("width_mm", 70)) * mm, width)
                img = RLImage(str(image_path))
                ratio = draw_width / img.imageWidth
                img.drawWidth = draw_width
                img.drawHeight = img.imageHeight * ratio
                blocks.extend([Spacer(1, 1.5 * mm), img])
                if visual.get("caption"):
                    blocks.append(
                        _paragraph(
                            _text_to_markup(str(visual["caption"]), fonts, formula_renderer, styles["caption"].fontSize),
                            styles["caption"],
                        )
                    )
        elif visual_type == "table":
            rows = visual.get("rows") or []
            headers = visual.get("headers") or []
            table_data = []
            if headers:
                table_data.append(
                    [
                        _paragraph(
                            f"<b>{_text_to_markup(str(cell), fonts, formula_renderer, styles['option'].fontSize)}</b>",
                            styles["option"],
                        )
                        for cell in headers
                    ]
                )
            for row in rows:
                table_data.append(
                    [
                        _paragraph(
                            _text_to_markup(str(cell), fonts, formula_renderer, styles["option"].fontSize),
                            styles["option"],
                        )
                        for cell in row
                    ]
                )
            if table_data:
                col_count = max(len(row) for row in table_data)
                table = Table(table_data, colWidths=[width / col_count] * col_count)
                table.setStyle(
                    TableStyle(
                        [
                            ("GRID", (0, 0), (-1, -1), 0.55, colors.black),
                            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 4),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                            ("TOPPADDING", (0, 0), (-1, -1), 3),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                        ]
                    )
                )
                blocks.extend([Spacer(1, 1.5 * mm), table])
                if visual.get("caption"):
                    blocks.append(
                        _paragraph(
                            _text_to_markup(str(visual["caption"]), fonts, formula_renderer, styles["caption"].fontSize),
                            styles["caption"],
                        )
                    )
        elif visual_type == "geometry":
            blocks.extend([Spacer(1, 1.5 * mm), GeometryFlowable(visual, fonts, width)])
        elif visual_type == "coordinate":
            blocks.extend([Spacer(1, 1.5 * mm), CoordinateFlowable(visual, fonts, width)])
    return blocks


def _render_fill_blank_stem(question: Question) -> str:
    if question.blanks <= 0 or "_" in question.stem:
        return question.stem
    suffix = "　".join("__________" for _ in range(question.blanks))
    return f"{question.stem} {suffix}"


def _choice_column_count(question: Question) -> int:
    if not question.options:
        return 1
    max_len = max(len(str(option)) for option in question.options)
    if len(question.options) <= 4 and max_len <= 8:
        return len(question.options)
    if max_len <= 18:
        return 2
    return 1


def _option_table(
    question: Question,
    styles: dict[str, ParagraphStyle],
    fonts: dict[str, str],
    width: float,
    formula_renderer: FormulaRenderer | None = None,
) -> Table:
    columns = _choice_column_count(question)
    option_cells = []
    for index, option in enumerate(question.options):
        label = question.option_labels[index] if index < len(question.option_labels) else chr(65 + index)
        option_text = f"{label}.　{str(option)}"
        option_cells.append(
            _paragraph(
                _text_to_markup(option_text, fonts, formula_renderer, styles["option"].fontSize),
                styles["option"],
            )
        )
    rows = []
    for start in range(0, len(option_cells), columns):
        row = option_cells[start : start + columns]
        while len(row) < columns:
            row.append(Paragraph("&nbsp;", styles["option"]))
        rows.append(row)
    table = Table(rows, colWidths=[width / columns] * columns)
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]
        )
    )
    return table


def _question_flowables(
    spec: ExamSpec,
    question: Question,
    styles: dict[str, ParagraphStyle],
    fonts: dict[str, str],
    width: float,
    formula_renderer: FormulaRenderer | None = None,
) -> list:
    score_text = f"（{format_score(question.score)}分）" if question.score else ""
    stem = question.stem if question.qtype != "fill_blank" else _render_fill_blank_stem(question)
    blocks = [
        _paragraph(
            f"{_text_to_markup(f'{question.number}. {stem}', fonts, formula_renderer, styles['question'].fontSize)} "
            f"<font size='9'>{_text_to_markup(score_text, fonts, formula_renderer, 9)}</font>",
            styles["question"],
        )
    ]
    if question.note:
        blocks.append(_paragraph(_text_to_markup(question.note, fonts, formula_renderer, styles["body"].fontSize), styles["body"]))
    blocks.extend(_visual_flowables(spec, question, styles, fonts, width, formula_renderer))
    if question.qtype in {"choice", "multiple_choice"}:
        blocks.extend([Spacer(1, 1 * mm), _option_table(question, styles, fonts, width, formula_renderer)])
    if question.subquestions:
        blocks.append(Spacer(1, 0.8 * mm))
        for sub_index, subquestion in enumerate(question.subquestions, start=1):
            blocks.append(
                _paragraph(
                    _text_to_markup(f"（{sub_index}）{subquestion}", fonts, formula_renderer, styles["subquestion"].fontSize),
                    styles["subquestion"],
                )
            )
    blocks.append(Spacer(1, 3 * mm))
    return [KeepTogether(blocks)]


def _exam_info_line(spec: ExamSpec) -> str:
    paper_pages = spec.paper.paper_pages or max(1, ceil(spec.question_count / 6))
    return (
        f"本试卷共{paper_pages}页，{spec.question_count}小题，"
        f"满分{format_score(spec.paper.total_score)}分。"
        f"考试用时{spec.paper.duration_minutes}分钟。"
    )


def _exam_footer_text(spec: ExamSpec, page_number: int) -> str:
    paper_pages = spec.paper.paper_pages or page_number
    return f"{spec.paper.subject}试题第 {page_number} 页（共 {paper_pages} 页）"


class _ExamNumberedCanvas(canvas.Canvas):
    def __init__(self, *args, spec: ExamSpec, fonts: dict[str, str], **kwargs):
        super().__init__(*args, **kwargs)
        self._exam_spec = spec
        self._exam_fonts = fonts
        self._saved_page_states: list[dict] = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states) + 1
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total_pages)
            canvas.Canvas.showPage(self)
        self._draw_footer(total_pages)
        canvas.Canvas.save(self)

    def _draw_footer(self, total_pages: int) -> None:
        self.saveState()
        draw_mixed_string(
            self,
            self._exam_fonts,
            A4[0] / 2.0,
            8 * mm,
            f"{self._exam_spec.paper.subject}试题第 {self._pageNumber} 页（共 {total_pages} 页）",
            8.2,
            align="center",
        )
        self.restoreState()


def _spaced_subject(subject: str) -> str:
    return "    ".join(subject) if 1 < len(subject) <= 4 else subject


def _section_heading(
    section: Section,
    styles: dict[str, ParagraphStyle],
    fonts: dict[str, str],
    formula_renderer: FormulaRenderer | None = None,
) -> Paragraph:
    return _paragraph(
        f"<b>{_text_to_markup(section.title, fonts, formula_renderer, styles['section'].fontSize)}</b>",
        styles["section"],
    )


def render_exam_pdf(spec: ExamSpec, output_path: str | Path) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fonts = register_exam_fonts(spec.paper.fonts)
    styles = _build_styles(fonts)

    left_margin = 25 * mm
    right_margin = 25 * mm
    top_margin = 25 * mm
    bottom_margin = 25 * mm
    content_width = A4[0] - left_margin - right_margin

    doc = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        leftMargin=left_margin,
        rightMargin=right_margin,
        topMargin=top_margin,
        bottomMargin=bottom_margin,
    )

    with TemporaryDirectory(prefix="formula-exam-", dir=output.parent) as formula_dir:
        formula_renderer = FormulaRenderer(formula_dir)

        story = [
            _paragraph(_text_to_markup(spec.paper.security_label, fonts, formula_renderer, styles["security"].fontSize), styles["security"]),
            Spacer(1, 8 * mm),
            _paragraph(_text_to_markup(spec.paper.title, fonts, formula_renderer, styles["title"].fontSize), styles["title"]),
            _paragraph(_text_to_markup(_spaced_subject(spec.paper.subject), fonts, formula_renderer, styles["subject"].fontSize), styles["subject"]),
            _paragraph(_text_to_markup(f"试卷类型：{spec.paper.paper_type}", fonts, formula_renderer, styles["exam_type"].fontSize), styles["exam_type"]),
            Spacer(1, 4 * mm),
            _paragraph(_text_to_markup(_exam_info_line(spec), fonts, formula_renderer, styles["body"].fontSize), styles["body"]),
            _paragraph("<b>注意事项：</b>", styles["notice"]),
        ]
        for index, item in enumerate(spec.paper.notices, start=1):
            story.append(
                _paragraph(
                    _text_to_markup(f"{index}．{item}", fonts, formula_renderer, styles["notice"].fontSize),
                    styles["notice"],
                )
            )
        story.append(Spacer(1, 2 * mm))

        for section in spec.sections:
            story.append(_section_heading(section, styles, fonts, formula_renderer))
            if section.instruction:
                story.append(_paragraph(_text_to_markup(section.instruction, fonts, formula_renderer, styles["body"].fontSize), styles["body"]))
            for question in section.questions:
                story.extend(_question_flowables(spec, question, styles, fonts, content_width, formula_renderer))

        doc.build(
            story,
            canvasmaker=lambda *args, **kwargs: _ExamNumberedCanvas(*args, spec=spec, fonts=fonts, **kwargs),
        )
    return output


def _candidate_fields(spec: ExamSpec) -> list[str]:
    fields = list(spec.paper.candidate_fields or [])
    for fallback in ["姓名", "准考证号", "班级", "学校"]:
        if fallback not in fields:
            fields.append(fallback)
    return fields[:4]


def _draw_vertical_text(pdf_canvas: canvas.Canvas, x: float, y_top: float, text: str, font_name: str, size: float) -> None:
    pdf_canvas.setFont(font_name, size)
    y = y_top
    for char in text:
        pdf_canvas.drawCentredString(x, y, char)
        y -= size + 2.6


def _draw_top_ocr_marks(
    pdf_canvas: canvas.Canvas,
    center_x: float,
    y: float,
    count: int,
    spacing: float,
    marker_width: float = 3.2 * mm,
    marker_height: float = 2.4 * mm,
) -> None:
    pdf_canvas.saveState()
    pdf_canvas.setFillColor(colors.black)
    total_width = marker_width + max(0, count - 1) * spacing
    cursor = center_x - total_width / 2
    for _ in range(count):
        pdf_canvas.rect(cursor, y, marker_width, marker_height, stroke=0, fill=1)
        cursor += spacing
    pdf_canvas.restoreState()


def _draw_answer_sheet_frame(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    page_number: int,
) -> tuple[float, float, float]:
    scan_color = _safe_hex_color(spec.paper.answer_sheet.get("scan_color"))
    pdf_canvas.saveState()
    _draw_cut_corner_line(pdf_canvas, A4[0], A4[1], page_number, scan_color)
    pdf_canvas.setFillColor(colors.black)
    mark = 5 * mm
    for x, y in [
        (26 * mm, A4[1] - 18 * mm),
        (A4[0] - 19 * mm, A4[1] - 18 * mm),
        (26 * mm, 12 * mm),
        (A4[0] - 19 * mm, 12 * mm),
    ]:
        pdf_canvas.rect(x, y, mark, mark, stroke=0, fill=1)
    pdf_canvas.setFillColor(colors.black)
    draw_mixed_string(pdf_canvas, fonts, A4[0] / 2.0, 7 * mm, f"{spec.paper.subject} 第 {page_number} 页", 8.5, align="center")
    pdf_canvas.restoreState()
    return 25 * mm, A4[0] - 13 * mm, scan_color


def _draw_field_lines(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    left: float,
    y_top: float,
    width: float,
    scan_color,
) -> None:
    pdf_canvas.setFont(fonts["body"], 10)
    fields = _candidate_fields(spec)
    name_y = y_top
    pdf_canvas.drawString(left + 8 * mm, name_y, f"{fields[0]}")
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.line(left + 28 * mm, name_y - 1.2 * mm, left + width - 18 * mm, name_y - 1.2 * mm)
    cert_y = name_y - 12 * mm
    pdf_canvas.setStrokeColor(colors.black)
    pdf_canvas.drawString(left + 8 * mm, cert_y, fields[1] if len(fields) > 1 else "考生号")
    box_x = left + 34 * mm
    digits = max(6, min(int(spec.paper.answer_sheet.get("admission_digits", 10)), 14))
    box_w = (width - 48 * mm) / digits
    pdf_canvas.setStrokeColor(scan_color)
    for idx in range(digits):
        pdf_canvas.rect(box_x + idx * box_w, cert_y - 5 * mm, box_w, 8 * mm, stroke=1, fill=0)


def _draw_dotted_box(pdf_canvas: canvas.Canvas, x: float, y: float, width: float, height: float, scan_color) -> None:
    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.setDash(1, 1.8)
    pdf_canvas.rect(x, y, width, height, stroke=1, fill=0)
    pdf_canvas.setDash()
    pdf_canvas.restoreState()


def _draw_answer_sheet_header(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    page_number: int,
    continuation: bool,
) -> float:
    left, right, scan_color = _draw_answer_sheet_frame(pdf_canvas, spec, fonts, page_number)
    if continuation:
        pdf_canvas.setFont(fonts["title"], 12.5)
        pdf_canvas.setFillColor(scan_color)
        pdf_canvas.drawCentredString((left + right) / 2, A4[1] - 22 * mm, f"{spec.paper.title} 答题卡（续）")
        pdf_canvas.setFillColor(colors.black)
        return A4[1] - 32 * mm

    title_y = A4[1] - 27 * mm
    pdf_canvas.setFont(fonts["title"], 15)
    pdf_canvas.setFillColor(scan_color)
    pdf_canvas.drawCentredString((left + right) / 2, title_y, spec.paper.title)
    pdf_canvas.setFont(fonts["title"], 13)
    pdf_canvas.setFillColor(colors.black)
    sheet_title = spec.paper.answer_sheet.get("sheet_title") or f"{spec.paper.subject}答题卡"
    pdf_canvas.drawCentredString((left + right) / 2, title_y - 12 * mm, sheet_title)
    pdf_canvas.setFillColor(colors.black)
    return title_y - 20 * mm


def _draw_wrapped_lines(
    pdf_canvas: canvas.Canvas,
    text: str,
    x: float,
    y_top: float,
    width: float,
    font_name: str,
    font_size: float,
    leading: float,
) -> float:
    lines = simpleSplit(text, font_name, font_size, width)
    current_y = y_top
    pdf_canvas.setFont(font_name, font_size)
    for line in lines:
        pdf_canvas.drawString(x, current_y, line)
        current_y -= leading
    return current_y


def _draw_ocr_marks_around_box(pdf_canvas: canvas.Canvas, x: float, y: float, width: float, height: float) -> None:
    pdf_canvas.saveState()
    pdf_canvas.setFillColor(colors.black)
    s = 2.6 * mm
    for mx, my in [
        (x - 1.4 * mm, y + height - s + 1.4 * mm),
        (x + width - s + 1.4 * mm, y + height - s + 1.4 * mm),
        (x - 1.4 * mm, y - 1.4 * mm),
        (x + width - s + 1.4 * mm, y - 1.4 * mm),
    ]:
        pdf_canvas.rect(mx, my, s, s, stroke=0, fill=1)
    pdf_canvas.restoreState()


def _draw_objective_top_ocr_marks_a4(pdf_canvas: canvas.Canvas) -> None:
    top_marker_x_left = 26 * mm
    top_marker_x_right = A4[0] - 19 * mm
    top_marker_width = 5 * mm
    start_x = top_marker_x_left + top_marker_width + 2.5 * mm
    end_x = top_marker_x_right - 2.5 * mm
    available = max(0.0, end_x - start_x)
    count = max(1, int(available // OBJECTIVE_OPTION_SPACING_A4) + 1)
    center_x = (start_x + end_x) / 2.0
    _draw_top_ocr_marks(pdf_canvas, center_x, A4[1] - 16.1 * mm, count, OBJECTIVE_OPTION_SPACING_A4)


def _draw_objective_top_ocr_marks_a3(pdf_canvas: canvas.Canvas) -> None:
    page_w, page_h = landscape(A3)
    top_marker_x_left = 6.5 * mm
    top_marker_x_right = 142 * mm
    top_marker_width = 7.3 * mm
    start_x = top_marker_x_left + top_marker_width + 2.5 * mm
    end_x = top_marker_x_right - 2.5 * mm
    available = max(0.0, end_x - start_x)
    count = max(1, int(available // OBJECTIVE_OPTION_SPACING_A3) + 1)
    center_x = (start_x + end_x) / 2.0
    _draw_top_ocr_marks(
        pdf_canvas,
        center_x,
        page_h - 15.3 * mm,
        count,
        OBJECTIVE_OPTION_SPACING_A3,
        marker_height=2.3 * mm,
    )


def _draw_objective_left_ocr_marks(
    pdf_canvas: canvas.Canvas,
    x: float,
    y_top: float,
    count: int,
    spacing: float,
) -> None:
    pdf_canvas.saveState()
    pdf_canvas.setFillColor(colors.black)
    size = 2.6 * mm
    cursor_y = y_top
    for _ in range(count):
        pdf_canvas.rect(x - 7.4 * mm, cursor_y, size, size, stroke=0, fill=1)
        cursor_y -= spacing
    pdf_canvas.restoreState()


def _draw_cut_corner_line(pdf_canvas: canvas.Canvas, page_w: float, page_h: float, page_number: int, scan_color) -> None:
    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.setLineWidth(0.55)
    pdf_canvas.setDash(2, 2)
    inset = 9 * mm
    if page_number % 2 == 1:
        pdf_canvas.line(page_w, page_h - inset, page_w - inset, page_h)
    else:
        pdf_canvas.line(0, page_h - inset, inset, page_h)
    pdf_canvas.setDash()
    pdf_canvas.restoreState()


def _draw_answer_region(
    pdf_canvas: canvas.Canvas,
    fonts: dict[str, str],
    x: float,
    y_top: float,
    width: float,
    height: float,
    scan_color,
    title: str,
    line_gap: float,
    ocr_guide: bool,
    use_grid: bool = False,
) -> None:
    y = y_top - height
    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.setLineWidth(0.8)
    pdf_canvas.roundRect(x, y, width, height, 4 * mm, stroke=1, fill=0)
    pdf_canvas.setFillColor(scan_color)
    pdf_canvas.setFont(fonts["title"], 7.8)
    warning = "请在各题目的答题区域内作答，超出答题区域的答案无效"
    pdf_canvas.drawCentredString(x + width / 2, y_top - 4 * mm, warning)
    pdf_canvas.drawCentredString(x + width / 2, y + 3 * mm, warning)

    inner_x = x + 3 * mm
    inner_y = y + 8 * mm
    inner_w = width - 6 * mm
    inner_h = height - 16 * mm
    pdf_canvas.setStrokeColor(colors.black)
    pdf_canvas.setLineWidth(0.75)
    pdf_canvas.rect(inner_x, inner_y, inner_w, inner_h, stroke=1, fill=0)
    pdf_canvas.setFillColor(colors.black)
    pdf_canvas.setFont(fonts["body"], 10)
    pdf_canvas.drawString(inner_x + 4 * mm, inner_y + inner_h - 9 * mm, title)
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.setLineWidth(0.45)
    if use_grid:
        cell = _essay_grid_cell_size(question, spec)
        columns = max(1, int((inner_w - 8 * mm) // cell))
        rows = max(1, int((inner_h - 16 * mm) // cell))
        start_x = inner_x + 4 * mm
        start_y = inner_y + inner_h - 14 * mm
        for col in range(columns + 1):
            gx = start_x + col * cell
            pdf_canvas.line(gx, start_y, gx, start_y - rows * cell)
        for row in range(rows + 1):
            gy = start_y - row * cell
            pdf_canvas.line(start_x, gy, start_x + columns * cell, gy)
    else:
        line_y = inner_y + inner_h - 14 * mm
        while line_y > inner_y + 6 * mm:
            pdf_canvas.line(inner_x + 17 * mm, line_y, inner_x + inner_w - 4 * mm, line_y)
            line_y -= line_gap
    pdf_canvas.restoreState()


def _draw_objective_block(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    start_y: float,
    page_number: int,
) -> tuple[float, int]:
    questions = spec.objective_questions
    if not questions:
        return start_y, page_number

    left, right, scan_color = 25 * mm, A4[0] - 13 * mm, _safe_hex_color(spec.paper.answer_sheet.get("scan_color"))
    bottom_limit = 18 * mm
    box_width = right - left
    line_h = 6.3 * mm
    row_gap = _objective_group_row_gap(spec)
    title_h = 14 * mm
    index = 0
    y = start_y

    while index < len(questions):
        available = y - bottom_limit
        if available < 55 * mm:
            pdf_canvas.showPage()
            page_number += 1
            y = _draw_answer_sheet_header(pdf_canvas, spec, fonts, page_number, True)
            available = y - bottom_limit
        remaining = len(questions) - index
        max_group_rows = max(1, int((available - title_h - 20 * mm) // (OBJECTIVE_QUESTIONS_PER_GROUP * line_h + row_gap)))
        group_rows = min(max_group_rows, max(1, ceil(remaining / (OBJECTIVE_GROUPS_PER_ROW * OBJECTIVE_QUESTIONS_PER_GROUP))))
        total_rows = group_rows * OBJECTIVE_QUESTIONS_PER_GROUP
        capacity = group_rows * OBJECTIVE_GROUPS_PER_ROW * OBJECTIVE_QUESTIONS_PER_GROUP
        chunk = questions[index : index + capacity]
        height = title_h + total_rows * line_h + max(0, group_rows - 1) * row_gap + 20 * mm
        if y - height < bottom_limit:
            height = y - bottom_limit
            max_group_rows = max(1, int((height - title_h - 20 * mm) // (OBJECTIVE_QUESTIONS_PER_GROUP * line_h + row_gap)))
            group_rows = max(1, max_group_rows)
            total_rows = group_rows * OBJECTIVE_QUESTIONS_PER_GROUP
            capacity = group_rows * OBJECTIVE_GROUPS_PER_ROW * OBJECTIVE_QUESTIONS_PER_GROUP
            chunk = questions[index : index + capacity]
            height = title_h + total_rows * line_h + max(0, group_rows - 1) * row_gap + 20 * mm
        top = y
        outer_y = top - height
        inner_x = left + 5 * mm
        inner_y = outer_y + 8 * mm
        inner_w = box_width - 10 * mm
        inner_h = height - title_h - 12 * mm
        pdf_canvas.setStrokeColor(scan_color)
        pdf_canvas.setLineWidth(0.8)
        pdf_canvas.roundRect(left, outer_y, box_width, height, 4 * mm, stroke=1, fill=0)
        if spec.paper.answer_sheet.get("ocr_guide", True):
            _draw_objective_top_ocr_marks_a4(pdf_canvas)
            first_row_marker_y = inner_y + inner_h - 10 * mm - 1.3 * mm
            _draw_objective_left_ocr_marks(pdf_canvas, left, first_row_marker_y, total_rows, line_h)
        pdf_canvas.setFont(fonts["title"], 12)
        pdf_canvas.setFillColor(colors.black)
        title = "第 I 卷　选择题" if index == 0 else "第 I 卷　选择题（续）"
        pdf_canvas.drawCentredString(left + box_width / 2, top - 10 * mm, title)
        pdf_canvas.setStrokeColor(colors.black)
        pdf_canvas.rect(inner_x, inner_y, inner_w, inner_h, stroke=1, fill=0)
        col_w = inner_w / OBJECTIVE_GROUPS_PER_ROW
        for offset, question in enumerate(chunk):
            group_index = offset // OBJECTIVE_QUESTIONS_PER_GROUP
            within_group = offset % OBJECTIVE_QUESTIONS_PER_GROUP
            group_col = group_index % OBJECTIVE_GROUPS_PER_ROW
            group_row = group_index // OBJECTIVE_GROUPS_PER_ROW
            x = inner_x + group_col * col_w + 7 * mm
            row_index = group_row * OBJECTIVE_QUESTIONS_PER_GROUP + within_group
            text_y = inner_y + inner_h - 10 * mm - row_index * line_h - group_row * row_gap
            if within_group in {0, 4}:
                pdf_canvas.setFillColor(colors.black)
                pdf_canvas.rect(x - 6 * mm, text_y - 2 * mm, 3 * mm, 3 * mm, stroke=0, fill=1)
            pdf_canvas.setFillColor(colors.black)
            pdf_canvas.setFont(fonts["english"], 8.8)
            pdf_canvas.drawRightString(x + 8 * mm, text_y, str(question.number))
            pdf_canvas.setFillColor(scan_color)
            pdf_canvas.setFont(fonts["english"], 8.4)
            labels = question.option_labels[: len(question.options)] or ["A", "B", "C", "D"]
            option_x = x + 11 * mm
            for label in labels:
                pdf_canvas.drawString(option_x, text_y, f"[{label}]")
                option_x += 8.2 * mm
        index += len(chunk)
        y = outer_y - 5 * mm

    pdf_canvas.setFillColor(colors.black)
    return y, page_number


def _hard_layout_enabled(spec: ExamSpec) -> bool:
    configured = spec.paper.answer_sheet.get("hard_question_layout", "auto")
    if isinstance(configured, bool):
        return configured
    normalized = str(configured).strip().lower()
    if normalized in {"true", "1", "yes", "on", "hard"}:
        return True
    if normalized in {"false", "0", "no", "off", "disabled"}:
        return False
    difficulty = str((spec.paper.ai_guidance or {}).get("difficulty") or "").strip()
    return any(marker in difficulty for marker in ["难", "压轴", "challenging", "hard"])


def _question_note_text(question: Question) -> str:
    return str(question.note or "").strip().lower()


def _question_numbers_from_answer_sheet(spec: ExamSpec, key: str) -> set[int]:
    raw = spec.paper.answer_sheet.get(key)
    if raw is None:
        return set()
    if isinstance(raw, (list, tuple, set)):
        values = raw
    else:
        values = str(raw).replace("，", ",").split(",")
    numbers: set[int] = set()
    for value in values:
        text = str(value).strip()
        if not text:
            continue
        try:
            numbers.add(int(text))
        except ValueError:
            continue
    return numbers


def _auto_hard_question_numbers(spec: ExamSpec) -> set[int]:
    if not _hard_layout_enabled(spec):
        return set()
    subjective_questions = [question for question in spec.subjective_questions if question.qtype in {"short_answer", "essay"}]
    count = max(0, int(spec.paper.answer_sheet.get("hard_question_count", 2) or 0))
    if count <= 0:
        return set()
    return {question.number for question in subjective_questions[-count:]}


def _hard_question_numbers(spec: ExamSpec) -> set[int]:
    explicit = _question_numbers_from_answer_sheet(spec, "hard_question_numbers")
    return explicit or _auto_hard_question_numbers(spec)


def _finale_question_numbers(spec: ExamSpec) -> set[int]:
    explicit = _question_numbers_from_answer_sheet(spec, "full_column_question_numbers")
    if explicit:
        return explicit
    if not _hard_layout_enabled(spec):
        return set()
    subjective_questions = [question for question in spec.subjective_questions if question.qtype in {"short_answer", "essay"}]
    count = max(0, int(spec.paper.answer_sheet.get("full_column_question_count", 1) or 0))
    if count <= 0:
        return set()
    return {question.number for question in subjective_questions[-count:]}


def _is_hard_subjective_question(question: Question, spec: ExamSpec) -> bool:
    note_text = _question_note_text(question)
    if any(marker in note_text for marker in ["hard", "difficult", "较难", "偏难", "难题", "压轴"]):
        return True
    return question.number in _hard_question_numbers(spec)


def _needs_full_column(question: Question, spec: ExamSpec) -> bool:
    note_text = _question_note_text(question)
    if any(marker in note_text for marker in ["full-column", "full column", "整列", "独占", "压轴"]):
        return True
    return question.number in _finale_question_numbers(spec)


def _objective_group_row_gap(spec: ExamSpec) -> float:
    gap_mm = float(spec.paper.answer_sheet.get("objective_group_row_gap_mm", 1.0) or 0.0)
    return max(0.0, gap_mm) * mm


def _essay_grid_cell_size(question: Question, spec: ExamSpec) -> float:
    configured = spec.paper.answer_sheet.get("essay_grid_cell_mm")
    if configured not in (None, ""):
        return max(6.5, float(configured)) * mm
    if question.qtype == "essay" and _profile_for_spec(spec) == "chinese":
        return 8 * mm
    return 7 * mm


def _essay_grid_row_gap(spec: ExamSpec) -> float:
    configured = spec.paper.answer_sheet.get("essay_grid_row_gap_mm")
    if configured not in (None, ""):
        return max(0.0, float(configured)) * mm
    return 1.5 * mm


def _uses_full_span_essay(spec: ExamSpec) -> bool:
    configured = spec.paper.answer_sheet.get("essay_full_span", "auto")
    if isinstance(configured, bool):
        return configured
    normalized = str(configured).strip().lower()
    if normalized in {"true", "1", "yes", "on"}:
        return True
    if normalized in {"false", "0", "no", "off"}:
        return False
    return _profile_for_spec(spec) == "chinese"


def _estimate_subquestion_weight(text: str) -> float:
    normalized = " ".join(str(text).split())
    if not normalized:
        return 1.0
    weight = max(1.0, len(normalized) / 18.0)
    if any(keyword in normalized for keyword in ["证明", "说明", "论证"]):
        weight += 0.9
    if "求" in normalized:
        weight += 0.45
    if any(keyword in normalized for keyword in ["轨迹", "方程", "导数", "解析几何", "概率", "立体几何", "函数"]):
        weight += 0.35
    if any(keyword in normalized for keyword in ["所有解", "取值范围", "最大值", "最小值", "单调"]):
        weight += 0.25
    return weight


def _subquestion_weights(question: Question) -> list[float]:
    if not question.subquestions:
        return []
    return [_estimate_subquestion_weight(subquestion) for subquestion in question.subquestions]


def _subjective_height(question: Question, spec: ExamSpec) -> float:
    if question.answer_box_height_mm:
        return max(35, question.answer_box_height_mm) * mm
    line_gap = float(spec.paper.answer_sheet.get("subjective_line_gap_mm", 8)) * mm
    line_count = question.answer_lines or int(spec.paper.answer_sheet.get("subjective_default_lines", 10))
    base_height = max(42 * mm, line_count * line_gap + 22 * mm)
    if _is_hard_subjective_question(question, spec):
        extra_mm = float(spec.paper.answer_sheet.get("hard_question_extra_height_mm", 12) or 12)
        base_height += max(0.0, extra_mm) * mm
    return base_height


def _uses_answer_grid(question: Question, spec: ExamSpec) -> bool:
    configured = spec.paper.answer_sheet.get("essay_grid")
    if configured is not None:
        return bool(configured) and question.qtype == "essay"
    return question.qtype == "essay" and _profile_for_spec(spec) == "chinese"


def _uses_answer_lines(question: Question, spec: ExamSpec) -> bool:
    configured = str(spec.paper.answer_sheet.get("subjective_style") or "").strip().lower()
    if configured in {"blank", "box", "traditional"}:
        return False
    if configured in {"lines", "lined"}:
        return True
    if _uses_answer_grid(question, spec):
        return False
    return _profile_for_spec(spec) not in {"math"}


def _show_fill_blank_prompt(spec: ExamSpec) -> bool:
    configured = spec.paper.answer_sheet.get("fill_blank_show_stem")
    if configured is None:
        return False
    return bool(configured)


def _group_same_type_subjective_boxes(spec: ExamSpec) -> bool:
    configured = spec.paper.answer_sheet.get("subjective_group_same_type")
    if configured is None:
        return True
    return bool(configured)


def _grouped_region_height(questions: list[Question], spec: ExamSpec) -> float:
    return sum(_subjective_height(question, spec) for question in questions)


def _draw_question_content_in_group(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    question: Question,
    fonts: dict[str, str],
    x: float,
    y_top: float,
    width: float,
    height: float,
    scan_color,
    title: str,
    line_gap: float,
    use_grid: bool,
    use_lines: bool,
) -> None:
    pdf_canvas.saveState()
    inner_x = x + 3 * mm
    inner_y = y_top - height + 3 * mm
    inner_w = width - 6 * mm
    inner_h = height - 6 * mm
    pdf_canvas.setFillColor(colors.black)
    pdf_canvas.setFont(fonts["body"], 10)
    pdf_canvas.drawString(inner_x + 4 * mm, inner_y + inner_h - 9 * mm, title)
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.setLineWidth(0.45)
    content_top = inner_y + inner_h - 14 * mm
    content_bottom = inner_y + 6 * mm
    content_height = max(10 * mm, content_top - content_bottom)

    if question.subquestions:
        weights = _subquestion_weights(question)
        total_weight = max(1.0, sum(weights))
        section_heights = [content_height * weight / total_weight for weight in weights]
    else:
        section_heights = [content_height]

    section_top = content_top
    for index, section_height in enumerate(section_heights):
        section_bottom = max(content_bottom, section_top - section_height)
        section_draw_height = max(6 * mm, section_top - section_bottom)
        if use_grid:
            cell = _essay_grid_cell_size(question, spec)
            columns = max(1, int((inner_w - 8 * mm) // cell))
            rows = max(1, int(section_draw_height // cell))
            start_x = inner_x + 4 * mm
            start_y = section_top
            for col in range(columns + 1):
                gx = start_x + col * cell
                pdf_canvas.line(gx, start_y, gx, start_y - rows * cell)
            for row in range(rows + 1):
                gy = start_y - row * cell
                pdf_canvas.line(start_x, gy, start_x + columns * cell, gy)
        elif use_lines:
            line_y = section_top
            while line_y > section_bottom:
                pdf_canvas.line(inner_x + 17 * mm, line_y, inner_x + inner_w - 4 * mm, line_y)
                line_y -= line_gap
        if question.subquestions and index < len(section_heights) - 1:
            pdf_canvas.setStrokeColor(colors.black)
            pdf_canvas.line(inner_x + 4 * mm, section_bottom, inner_x + inner_w - 4 * mm, section_bottom)
            pdf_canvas.setStrokeColor(scan_color)
        section_top = section_bottom
    pdf_canvas.restoreState()


def _draw_grouped_answer_region(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    x: float,
    y_top: float,
    width: float,
    questions: list[Question],
    scan_color,
) -> float:
    height = _grouped_region_height(questions, spec)
    y = y_top - height
    line_gap = float(spec.paper.answer_sheet.get("subjective_line_gap_mm", 8)) * mm
    ocr_guide = bool(spec.paper.answer_sheet.get("ocr_guide", True))
    warning = "请在各题目的答题区域内作答，超出答题区域的答案无效"

    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.setLineWidth(0.8)
    pdf_canvas.roundRect(x, y, width, height, 4 * mm, stroke=1, fill=0)
    pdf_canvas.setFillColor(scan_color)
    pdf_canvas.setFont(fonts["title"], 7.8)
    pdf_canvas.drawCentredString(x + width / 2, y_top - 4 * mm, warning)
    pdf_canvas.drawCentredString(x + width / 2, y + 3 * mm, warning)

    inner_x = x + 3 * mm
    inner_y = y + 8 * mm
    inner_w = width - 6 * mm
    inner_h = height - 16 * mm
    pdf_canvas.setStrokeColor(colors.black)
    pdf_canvas.setLineWidth(0.75)
    pdf_canvas.rect(inner_x, inner_y, inner_w, inner_h, stroke=1, fill=0)

    cursor_y = y_top
    for index, question in enumerate(questions):
        question_height = _subjective_height(question, spec)
        title = _question_answer_sheet_title(question)
        _draw_question_content_in_group(
            pdf_canvas,
            spec,
            question,
            fonts,
            x,
            cursor_y,
            width,
            question_height,
            scan_color,
            title,
            line_gap,
            _uses_answer_grid(question, spec),
            _uses_answer_lines(question, spec),
        )
        cursor_y -= question_height
        if index < len(questions) - 1:
            separator_y = cursor_y
            pdf_canvas.setStrokeColor(colors.black)
            pdf_canvas.setLineWidth(0.55)
            pdf_canvas.line(inner_x, separator_y, inner_x + inner_w, separator_y)
    pdf_canvas.restoreState()
    return y


def _answer_sheet_page_size_name(spec: ExamSpec) -> str:
    return str(spec.paper.answer_sheet.get("page_size") or spec.paper.answer_sheet.get("paper_size") or "A4").strip().upper()


def _uses_a3_landscape_answer_sheet(spec: ExamSpec) -> bool:
    template = str(spec.paper.answer_sheet.get("template") or spec.paper.answer_sheet.get("style") or "").strip().lower()
    return _answer_sheet_page_size_name(spec) in {"A3_LANDSCAPE", "A3-LANDSCAPE", "LANDSCAPE_A3"} or template in {
        "gaokao_2024",
        "gaokao_a3",
        "a3_landscape",
    }


def _draw_landscape_marks(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    page_number: int,
    scan_color,
) -> None:
    page_w, page_h = landscape(A3)
    pdf_canvas.saveState()
    _draw_cut_corner_line(pdf_canvas, page_w, page_h, page_number, scan_color)

    pdf_canvas.setFillColor(colors.black)
    for x in [6.5 * mm, 142 * mm, 273 * mm, page_w - 14 * mm]:
        pdf_canvas.rect(x, page_h - 16.5 * mm, 7.3 * mm, 4.8 * mm, stroke=0, fill=1)
        pdf_canvas.rect(x, 7 * mm, 7.3 * mm, 4.8 * mm, stroke=0, fill=1)

    pdf_canvas.setFillColor(scan_color)
    pdf_canvas.setFont(font_name_for_text("省教育考试院  监制 BY ALKY", fonts), 5.6)
    pdf_canvas.drawString(16 * mm, 7 * mm, "省教育考试院  监制 BY ALKY")
    pdf_canvas.restoreState()


def _draw_landscape_warning(pdf_canvas: canvas.Canvas, fonts: dict[str, str], x: float, y: float, width: float, scan_color) -> None:
    warning = "请在各题目的答题区域内作答，超出黑色矩形边框限定区域的答案无效"
    pdf_canvas.saveState()
    pdf_canvas.setFillColor(scan_color)
    pdf_canvas.setFont(fonts["body"], 6.4)
    pdf_canvas.drawCentredString(x + width / 2, y, warning)
    pdf_canvas.restoreState()


def _question_answer_sheet_title(question: Question) -> str:
    score_text = f"（{format_score(question.score)}分）"
    if question.qtype == "essay":
        return f"{question.number}. 作文{score_text}"
    if question.subquestions:
        return f"{question.number}. {score_text}（含小问）"
    return f"{question.number}. {score_text}"


def _landscape_span_width(col_x: list[float], col_w: float, start_col: int, span: int) -> float:
    return (col_x[start_col + span - 1] + col_w) - col_x[start_col]


def _landscape_page_top(page_h: float) -> float:
    return page_h - 18.8 * mm


def _init_landscape_page(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    page_number: int,
    col_x: list[float],
    col_w: float,
    page_h: float,
    scan_color,
) -> list[float]:
    _draw_landscape_marks(pdf_canvas, spec, fonts, page_number, scan_color)
    free_tops = [_landscape_page_top(page_h)] * 3
    if page_number == 1:
        free_tops[0] = _draw_landscape_candidate_panel(pdf_canvas, spec, fonts, col_x[0], page_h - 25 * mm, col_w, scan_color)
    return free_tops


def _find_landscape_slot(
    free_tops: list[float],
    box_bottom: float,
    col_x: list[float],
    col_w: float,
    span_candidates: list[int],
    height_for_span,
    preferred_starts: list[int] | None = None,
) -> tuple[int, int, float, float, float] | None:
    for span in span_candidates:
        starts = preferred_starts or list(range(0, 3 - span + 1))
        for start in starts:
            if start < 0 or start + span > 3:
                continue
            y_top = min(free_tops[start : start + span])
            width = _landscape_span_width(col_x, col_w, start, span)
            height = height_for_span(width)
            if y_top - height >= box_bottom:
                if preferred_starts is not None:
                    return start, span, y_top, width, height
                candidates = [(y_top, start, width, height)]
                for other_start in list(range(start + 1, 3 - span + 1)):
                    other_y_top = min(free_tops[other_start : other_start + span])
                    other_width = _landscape_span_width(col_x, col_w, other_start, span)
                    other_height = height_for_span(other_width)
                    if other_y_top - other_height >= box_bottom:
                        candidates.append((other_y_top, other_start, other_width, other_height))
                y_top, start, width, height = max(candidates, key=lambda item: (item[0], -item[1]))
                return start, span, y_top, width, height
    return None


def _occupy_landscape_slot(free_tops: list[float], start_col: int, span: int, next_top: float) -> None:
    for col in range(start_col, start_col + span):
        free_tops[col] = next_top


def _landscape_objective_group_count(spec: ExamSpec, questions: list[Question], width: float) -> int:
    return OBJECTIVE_GROUPS_PER_ROW


def _landscape_objective_height(spec: ExamSpec, questions: list[Question], width: float) -> float:
    if not questions:
        return 0.0
    groups = _landscape_objective_group_count(spec, questions, width)
    group_rows = max(1, ceil(len(questions) / (groups * OBJECTIVE_QUESTIONS_PER_GROUP)))
    rows = group_rows * OBJECTIVE_QUESTIONS_PER_GROUP
    row_h = 4.6 * mm
    row_gap = _objective_group_row_gap(spec)
    title_h = 14 * mm
    return title_h + rows * row_h + max(0, group_rows - 1) * row_gap + 19 * mm


def _fill_blank_preview(question: Question, limit: int = 28) -> str:
    text = _render_fill_blank_stem(question)
    text = " ".join(str(text).replace("\n", " ").split())
    if len(text) <= limit:
        return text
    return text[: max(8, limit - 1)] + "…"


def _landscape_fill_layout(
    questions: list[Question],
    fonts: dict[str, str],
    width: float,
    show_prompt: bool,
) -> tuple[int, float, list[list[tuple[Question, list[str], float]]], list[float], float]:
    inner_w = max(40 * mm, width - 10 * mm)
    min_item_width = 46 * mm
    item_columns = max(1, min(3, int((inner_w + 2 * mm) // min_item_width)))
    item_gap = 3 * mm
    item_w = (inner_w - (item_columns - 1) * item_gap) / item_columns
    item_data: list[tuple[Question, list[str], float]] = []
    for question in questions:
        preview = _fill_blank_preview(question) if show_prompt else ""
        preview_lines = simpleSplit(preview, fonts["body"], 6.0, max(18 * mm, item_w - 6 * mm))[:2] if preview else []
        entry_h = 8 * mm + len(preview_lines) * 3.2 * mm
        item_data.append((question, preview_lines, entry_h))

    rows: list[list[tuple[Question, list[str], float]]] = []
    row_heights: list[float] = []
    for start in range(0, len(item_data), item_columns):
        row_items = item_data[start : start + item_columns]
        rows.append(row_items)
        row_heights.append(max(entry_h for _, _, entry_h in row_items))

    total_height = 16 * mm + sum(row_heights) + max(0, len(rows) - 1) * 2.5 * mm + 8 * mm
    return item_columns, item_w, rows, row_heights, total_height


def _draw_landscape_answer_box(
    pdf_canvas: canvas.Canvas,
    fonts: dict[str, str],
    x: float,
    y: float,
    width: float,
    height: float,
    scan_color,
    title: str,
    visual: dict | None = None,
    split_title: str | None = None,
) -> None:
    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.setLineWidth(0.65)
    pdf_canvas.roundRect(x, y, width, height, 4 * mm, stroke=1, fill=0)
    _draw_landscape_warning(pdf_canvas, fonts, x, y + height - 4 * mm, width, scan_color)
    _draw_landscape_warning(pdf_canvas, fonts, x, y + 2 * mm, width, scan_color)

    inner_x = x + 3 * mm
    inner_y = y + 5 * mm
    inner_w = width - 6 * mm
    inner_h = height - 10 * mm
    pdf_canvas.setStrokeColor(colors.black)
    pdf_canvas.setLineWidth(0.55)
    pdf_canvas.rect(inner_x, inner_y, inner_w, inner_h, stroke=1, fill=0)
    pdf_canvas.setFillColor(colors.black)
    pdf_canvas.setFont(font_name_for_text(title, fonts), 7.2)
    pdf_canvas.drawString(inner_x + 2.2 * mm, inner_y + inner_h - 7 * mm, title)

    if split_title:
        split_y = inner_y + inner_h * 0.47
        pdf_canvas.line(inner_x, split_y, inner_x + inner_w, split_y)
        pdf_canvas.setFont(font_name_for_text(split_title, fonts), 7.2)
        pdf_canvas.drawString(inner_x + 2.2 * mm, split_y - 8 * mm, split_title)

    if visual:
        _draw_landscape_visual(pdf_canvas, fonts, visual, inner_x + inner_w - 48 * mm, inner_y + inner_h - 50 * mm, 39 * mm, 39 * mm)
    pdf_canvas.restoreState()


def _draw_landscape_grouped_answer_box(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    x: float,
    y: float,
    width: float,
    height: float,
    scan_color,
    questions: list[Question],
    weights: list[float] | None = None,
) -> None:
    if not questions:
        return

    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.setLineWidth(0.65)
    pdf_canvas.roundRect(x, y, width, height, 4 * mm, stroke=1, fill=0)
    _draw_landscape_warning(pdf_canvas, fonts, x, y + height - 4 * mm, width, scan_color)
    _draw_landscape_warning(pdf_canvas, fonts, x, y + 2 * mm, width, scan_color)

    inner_x = x + 3 * mm
    inner_y = y + 5 * mm
    inner_w = width - 6 * mm
    inner_h = height - 10 * mm
    pdf_canvas.setStrokeColor(colors.black)
    pdf_canvas.setLineWidth(0.55)
    pdf_canvas.rect(inner_x, inner_y, inner_w, inner_h, stroke=1, fill=0)

    line_gap = float(spec.paper.answer_sheet.get("subjective_line_gap_mm", 8)) * mm
    effective_weights = weights or [_subjective_height(question, spec) / mm for question in questions]
    total_units = sum(max(1.0, weight) for weight in effective_weights)
    cursor_top = inner_y + inner_h
    for index, question in enumerate(questions):
        units = max(1.0, effective_weights[index])
        section_height = inner_h * units / total_units
        section_bottom = cursor_top - section_height
        _draw_question_content_in_group(
            pdf_canvas,
            spec,
            question,
            fonts,
            x,
            cursor_top,
            width,
            section_height,
            scan_color,
            _question_answer_sheet_title(question),
            line_gap,
            _uses_answer_grid(question, spec),
            _uses_answer_lines(question, spec),
        )
        if index < len(questions) - 1:
            pdf_canvas.line(inner_x, section_bottom, inner_x + inner_w, section_bottom)
        cursor_top = section_bottom
    pdf_canvas.restoreState()


def _draw_landscape_single_column_flow(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    question: Question,
    col_x: list[float],
    col_w: float,
    box_bottom: float,
    free_tops: list[float],
    page_number: int,
    page_h: float,
    scan_color,
) -> tuple[int, list[float]]:
    remaining_height = _subjective_height(question, spec)
    min_fragment_height = 42 * mm

    while remaining_height > 0:
        placed = False
        for col in range(3):
            available = free_tops[col] - box_bottom
            if available < min_fragment_height and remaining_height > available:
                continue
            if available <= 12 * mm:
                continue
            fragment_height = min(remaining_height, available)
            _draw_landscape_grouped_answer_box(
                pdf_canvas,
                spec,
                fonts,
                col_x[col],
                free_tops[col] - fragment_height,
                col_w,
                fragment_height,
                scan_color,
                [question],
            )
            free_tops[col] = free_tops[col] - fragment_height - 4 * mm
            remaining_height -= fragment_height
            placed = True
            if remaining_height <= 0:
                break
        if not placed:
            pdf_canvas.showPage()
            page_number += 1
            free_tops = _init_landscape_page(pdf_canvas, spec, fonts, page_number, col_x, col_w, page_h, scan_color)

    return page_number, free_tops


def _contiguous_question_groups(questions: list[Question]) -> list[list[Question]]:
    groups: list[list[Question]] = []
    for question in questions:
        if not groups or groups[-1][0].qtype != question.qtype:
            groups.append([question])
        else:
            groups[-1].append(question)
    return groups


def _pack_questions_for_column(
    spec: ExamSpec,
    remaining: list[tuple[Question, float]],
    available_height: float,
) -> tuple[list[Question], list[float], list[tuple[Question, float]]]:
    usable_height = max(0.0, available_height / mm - 8.0)
    if not remaining or usable_height <= 1.0:
        return [], [], remaining

    packed_questions: list[Question] = []
    packed_weights: list[float] = []
    used_height = 0.0
    next_remaining = list(remaining)

    while next_remaining:
        question, remaining_height = next_remaining[0]
        weight = max(1.0, remaining_height / mm)
        force_full_column = _needs_full_column(question, spec)
        if not packed_questions:
            if force_full_column:
                packed_questions.append(question)
                packed_weights.append(usable_height)
                next_remaining.pop(0)
                return packed_questions, packed_weights, next_remaining
            if weight > usable_height:
                packed_questions.append(question)
                packed_weights.append(usable_height)
                leftover = remaining_height - available_height
                if leftover > 1.0:
                    next_remaining[0] = (question, leftover)
                else:
                    next_remaining.pop(0)
                return packed_questions, packed_weights, next_remaining
            packed_questions.append(question)
            packed_weights.append(weight)
            used_height += weight
            next_remaining.pop(0)
            continue
        if force_full_column:
            break
        if used_height + weight > usable_height:
            break
        packed_questions.append(question)
        packed_weights.append(weight)
        used_height += weight
        next_remaining.pop(0)

    return packed_questions, packed_weights, next_remaining


def _draw_landscape_grouped_type_flow(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    questions: list[Question],
    col_x: list[float],
    col_w: float,
    box_bottom: float,
    free_tops: list[float],
    page_number: int,
    page_h: float,
    scan_color,
) -> tuple[int, list[float]]:
    remaining = [(question, _subjective_height(question, spec)) for question in questions]
    min_column_height = 42 * mm

    while remaining:
        ordered_cols = sorted(range(3), key=lambda col: free_tops[col], reverse=True)
        placed_any = False
        for col in ordered_cols:
            available_height = free_tops[col] - box_bottom
            if available_height < min_column_height:
                continue
            packed_questions, packed_weights, remaining = _pack_questions_for_column(spec, remaining, available_height)
            if not packed_questions:
                continue
            _draw_landscape_grouped_answer_box(
                pdf_canvas,
                spec,
                fonts,
                col_x[col],
                box_bottom,
                col_w,
                available_height,
                scan_color,
                packed_questions,
                packed_weights,
            )
            free_tops[col] = box_bottom - 1 * mm
            placed_any = True
            if not remaining:
                break
        if remaining and not placed_any:
            pdf_canvas.showPage()
            page_number += 1
            free_tops = _init_landscape_page(pdf_canvas, spec, fonts, page_number, col_x, col_w, page_h, scan_color)

    return page_number, free_tops


def _draw_landscape_full_span_essay(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    questions: list[Question],
    col_x: list[float],
    col_w: float,
    box_bottom: float,
    free_tops: list[float],
    page_number: int,
    page_h: float,
    scan_color,
) -> tuple[int, list[float]]:
    if not questions:
        return page_number, free_tops
    question = questions[0]
    y_top = min(free_tops)
    warning_left = col_x[0]
    warning_width = (col_x[-1] + col_w) - col_x[0]
    title = _question_answer_sheet_title(question)
    title_y = y_top - 4 * mm
    box_top = y_top - 10 * mm
    box_height = max(80 * mm, box_top - box_bottom)
    row_gap = _essay_grid_row_gap(spec)
    cell = _essay_grid_cell_size(question, spec)

    pdf_canvas.saveState()
    _draw_landscape_warning(pdf_canvas, fonts, warning_left, title_y + 4 * mm, warning_width, scan_color)
    _draw_landscape_warning(pdf_canvas, fonts, warning_left, box_bottom + 2 * mm, warning_width, scan_color)
    pdf_canvas.setFillColor(colors.black)
    pdf_canvas.setFont(font_name_for_text(title, fonts), 8.0)
    pdf_canvas.drawString(warning_left + 2 * mm, title_y, title)

    for column_index, column_x in enumerate(col_x):
        pdf_canvas.setStrokeColor(scan_color)
        pdf_canvas.setLineWidth(0.65)
        pdf_canvas.roundRect(column_x, box_bottom, col_w, box_height, 4 * mm, stroke=1, fill=0)
        inner_x = column_x + 3 * mm
        inner_y = box_bottom + 5 * mm
        inner_w = col_w - 6 * mm
        inner_h = box_height - 10 * mm
        pdf_canvas.setStrokeColor(colors.black)
        pdf_canvas.setLineWidth(0.55)
        pdf_canvas.rect(inner_x, inner_y, inner_w, inner_h, stroke=1, fill=0)

        usable_w = max(cell, inner_w - 4 * mm)
        usable_h = max(cell, inner_h - 4 * mm)
        columns = max(1, int(usable_w // cell))
        rows = max(1, int((usable_h + row_gap) // (cell + row_gap)))
        start_x = inner_x + (inner_w - columns * cell) / 2.0
        start_y = inner_y + inner_h - 2 * mm
        for row in range(rows):
            row_top = start_y - row * (cell + row_gap)
            row_bottom = row_top - cell
            if row_bottom < inner_y + 2 * mm:
                break
            for col in range(columns):
                cell_x = start_x + col * cell
                pdf_canvas.rect(cell_x, row_bottom, cell, cell, stroke=1, fill=0)
    pdf_canvas.restoreState()

    next_top = box_bottom - 1 * mm
    for idx in range(len(free_tops)):
        free_tops[idx] = next_top
    return page_number, free_tops


def _draw_landscape_visual(
    pdf_canvas: canvas.Canvas,
    fonts: dict[str, str],
    visual: dict,
    x: float,
    y: float,
    width: float,
    height: float,
) -> None:
    visual_type = str(visual.get("type", "")).lower()
    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(colors.black)
    pdf_canvas.setFillColor(colors.black)
    pdf_canvas.setLineWidth(0.65)
    if visual_type == "geometry":
        shape = str(visual.get("shape", "pyramid")).lower()
        if shape in {"pyramid", "棱锥"}:
            base = [
                (x + width * 0.26, y + height * 0.18),
                (x + width * 0.62, y + height * 0.12),
                (x + width * 0.84, y + height * 0.28),
                (x + width * 0.38, y + height * 0.33),
            ]
            top = (x + width * 0.35, y + height * 0.86)
            for start, end in zip(base, base[1:] + base[:1]):
                pdf_canvas.line(start[0], start[1], end[0], end[1])
            for point in base:
                pdf_canvas.line(top[0], top[1], point[0], point[1])
            pdf_canvas.setDash(4, 2)
            pdf_canvas.line(base[0][0], base[0][1], base[2][0], base[2][1])
            pdf_canvas.line(top[0], top[1], x + width * 0.54, y + height * 0.31)
            pdf_canvas.setDash()
            labels = visual.get("labels") or ["A", "B", "C", "D", "P"]
            pdf_canvas.setFont(fonts["english"], 6.6)
            for label, point in zip(labels[:4], base):
                pdf_canvas.drawCentredString(point[0], point[1] - 4.4 * mm, str(label))
            if len(labels) > 4:
                pdf_canvas.drawCentredString(top[0], top[1] + 1.8 * mm, str(labels[4]))
        else:
            pdf_canvas.rect(x + width * 0.18, y + height * 0.18, width * 0.45, height * 0.45, stroke=1, fill=0)
            pdf_canvas.line(x + width * 0.18, y + height * 0.63, x + width * 0.34, y + height * 0.78)
            pdf_canvas.line(x + width * 0.63, y + height * 0.63, x + width * 0.79, y + height * 0.78)
            pdf_canvas.line(x + width * 0.79, y + height * 0.78, x + width * 0.34, y + height * 0.78)
            pdf_canvas.line(x + width * 0.79, y + height * 0.78, x + width * 0.79, y + height * 0.33)
    elif visual_type == "table":
        rows = list(visual.get("rows") or [])[:4]
        headers = list(visual.get("headers") or [])
        table_rows = ([headers] if headers else []) + rows
        if table_rows:
            row_h = min(height / max(1, len(table_rows)), 7 * mm)
            col_count = max(len(row) for row in table_rows)
            col_w = width / max(1, col_count)
            for r, row in enumerate(table_rows):
                cy = y + height - (r + 1) * row_h
                for c_index in range(col_count):
                    cx = x + c_index * col_w
                    pdf_canvas.rect(cx, cy, col_w, row_h, stroke=1, fill=0)
                    text = str(row[c_index]) if c_index < len(row) else ""
                    pdf_canvas.setFont(font_name_for_text(text, fonts), 5.8)
                    pdf_canvas.drawCentredString(cx + col_w / 2, cy + row_h * 0.32, text[:8])
    caption = visual.get("caption")
    if caption:
        pdf_canvas.setFont(fonts["body"], 6.2)
        pdf_canvas.drawCentredString(x + width / 2, y - 2 * mm, str(caption))
    pdf_canvas.restoreState()


def _draw_landscape_candidate_panel(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    x: float,
    y_top: float,
    width: float,
    scan_color,
) -> float:
    fields = _candidate_fields(spec)
    title = str(spec.paper.answer_sheet.get("sheet_exam_title") or spec.paper.title)
    sheet_title = str(spec.paper.answer_sheet.get("sheet_title") or f"{spec.paper.subject}答题卡")
    pdf_canvas.saveState()
    pdf_canvas.setFillColor(scan_color)
    pdf_canvas.setFont(fonts["title"], 12)
    pdf_canvas.drawCentredString(x + width / 2, y_top, title)
    pdf_canvas.setFillColor(colors.black)
    pdf_canvas.setFont(fonts["title"], 13.5)
    pdf_canvas.drawCentredString(x + width / 2, y_top - 8.5 * mm, sheet_title)

    pdf_canvas.setFont(fonts["body"], 8.2)
    top_row_y = y_top - 23 * mm
    bottom_row_y = top_row_y - 11 * mm
    pdf_canvas.drawString(x + 2 * mm, top_row_y, fields[0] if fields else "姓名")
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.line(x + 15 * mm, top_row_y - 1.2 * mm, x + 52 * mm, top_row_y - 1.2 * mm)

    cert_label_x = x + 58 * mm
    pdf_canvas.setFillColor(colors.black)
    pdf_canvas.drawString(cert_label_x, top_row_y, fields[1] if len(fields) > 1 else "准考证号")
    digit_x = cert_label_x + 18 * mm
    digits = max(6, min(int(spec.paper.answer_sheet.get("admission_digits", 10)), 12))
    digit_w = min(4.8 * mm, (x + width - digit_x - 2 * mm) / digits)
    for index in range(digits):
        pdf_canvas.rect(digit_x + index * digit_w, top_row_y - 3.2 * mm, digit_w, 7.2 * mm, stroke=1, fill=0)

    left_bottom_label = fields[2] if len(fields) > 2 else "考场号"
    right_bottom_label = fields[3] if len(fields) > 3 else "座位号"
    pdf_canvas.setFillColor(colors.black)
    pdf_canvas.drawString(x + 2 * mm, bottom_row_y, left_bottom_label)
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.line(x + 14 * mm, bottom_row_y - 1.2 * mm, x + 34 * mm, bottom_row_y - 1.2 * mm)
    pdf_canvas.setFillColor(colors.black)
    pdf_canvas.drawString(x + 40 * mm, bottom_row_y, right_bottom_label)
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.line(x + 52 * mm, bottom_row_y - 1.2 * mm, x + 72 * mm, bottom_row_y - 1.2 * mm)

    example_y = bottom_row_y - 20 * mm
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.rect(x + 3 * mm, example_y, 67 * mm, 18 * mm, stroke=1, fill=0)
    pdf_canvas.setFillColor(scan_color)
    pdf_canvas.setFont(fonts["title"], 7.6)
    pdf_canvas.drawString(x + 5 * mm, example_y + 12.5 * mm, "填涂样例")
    pdf_canvas.drawString(x + 36 * mm, example_y + 6 * mm, "缺考标识")
    pdf_canvas.setFont(fonts["body"], 5.8)
    pdf_canvas.drawString(x + 5 * mm, example_y + 5.8 * mm, "正确填涂")
    pdf_canvas.setFillColor(colors.black)
    pdf_canvas.rect(x + 20 * mm, example_y + 5.2 * mm, 4.2 * mm, 2.8 * mm, stroke=0, fill=1)
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.rect(x + 54 * mm, example_y + 5.1 * mm, 4.6 * mm, 4.6 * mm, stroke=1, fill=0)

    notice_x = x + 3 * mm
    notice_y = example_y - 20 * mm
    notice_w = width - 6 * mm
    notice_h = 19 * mm
    pdf_canvas.setStrokeColor(scan_color)
    pdf_canvas.rect(notice_x, notice_y, notice_w, notice_h, stroke=1, fill=0)
    pdf_canvas.setFillColor(scan_color)
    pdf_canvas.setFont(fonts["title"], 7.4)
    _draw_vertical_text(pdf_canvas, notice_x + 4 * mm, notice_y + notice_h - 5 * mm, "注意事项", fonts["title"], 8.0)
    text = "1.答题前，先将自己的姓名、准考证号、考场号、座位号填写在试卷和答题卡上，并认真核准条形码信息。 2.选择题用2B铅笔填涂；非选择题用黑色字迹签字笔作答。     3.请在黑色矩形边框限定区域内作答，超出区域答案无效。 4.保持卡面整洁，不折叠、不破损。"
    _draw_wrapped_lines(pdf_canvas, text, notice_x + 9 * mm, notice_y + notice_h - 5 * mm, notice_w - 12 * mm, fonts["body"], 5.7, 3.3 * mm)

    barcode_x = x + 74 * mm
    barcode_y = example_y + 1 * mm
    barcode_w = width - 78 * mm
    barcode_h = 21.3 * mm
    _draw_dotted_box(pdf_canvas, barcode_x, barcode_y, barcode_w, barcode_h, scan_color)
    pdf_canvas.setFillColor(scan_color)
    pdf_canvas.setFont(fonts["title"], 9.2)
    pdf_canvas.drawCentredString(barcode_x + barcode_w / 2, barcode_y + barcode_h / 2 - 1 * mm, "贴条形码区")

    pdf_canvas.restoreState()
    return notice_y - 5 * mm


def _draw_landscape_objective_block(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    x: float,
    y_top: float,
    width: float,
    scan_color,
) -> float:
    questions = spec.objective_questions
    if not questions:
        return y_top
    height = _landscape_objective_height(spec, questions, width)
    y = y_top - height
    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(colors.black)
    pdf_canvas.setLineWidth(0.55)
    pdf_canvas.rect(x, y, width, height, stroke=1, fill=0)
    groups = _landscape_objective_group_count(spec, questions, width)
    group_rows = max(1, ceil(max(1, len(questions)) / (groups * OBJECTIVE_QUESTIONS_PER_GROUP)))
    rows = group_rows * OBJECTIVE_QUESTIONS_PER_GROUP
    col_w = width / groups
    row_h = 4.6 * mm
    row_gap = _objective_group_row_gap(spec)
    _draw_objective_top_ocr_marks_a3(pdf_canvas)
    first_row_marker_y = y + height - 13 * mm - 1.3 * mm
    _draw_objective_left_ocr_marks(pdf_canvas, x, first_row_marker_y, rows, row_h)
    pdf_canvas.setFillColor(scan_color)
    pdf_canvas.setFont(fonts["title"], 8.3)
    pdf_canvas.drawString(x + 3 * mm, y + height - 7.5 * mm, "选择题")
    for offset, question in enumerate(questions):
        group_index = offset // OBJECTIVE_QUESTIONS_PER_GROUP
        within_group = offset % OBJECTIVE_QUESTIONS_PER_GROUP
        group_col = group_index % groups
        group_row = group_index // groups
        tx = x + group_col * col_w + 3 * mm
        row_index = group_row * OBJECTIVE_QUESTIONS_PER_GROUP + within_group
        ty = y + height - 13 * mm - row_index * row_h - group_row * row_gap
        pdf_canvas.setFillColor(colors.black)
        pdf_canvas.setFont(fonts["english"], 6.5)
        pdf_canvas.drawRightString(tx + 4.2 * mm, ty, str(question.number))
        pdf_canvas.setFillColor(scan_color)
        labels = question.option_labels[: len(question.options)] or ["A", "B", "C", "D"]
        usable_w = max(16 * mm, col_w - 11 * mm)
        step = min(OBJECTIVE_OPTION_SPACING_A3, usable_w / max(1, len(labels)))
        font_size = 5.8 if step >= 5.2 * mm else 5.2
        pdf_canvas.setFont(fonts["english"], font_size)
        labels = question.option_labels[: len(question.options)] or ["A", "B", "C", "D"]
        ox = tx + 7 * mm
        for label in labels:
            pdf_canvas.drawString(ox, ty, f"[{label}]")
            ox += step
    pdf_canvas.restoreState()
    return y - 4 * mm


def _draw_landscape_fill_block(
    pdf_canvas: canvas.Canvas,
    spec: ExamSpec,
    fonts: dict[str, str],
    x: float,
    y_top: float,
    width: float,
    scan_color,
) -> float:
    questions = [question for question in spec.subjective_questions if question.qtype == "fill_blank"]
    if not questions:
        return y_top
    item_columns, item_w, rows, row_heights, height = _landscape_fill_layout(
        questions,
        fonts,
        width,
        _show_fill_blank_prompt(spec),
    )
    y = y_top - height
    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(colors.black)
    pdf_canvas.setLineWidth(0.55)
    pdf_canvas.rect(x, y, width, height, stroke=1, fill=0)
    pdf_canvas.setFillColor(scan_color)
    pdf_canvas.setFont(fonts["title"], 8.3)
    pdf_canvas.drawString(x + 3 * mm, y + height - 7 * mm, "填空题")
    inner_x = x + 3 * mm
    cursor_y = y + height - 15 * mm
    item_gap = 3 * mm
    for row_items, row_h in zip(rows, row_heights):
        item_x = inner_x
        for question, preview_lines, entry_h in row_items:
            text_y = cursor_y - 1.5 * mm
            pdf_canvas.setFillColor(colors.black)
            label = f"{question.number}.({format_score(question.score)}分)"
            pdf_canvas.setFont(font_name_for_text(label, fonts), 6.8)
            pdf_canvas.drawString(item_x, text_y, label)
            preview_x = item_x + max(7 * mm, min(item_w * 0.42, 18 * mm))
            if preview_lines:
                pdf_canvas.setFont(fonts["body"], 6.0)
                preview_y = text_y
                for line in preview_lines:
                    pdf_canvas.drawString(preview_x, preview_y, line)
                    preview_y -= 3.2 * mm
            line_y = cursor_y - entry_h + 4.5 * mm
            pdf_canvas.setStrokeColor(scan_color)
            pdf_canvas.line(preview_x, line_y, item_x + item_w - 2 * mm, line_y)
            item_x += item_w + item_gap
        cursor_y -= row_h + 2.5 * mm
    pdf_canvas.restoreState()
    return y - 4 * mm


def _render_a3_landscape_answer_sheet_pdf(spec: ExamSpec, output_path: str | Path) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fonts = register_exam_fonts(spec.paper.fonts)
    scan_color = _safe_hex_color(spec.paper.answer_sheet.get("scan_color"))
    page_w, page_h = landscape(A3)
    pdf_canvas = canvas.Canvas(str(output), pagesize=(page_w, page_h))

    fill_questions = [question for question in spec.subjective_questions if question.qtype == "fill_blank"]
    long_questions = [question for question in spec.subjective_questions if question.qtype != "fill_blank"]
    essay_questions = [question for question in long_questions if question.qtype == "essay"]
    regular_questions = [question for question in long_questions if question.qtype != "essay"]
    profile = _profile_for_spec(spec)
    col_x = [15.5 * mm, 147 * mm, 279 * mm]
    col_w = 126.5 * mm
    box_top = _landscape_page_top(page_h)
    box_bottom = 14.5 * mm

    page_number = 1
    free_tops = _init_landscape_page(pdf_canvas, spec, fonts, page_number, col_x, col_w, page_h, scan_color)

    objective_slot = _find_landscape_slot(
        free_tops,
        box_bottom,
        col_x,
        col_w,
        [1, 2, 3],
        lambda block_width: _landscape_objective_height(spec, spec.objective_questions, block_width - 6 * mm),
        preferred_starts=[0],
    )
    if objective_slot:
        start, span, y_top, slot_width, _ = objective_slot
        draw_width = slot_width - 6 * mm
        bottom_y = _draw_landscape_objective_block(pdf_canvas, spec, fonts, col_x[start] + 3 * mm, y_top, draw_width, scan_color)
        _occupy_landscape_slot(free_tops, start, span, bottom_y)

    if fill_questions:
        placed = False
        while not placed:
            fill_slot = _find_landscape_slot(
                free_tops,
                box_bottom,
                col_x,
                col_w,
                [1, 2, 3],
                lambda block_width: _landscape_fill_layout(
                    fill_questions,
                    fonts,
                    block_width - 6 * mm,
                    _show_fill_blank_prompt(spec),
                )[4],
                preferred_starts=[0, 1, 2],
            )
            if fill_slot:
                start, span, y_top, slot_width, _ = fill_slot
                draw_width = slot_width - 6 * mm
                bottom_y = _draw_landscape_fill_block(pdf_canvas, spec, fonts, col_x[start] + 3 * mm, y_top, draw_width, scan_color)
                _occupy_landscape_slot(free_tops, start, span, bottom_y)
                placed = True
            else:
                pdf_canvas.showPage()
                page_number += 1
                free_tops = _init_landscape_page(pdf_canvas, spec, fonts, page_number, col_x, col_w, page_h, scan_color)

    if _group_same_type_subjective_boxes(spec):
        for group in _contiguous_question_groups(long_questions):
            if group and group[0].qtype == "essay" and profile == "chinese":
                pdf_canvas.showPage()
                page_number += 1
                free_tops = _init_landscape_page(pdf_canvas, spec, fonts, page_number, col_x, col_w, page_h, scan_color)
            if group and group[0].qtype == "essay" and _uses_full_span_essay(spec):
                page_number, free_tops = _draw_landscape_full_span_essay(
                    pdf_canvas,
                    spec,
                    fonts,
                    group,
                    col_x,
                    col_w,
                    box_bottom,
                    free_tops,
                    page_number,
                    page_h,
                    scan_color,
                )
            else:
                page_number, free_tops = _draw_landscape_grouped_type_flow(
                    pdf_canvas,
                    spec,
                    fonts,
                    group,
                    col_x,
                    col_w,
                    box_bottom,
                    free_tops,
                    page_number,
                    page_h,
                    scan_color,
                )
    else:
        for question in regular_questions:
            placed = False
            while not placed:
                slot = _find_landscape_slot(
                    free_tops,
                    box_bottom,
                    col_x,
                    col_w,
                    [1, 2, 3],
                    lambda _block_width, q=question: _subjective_height(q, spec),
                )
                if slot:
                    start, span, y_top, slot_width, height = slot
                    _draw_landscape_grouped_answer_box(
                        pdf_canvas,
                        spec,
                        fonts,
                        col_x[start],
                        y_top - height,
                        slot_width,
                        height,
                        scan_color,
                        [question],
                    )
                    _occupy_landscape_slot(free_tops, start, span, y_top - height - 4 * mm)
                    placed = True
                else:
                    pdf_canvas.showPage()
                    page_number += 1
                    free_tops = _init_landscape_page(pdf_canvas, spec, fonts, page_number, col_x, col_w, page_h, scan_color)

    if essay_questions and not _group_same_type_subjective_boxes(spec):
        if profile == "chinese":
            if page_number == 1:
                pdf_canvas.showPage()
                page_number = 2
            else:
                pdf_canvas.showPage()
                page_number += 1
            free_tops = _init_landscape_page(pdf_canvas, spec, fonts, page_number, col_x, col_w, page_h, scan_color)

        for question in essay_questions:
            if profile == "chinese" and _uses_full_span_essay(spec):
                page_number, free_tops = _draw_landscape_full_span_essay(
                    pdf_canvas,
                    spec,
                    fonts,
                    [question],
                    col_x,
                    col_w,
                    box_bottom,
                    free_tops,
                    page_number,
                    page_h,
                    scan_color,
                )
            else:
                page_number, free_tops = _draw_landscape_single_column_flow(
                    pdf_canvas,
                    spec,
                    fonts,
                    question,
                    col_x,
                    col_w,
                    box_bottom,
                    free_tops,
                    page_number,
                    page_h,
                    scan_color,
                )

    pdf_canvas.save()
    return output


def render_answer_sheet_pdf(spec: ExamSpec, output_path: str | Path) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fonts = register_exam_fonts(spec.paper.fonts)

    if _uses_a3_landscape_answer_sheet(spec):
        return _render_a3_landscape_answer_sheet_pdf(spec, output)

    pdf_canvas = canvas.Canvas(str(output), pagesize=A4)
    page_number = 1
    y = _draw_answer_sheet_header(pdf_canvas, spec, fonts, page_number, False)
    y, page_number = _draw_objective_block(pdf_canvas, spec, fonts, y, page_number)

    left, right, scan_color = 25 * mm, A4[0] - 13 * mm, _safe_hex_color(spec.paper.answer_sheet.get("scan_color"))
    bottom_limit = 18 * mm
    questions = spec.subjective_questions
    index = 0
    while index < len(questions):
        current_type = questions[index].qtype
        group: list[Question] = []
        group_height = 0.0
        while index < len(questions) and questions[index].qtype == current_type:
            next_height = _subjective_height(questions[index], spec)
            if group and y - (group_height + next_height) < bottom_limit:
                break
            if not group and y - next_height < bottom_limit:
                break
            group.append(questions[index])
            group_height += next_height
            index += 1

        if not group:
            pdf_canvas.showPage()
            page_number += 1
            y = _draw_answer_sheet_header(pdf_canvas, spec, fonts, page_number, True)
            continue

        group_bottom = _draw_grouped_answer_region(pdf_canvas, spec, fonts, left, y, right - left, group, scan_color)
        y = group_bottom - 5 * mm

    pdf_canvas.save()
    return output

    for question in spec.subjective_questions:
        height = _subjective_height(question, spec)
        if y - height < bottom_limit:
            pdf_canvas.showPage()
            page_number += 1
            y = _draw_answer_sheet_header(pdf_canvas, spec, fonts, page_number, True)
        title = f"{question.number}. "
        if question.subquestions:
            title += "（1）"
        _draw_answer_region(
            pdf_canvas,
            fonts,
            left,
            y,
            right - left,
            height,
            scan_color,
            title,
            float(spec.paper.answer_sheet.get("subjective_line_gap_mm", 8)) * mm,
            bool(spec.paper.answer_sheet.get("ocr_guide", True)),
            use_grid=_uses_answer_grid(question, spec),
        )
        y -= height + 5 * mm

    pdf_canvas.save()
    return output


def _format_answer(value) -> str:
    if isinstance(value, list):
        return "；".join(str(item) for item in value)
    if isinstance(value, dict):
        return "；".join(f"{key}: {val}" for key, val in value.items())
    return str(value)


def render_answer_key_pdf(spec: ExamSpec, output_path: str | Path) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fonts = register_exam_fonts(spec.paper.fonts)
    styles = _build_styles(fonts)
    answer_key = build_answer_key(spec)

    doc = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
    )
    with TemporaryDirectory(prefix="formula-answer-key-", dir=output.parent) as formula_dir:
        formula_renderer = FormulaRenderer(formula_dir)
        story = [
            _paragraph(_text_to_markup(answer_key["title"], fonts, formula_renderer, styles["answer_title"].fontSize), styles["answer_title"]),
            _paragraph(
                _text_to_markup(
                    f"科目：{spec.paper.subject}　满分：{format_score(spec.paper.total_score)} 分",
                    fonts,
                    formula_renderer,
                    styles["answer_body"].fontSize,
                ),
                styles["answer_body"],
            ),
            Spacer(1, 4 * mm),
        ]
        include_explanations = bool(spec.paper.answer_key.get("include_explanations", True))
        include_rubric = bool(spec.paper.answer_key.get("include_rubric", True))
        for section in spec.sections:
            story.append(
                _paragraph(
                    _text_to_markup(section.title, fonts, formula_renderer, styles["answer_section"].fontSize),
                    styles["answer_section"],
                )
            )
            for question in section.questions:
                answer = _format_answer(question.answer) if question.answer not in (None, "") else "未填写"
                html = f"<b>{_text_to_markup(f'{question.number}.', fonts, formula_renderer, styles['answer_body'].fontSize)}</b> "
                html += _text_to_markup(f"答案：{answer}", fonts, formula_renderer, styles["answer_body"].fontSize)
                if include_explanations and question.explanation:
                    html += "<br/>" + _text_to_markup(
                        f"解析：{question.explanation}",
                        fonts,
                        formula_renderer,
                        styles["answer_body"].fontSize,
                    )
                if include_rubric and question.scoring_rubric:
                    rubric = "；".join(question.scoring_rubric)
                    html += "<br/>" + _text_to_markup(
                        f"评分参考：{rubric}",
                        fonts,
                        formula_renderer,
                        styles["answer_body"].fontSize,
                    )
                story.append(_paragraph(html, styles["answer_body"]))
                story.append(Spacer(1, 1.5 * mm))
        doc.build(story)
    return output
