from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .bootstrap import ensure_local_packages
from .formula_validation import collect_formula_warnings

ensure_local_packages()

import yaml

VALID_QUESTION_TYPES = {"choice", "multiple_choice", "fill_blank", "short_answer", "essay"}
VALID_VISUAL_TYPES = {"image", "table", "geometry", "coordinate"}

DEFAULT_NOTICES = [
    "答题前，考生务必将自己的姓名、准考证号、座位号填写在指定位置。",
    "选择题部分请使用 2B 铅笔规范填涂；非选择题部分请使用 0.5 毫米黑色签字笔作答。",
    "请在答题卡各题目的规定区域内作答，超出答题区域书写的答案无效。",
    "考试结束后，将试卷和答题卡一并交回。",
]

DEFAULT_CANDIDATE_FIELDS = ["姓名", "准考证号", "考场号", "座位号"]
DEFAULT_ANSWER_SHEET = {
    "page_size": "A4",
    "template": "standard",
    "objective_columns": 4,
    "objective_group_row_gap_mm": 1.0,
    "subjective_default_lines": 10,
    "subjective_line_gap_mm": 8,
    "subjective_style": "auto",
    "subjective_group_same_type": True,
    "essay_grid_cell_mm": 8,
    "essay_grid_row_gap_mm": 1.5,
    "essay_full_span": "auto",
    "hard_question_layout": "auto",
    "hard_question_count": 2,
    "hard_question_extra_height_mm": 12,
    "full_column_question_count": 1,
    "fill_blank_show_stem": False,
    "admission_digits": 10,
    "ocr_guide": True,
    "scan_color": "#c00072",
    "crop_line": True,
    "side_bar": True,
    "top_code_blocks": True,
}
DEFAULT_ANSWER_KEY = {
    "include_explanations": True,
    "include_rubric": True,
}
DEFAULT_OPTION_LABELS = ["A", "B", "C", "D"]


@dataclass
class Question:
    number: int
    qtype: str
    stem: str
    score: float
    options: list[str] = field(default_factory=list)
    option_labels: list[str] = field(default_factory=list)
    subquestions: list[str] = field(default_factory=list)
    answer_lines: int = 0
    answer_box_height_mm: float | None = None
    blanks: int = 0
    note: str = ""
    visuals: list[dict[str, Any]] = field(default_factory=list)
    answer: Any = ""
    explanation: str = ""
    scoring_rubric: list[str] = field(default_factory=list)


@dataclass
class Section:
    title: str
    instruction: str
    question_type: str
    score_per_question: float
    option_labels: list[str]
    content_hint: str = ""
    questions: list[Question] = field(default_factory=list)


@dataclass
class PaperMeta:
    title: str
    subject: str
    subtitle: str
    year: str
    region: str
    layout_profile: str
    security_label: str
    paper_type: str
    paper_pages: int
    total_score: float
    duration_minutes: int
    candidate_fields: list[str]
    notices: list[str]
    fonts: dict[str, str]
    answer_sheet: dict[str, Any]
    answer_key: dict[str, Any]
    ai_guidance: dict[str, Any]


@dataclass
class ExamSpec:
    paper: PaperMeta
    sections: list[Section]
    source_dir: Path = field(default_factory=lambda: Path.cwd())

    @property
    def question_count(self) -> int:
        return sum(len(section.questions) for section in self.sections)

    @property
    def computed_total_score(self) -> float:
        return round(sum(question.score for section in self.sections for question in section.questions), 2)

    @property
    def objective_questions(self) -> list[Question]:
        return [
            question
            for section in self.sections
            for question in section.questions
            if question.qtype in {"choice", "multiple_choice"}
        ]

    @property
    def subjective_questions(self) -> list[Question]:
        return [
            question
            for section in self.sections
            for question in section.questions
            if question.qtype not in {"choice", "multiple_choice"}
        ]


def _as_string(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value).strip()


