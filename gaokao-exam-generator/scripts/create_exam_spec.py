#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from exam_builder.bootstrap import ensure_local_packages, ensure_script_runtime

ensure_script_runtime(__file__, required_modules=("yaml",))
ensure_local_packages()

import yaml


PRESETS = {
    "gaokao-math": {
        "subject": "数学",
        "layout_profile": "math",
        "duration_minutes": 120,
        "total_score": 150,
        "answer_sheet": {
            "page_size": "A3_LANDSCAPE",
            "template": "gaokao_2024",
            "objective_columns": 4,
            "objective_groups": 3,
            "subjective_default_lines": 10,
            "subjective_line_gap_mm": 8,
            "admission_digits": 10,
            "ocr_guide": True,
            "scan_color": "#ff2d55",
            "crop_line": True,
            "side_bar": True,
            "top_code_blocks": True,
            "essay_grid": False,
        },
        "sections": [
            {
                "title": "一、选择题",
                "instruction": "本题共8小题，每小题5分，共40分。在每小题给出的四个选项中，只有一项是符合题目要求的。",
                "question_type": "choice",
                "score_per_question": 5,
                "question_count": 8,
                "option_labels": ["A", "B", "C", "D"],
                "content_hint": "集合、复数、函数、立体几何、概率统计",
            },
            {
                "title": "二、选择题",
                "instruction": "本题共4小题，每小题5分，共20分。在每小题给出的选项中，有多项符合题目要求。全部选对的得5分，部分选对的得部分分，有选错的得0分。",
                "question_type": "multiple_choice",
                "score_per_question": 5,
                "question_count": 4,
                "option_labels": ["A", "B", "C", "D"],
                "content_hint": "函数性质、统计概率、立体几何、解析几何",
            },
            {
                "title": "三、填空题",
                "instruction": "本题共4小题，每小题5分，共20分。",
                "question_type": "fill_blank",
                "score_per_question": 5,
                "question_count": 4,
                "content_hint": "三角函数、数列、不等式、解析几何",
            },
            {
                "title": "四、解答题",
                "instruction": "本题共6小题，共70分。解答应写出文字说明、证明过程或演算步骤。",
                "question_type": "short_answer",
                "score_per_question": 12,
                "question_count": 6,
                "content_hint": "三角恒等变换、数列、导数、圆锥曲线、立体几何、概率",
            },
        ],
    },
    "gaokao-chinese": {
        "subject": "语文",
        "layout_profile": "chinese",
        "duration_minutes": 150,
        "total_score": 150,
        "answer_sheet": {
            "objective_columns": 5,
            "objective_groups": 3,
            "subjective_default_lines": 12,
            "subjective_line_gap_mm": 8,
            "admission_digits": 10,
            "ocr_guide": True,
            "scan_color": "#c00072",
            "crop_line": True,
            "side_bar": True,
            "top_code_blocks": True,
            "essay_grid": True,
        },
        "sections": [
            {
                "title": "一、现代文阅读",
                "instruction": "阅读下面的文字，完成相关题目。选择题请在答题卡上填涂，主观题请在指定区域作答。",
                "question_type": "choice",
                "score_per_question": 3,
                "question_count": 8,
                "option_labels": ["A", "B", "C", "D"],
                "content_hint": "论述类文本阅读、文学类文本阅读、信息类文本阅读",
            },
            {
                "title": "二、古代诗文阅读",
                "instruction": "请根据文言文、古代诗歌和名篇名句内容完成题目。",
                "question_type": "short_answer",
                "score_per_question": 6,
                "question_count": 6,
                "content_hint": "文言文阅读、古诗词鉴赏、名句默写",
            },
            {
                "title": "三、语言文字运用与写作",
                "instruction": "根据给定材料完成作文，要求立意明确、结构完整。",
                "question_type": "essay",
                "score_per_question": 60,
                "question_count": 1,
                "content_hint": "材料作文",
            },
        ],
    },
    "gaokao-english": {
        "subject": "英语",
        "layout_profile": "english",
        "duration_minutes": 120,
        "total_score": 150,
        "answer_sheet": {
            "objective_columns": 5,
            "objective_groups": 3,
            "subjective_default_lines": 8,
            "subjective_line_gap_mm": 7,
            "admission_digits": 10,
            "ocr_guide": True,
            "scan_color": "#c00072",
            "crop_line": True,
            "side_bar": True,
            "top_code_blocks": True,
            "essay_grid": False,
        },
        "sections": [
            {
                "title": "第一部分 阅读理解",
                "instruction": "本部分共 15 小题，每小题 2.5 分。",
                "question_type": "choice",
                "score_per_question": 2.5,
                "question_count": 15,
                "option_labels": ["A", "B", "C", "D"],
                "content_hint": "应用文、记叙文、说明文、七选五",
            },
            {
                "title": "第二部分 语言知识运用",
                "instruction": "本部分含完形填空、语法填空等题目。",
                "question_type": "fill_blank",
                "score_per_question": 1.5,
                "question_count": 10,
                "content_hint": "语法填空、短文改错、词汇运用",
            },
            {
                "title": "第三部分 写作",
                "instruction": "请根据提示完成应用文与读后续写。",
                "question_type": "essay",
                "score_per_question": 25,
                "question_count": 2,
                "content_hint": "应用文写作、读后续写",
            },
        ],
    },
}