def _as_float(value: Any, default: float = 0.0) -> float:
    if value in (None, ""):
        return default
    return float(value)


def _as_int(value: Any, default: int = 0) -> int:
    if value in (None, ""):
        return default
    return int(value)


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def default_answer_lines(question_type: str) -> int:
    if question_type == "fill_blank":
        return 3
    if question_type == "short_answer":
        return 8
    if question_type == "essay":
        return 16
    return 0


def infer_layout_profile(subject: str) -> str:
    if "语文" in subject:
        return "chinese"
    if "英语" in subject or "外语" in subject:
        return "english"
    if "数学" in subject or "物理" in subject or "化学" in subject or "生物" in subject:
        return "math"
    return "standard"


def placeholder_question(question_type: str, number: int, score: float, option_labels: list[str]) -> dict[str, Any]:
    base = {
        "stem": f"待补充：请完善第 {number} 题题干。",
        "score": score,
    }
    if question_type == "choice":
        base["options"] = [f"待补充选项 {label}" for label in option_labels]
    if question_type == "multiple_choice":
        base["options"] = [f"待补充选项 {label}" for label in option_labels]
    if question_type == "fill_blank":
        base["blanks"] = 1
        base["answer_lines"] = 3
    if question_type in {"short_answer", "essay"}:
        base["subquestions"] = []
        base["answer_lines"] = default_answer_lines(question_type)
    base["answer"] = "待补充：请填写本题参考答案。"
    base["explanation"] = "待补充：请给出必要的解析或评分说明。"
    return base


def load_exam_spec(path: str | Path) -> ExamSpec:
    spec_path = Path(path)
    raw = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("试卷配置文件必须是 YAML 对象。")
    return exam_spec_from_mapping(raw, source_dir=spec_path.parent)


def exam_spec_from_mapping(raw: dict[str, Any], source_dir: str | Path | None = None) -> ExamSpec:
    paper_raw = raw.get("paper") or {}
    sections_raw = raw.get("sections") or []

    if not isinstance(paper_raw, dict):
        raise ValueError("paper 字段必须是对象。")
    if not isinstance(sections_raw, list) or not sections_raw:
        raise ValueError("sections 字段必须是非空列表。")

    subject = _as_string(paper_raw.get("subject"), "未命名科目")
    paper = PaperMeta(
        title=_as_string(paper_raw.get("title"), "普通高等学校招生全国统一考试模拟卷"),
        subject=subject,
        subtitle=_as_string(paper_raw.get("subtitle")),
        year=_as_string(paper_raw.get("year")),
        region=_as_string(paper_raw.get("region"), "全国卷风格"),
        layout_profile=_as_string(paper_raw.get("layout_profile"), infer_layout_profile(subject)),
        security_label=_as_string(paper_raw.get("security_label"), "绝密★启用前"),
        paper_type=_as_string(paper_raw.get("paper_type"), "A"),
        paper_pages=_as_int(paper_raw.get("paper_pages"), 0),
        total_score=_as_float(paper_raw.get("total_score"), 150.0),
        duration_minutes=_as_int(paper_raw.get("duration_minutes"), 120),
        candidate_fields=list(paper_raw.get("candidate_fields") or DEFAULT_CANDIDATE_FIELDS),
        notices=list(paper_raw.get("notices") or DEFAULT_NOTICES),
        fonts=dict(paper_raw.get("fonts") or {}),
        answer_sheet={**DEFAULT_ANSWER_SHEET, **dict(paper_raw.get("answer_sheet") or {})},
        answer_key={**DEFAULT_ANSWER_KEY, **dict(paper_raw.get("answer_key") or {})},
        ai_guidance=dict(paper_raw.get("ai_guidance") or {}),
    )

    sections: list[Section] = []
    question_number = 1

    for section_index, section_raw in enumerate(sections_raw, start=1):
        if not isinstance(section_raw, dict):
            raise ValueError(f"第 {section_index} 个 section 必须是对象。")

        question_type = _as_string(section_raw.get("question_type"), "choice")
        if question_type not in VALID_QUESTION_TYPES:
            raise ValueError(f"不支持的题型：{question_type}")

        option_labels = list(section_raw.get("option_labels") or DEFAULT_OPTION_LABELS)
        score_per_question = _as_float(section_raw.get("score_per_question"), 0.0)
        questions_raw = list(section_raw.get("questions") or [])
        question_count = _as_int(section_raw.get("question_count"), len(questions_raw))

        if not questions_raw and question_count > 0:
            questions_raw = [
                placeholder_question(question_type, index, score_per_question, option_labels)
                for index in range(1, question_count + 1)
            ]

        questions: list[Question] = []
        for raw_question in questions_raw:
            if not isinstance(raw_question, dict):
                raise ValueError(f"题目配置必须是对象：{raw_question}")

            qtype = _as_string(raw_question.get("type"), question_type)
            if qtype not in VALID_QUESTION_TYPES:
                raise ValueError(f"不支持的题型：{qtype}")

            question_option_labels = list(raw_question.get("option_labels") or option_labels)
            options = list(raw_question.get("options") or [])
            if qtype in {"choice", "multiple_choice"} and not options:
                options = [f"待补充选项 {label}" for label in question_option_labels]

            questions.append(
                Question(
                    number=question_number,
                    qtype=qtype,
                    stem=_as_string(raw_question.get("stem"), f"待补充：第 {question_number} 题题干。"),
                    score=_as_float(raw_question.get("score"), score_per_question),
                    options=options,
                    option_labels=question_option_labels,
                    subquestions=[_as_string(item) for item in raw_question.get("subquestions") or []],
                    answer_lines=_as_int(raw_question.get("answer_lines"), default_answer_lines(qtype)),
                    answer_box_height_mm=(
                        _as_float(raw_question.get("answer_box_height_mm"))
                        if raw_question.get("answer_box_height_mm") not in (None, "")
                        else None
                    ),
                    blanks=_as_int(raw_question.get("blanks"), 0),
                    note=_as_string(raw_question.get("note")),
                    visuals=[dict(item) for item in raw_question.get("visuals") or [] if isinstance(item, dict)],
                    answer=raw_question.get("answer", ""),
                    explanation=_as_string(raw_question.get("explanation")),
                    scoring_rubric=[_as_string(item) for item in _as_list(raw_question.get("scoring_rubric"))],
                )
            )
            question_number += 1

        sections.append(
            Section(
                title=_as_string(section_raw.get("title"), f"第 {section_index} 部分"),
                instruction=_as_string(section_raw.get("instruction")),
                question_type=question_type,
                score_per_question=score_per_question,
                option_labels=option_labels,
                content_hint=_as_string(section_raw.get("content_hint")),
                questions=questions,
            )
        )

    return ExamSpec(paper=paper, sections=sections, source_dir=Path(source_dir or Path.cwd()))