def prompt_text(label: str, default: str = "") -> str:
    hint = f" [{default}]" if default else ""
    value = input(f"{label}{hint}：").strip()
    return value or default


def prompt_int(label: str, default: int) -> int:
    while True:
        value = prompt_text(label, str(default))
        try:
            return int(value)
        except ValueError:
            print("请输入整数。")


def prompt_float(label: str, default: float) -> float:
    while True:
        value = prompt_text(label, f"{default:g}")
        try:
            return float(value)
        except ValueError:
            print("请输入数字。")


def prompt_choice(label: str, options: list[str], default: str) -> str:
    option_text = " / ".join(options)
    while True:
        value = prompt_text(f"{label}（{option_text}）", default)
        if value in options:
            return value
        print("请输入给定选项之一。")


def build_placeholder_question(question_type: str, section_title: str, index: int, score: float, option_labels: list[str], content_hint: str) -> dict:
    stem = f"待补充：请围绕“{content_hint or section_title}”生成第 {index} 题题干。"
    question = {
        "stem": stem,
        "score": score,
    }
    if question_type in {"choice", "multiple_choice"}:
        question["options"] = [f"待补充选项 {label}" for label in option_labels]
    if question_type == "fill_blank":
        question["blanks"] = 1
        question["answer_lines"] = 3
    if question_type == "short_answer":
        question["answer_lines"] = 10
        question["subquestions"] = []
    if question_type == "essay":
        question["answer_lines"] = 18
        question["subquestions"] = []
    return question


def infer_layout_profile(subject: str) -> str:
    if "语文" in subject:
        return "chinese"
    if "英语" in subject or "外语" in subject:
        return "english"
    if "数学" in subject or "物理" in subject or "化学" in subject or "生物" in subject:
        return "math"
    return "standard"