def validate_exam_spec(spec: ExamSpec) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not spec.sections:
        errors.append("至少需要一个 section。")

    if not spec.paper.title:
        errors.append("paper.title 不能为空。")

    if spec.paper.total_score <= 0:
        errors.append("paper.total_score 必须大于 0。")

    if spec.paper.duration_minutes <= 0:
        errors.append("paper.duration_minutes 必须大于 0。")

    for section in spec.sections:
        if not section.questions:
            warnings.append(f"{section.title} 没有题目。")
        for question in section.questions:
            if question.qtype in {"choice", "multiple_choice"}:
                if len(question.options) < 2:
                    errors.append(f"第 {question.number} 题为客观选择题，但选项少于 2 个。")
                if len(question.option_labels) < len(question.options):
                    errors.append(f"第 {question.number} 题的 option_labels 少于 options 数量。")
            if question.score <= 0:
                warnings.append(f"第 {question.number} 题分值未设置为正数。")
            for visual in question.visuals:
                visual_type = _as_string(visual.get("type"))
                if visual_type not in VALID_VISUAL_TYPES:
                    errors.append(f"第 {question.number} 题包含不支持的 visuals.type：{visual_type}")
                if visual_type == "table" and not visual.get("rows"):
                    warnings.append(f"第 {question.number} 题的表格没有 rows。")
                if visual_type == "image" and not visual.get("path"):
                    errors.append(f"第 {question.number} 题的图片 visual 缺少 path。")
            if question.answer in (None, ""):
                warnings.append(f"第 {question.number} 题未填写参考答案。")
            for field_name, field_value in _iter_question_text_fields(question):
                for formula_warning in collect_formula_warnings(field_value):
                    warnings.append(f"第 {question.number} 题 {field_name} 公式规范提示：{formula_warning}")

    if round(spec.paper.total_score, 2) != spec.computed_total_score:
        warnings.append(
            f"卷面总分为 {spec.paper.total_score:g}，但按题目累计得到 {spec.computed_total_score:g}。"
        )

    if len(spec.objective_questions) == 0:
        warnings.append("当前配置没有客观选择题，答题卡将只生成主观题作答区。")

    return errors, warnings


def _iter_question_text_fields(question: Question) -> list[tuple[str, str]]:
    fields: list[tuple[str, str]] = [
        ("stem", question.stem),
        ("note", question.note),
        ("explanation", question.explanation),
    ]
    fields.extend((f"option[{index}]", option) for index, option in enumerate(question.options, start=1))
    fields.extend((f"subquestion[{index}]", item) for index, item in enumerate(question.subquestions, start=1))
    fields.extend((f"scoring_rubric[{index}]", item) for index, item in enumerate(question.scoring_rubric, start=1))

    if isinstance(question.answer, str):
        fields.append(("answer", question.answer))
    elif isinstance(question.answer, list):
        fields.extend((f"answer[{index}]", _as_string(item)) for index, item in enumerate(question.answer, start=1))

    return [(name, value) for name, value in fields if value]


def build_answer_key(spec: ExamSpec) -> dict[str, Any]:
    return {
        "title": f"{spec.paper.title}参考答案",
        "subject": spec.paper.subject,
        "total_score": spec.paper.total_score,
        "include_explanations": bool(spec.paper.answer_key.get("include_explanations", True)),
        "include_rubric": bool(spec.paper.answer_key.get("include_rubric", True)),
        "sections": [
            {
                "title": section.title,
                "questions": [
                    {
                        "number": question.number,
                        "type": question.qtype,
                        "score": question.score,
                        "answer": question.answer,
                        "explanation": question.explanation,
                        "scoring_rubric": question.scoring_rubric,
                    }
                    for question in section.questions
                ],
            }
            for section in spec.sections
        ],
    }


def build_summary(spec: ExamSpec) -> dict[str, Any]:
    return {
        "title": spec.paper.title,
        "subject": spec.paper.subject,
        "question_count": spec.question_count,
        "objective_count": len(spec.objective_questions),
        "subjective_count": len(spec.subjective_questions),
        "declared_total_score": spec.paper.total_score,
        "computed_total_score": spec.computed_total_score,
        "duration_minutes": spec.paper.duration_minutes,
        "layout_profile": spec.paper.layout_profile,
        "paper_type": spec.paper.paper_type,
        "paper_pages": spec.paper.paper_pages,
        "answer_count": sum(
            1
            for section in spec.sections
            for question in section.questions
            if question.answer not in (None, "")
        ),
        "sections": [
            {
                "title": section.title,
                "question_type": section.question_type,
                "count": len(section.questions),
                "score": round(sum(question.score for question in section.questions), 2),
                "content_hint": section.content_hint,
            }
            for section in spec.sections
        ],
    }