def build_section(section_seed: dict, index: int) -> dict:
    title = prompt_text(f"第 {index} 部分标题", section_seed.get("title", f"第 {index} 部分"))
    question_type = prompt_choice(
        f"{title} 的题型",
        ["choice", "multiple_choice", "fill_blank", "short_answer", "essay"],
        section_seed.get("question_type", "choice"),
    )
    question_count = prompt_int(f"{title} 的题目数量", int(section_seed.get("question_count", 4)))
    score_per_question = prompt_float(f"{title} 的默认每题分值", float(section_seed.get("score_per_question", 5)))
    instruction = prompt_text(f"{title} 的作答说明", section_seed.get("instruction", ""))
    content_hint = prompt_text(f"{title} 的内容提示词", section_seed.get("content_hint", ""))
    option_labels = section_seed.get("option_labels", ["A", "B", "C", "D"])
    if question_type in {"choice", "multiple_choice"}:
        option_count = prompt_int(f"{title} 的选项数量", len(option_labels))
        option_labels = [chr(65 + offset) for offset in range(option_count)]

    questions = [
        build_placeholder_question(question_type, title, order, score_per_question, option_labels, content_hint)
        for order in range(1, question_count + 1)
    ]

    return {
        "title": title,
        "instruction": instruction,
        "question_type": question_type,
        "score_per_question": score_per_question,
        "question_count": question_count,
        "option_labels": option_labels,
        "content_hint": content_hint,
        "questions": questions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="交互式生成高考试卷 YAML 配置模板。")
    parser.add_argument("--output", required=True, help="输出 YAML 文件路径")
    parser.add_argument(
        "--preset",
        default="gaokao-math",
        choices=["gaokao-math", "gaokao-chinese", "gaokao-english", "custom"],
        help="预设模板",
    )
    args = parser.parse_args()

    preset = PRESETS.get(args.preset, {})
    title = prompt_text("试卷标题", "2026年普通高等学校招生全国统一考试模拟卷")
    subtitle = prompt_text("副标题", "全国卷风格参考")
    subject = prompt_text("科目", preset.get("subject", "数学"))
    year = prompt_text("年份", "2026")
    region = prompt_text("卷别/地区", "全国卷风格")
    security_label = prompt_text("密级标识", "绝密★启用前")
    paper_type = prompt_text("试卷类型", "A")
    paper_pages = prompt_int("试卷声明页数", 4)
    total_score = prompt_float("总分", float(preset.get("total_score", 150)))
    duration_minutes = prompt_int("考试时长（分钟）", int(preset.get("duration_minutes", 120)))
    layout_profile = preset.get("layout_profile") or infer_layout_profile(subject)

    if args.preset == "custom":
        section_count = prompt_int("试卷部分数量", 3)
        section_seeds = [{} for _ in range(section_count)]
    else:
        use_defaults = prompt_choice("是否采用预设结构", ["yes", "no"], "yes")
        section_seeds = preset.get("sections", []) if use_defaults == "yes" else [{} for _ in range(prompt_int("试卷部分数量", 3))]

    sections = [build_section(seed, index) for index, seed in enumerate(section_seeds, start=1)]

    config = {
        "paper": {
            "title": title,
            "subject": subject,
            "subtitle": subtitle,
            "year": year,
            "region": region,
            "layout_profile": layout_profile,
            "security_label": security_label,
            "paper_type": paper_type,
            "paper_pages": paper_pages,
            "total_score": total_score,
            "duration_minutes": duration_minutes,
            "fonts": {
                "title": "simhei.ttf",
                "body": "simsun.ttc",
                "emphasis": "simhei.ttf",
                "english": "times.ttf",
            },
            "ai_guidance": {
                "target_style": "参考真实高考试卷和标准化答题卡",
                "difficulty": "高考模拟",
                "generation_rules": [
                    "每道题必须给出 answer；主观题建议补充 explanation 和 scoring_rubric。",
                    "需要插图、立体几何图、坐标图或表格时使用 visuals 字段。",
                    "题目表述要符合高考书面语风格，答案需唯一或评分标准明确。",
                ],
            },
            "candidate_fields": ["姓名", "准考证号", "考场号", "座位号"],
            "notices": [
                "答卷前，考生务必用黑色字迹钢笔或签字笔将自己的姓名、考生号、考场号和座位号填写在答题卡上。",
                "作答选择题时，选出每小题答案后，用2B铅笔把答题卡上对应题目选项的答案信息点涂黑。",
                "非选择题必须用黑色字迹钢笔或签字笔作答，答案必须写在答题卡各题目指定区域内相应位置上。",
                "考生必须保持答题卡的整洁。考试结束后，将试卷和答题卡一并交回。",
            ],
            "answer_sheet": {
                "objective_columns": 4,
                "objective_groups": 3,
                "subjective_default_lines": 10,
                "subjective_line_gap_mm": 8,
                "admission_digits": 10,
                "ocr_guide": True,
                "scan_color": "#c00072",
                "crop_line": True,
                "side_bar": True,
                "top_code_blocks": True,
                "essay_grid": layout_profile == "chinese",
                **dict(preset.get("answer_sheet") or {}),
            },
            "answer_key": {
                "include_explanations": True,
                "include_rubric": True,
            },
        },
        "sections": sections,
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        yaml.safe_dump(config, allow_unicode=True, sort_keys=False, width=100),
        encoding="utf-8",
    )
    print(f"已生成配置模板：{output_path}")
    print("接下来可以直接编辑 YAML 中的题干、选项和题目说明，再运行 generate_exam_bundle.py 生成 PDF。")


if __name__ == "__main__":
    main()
