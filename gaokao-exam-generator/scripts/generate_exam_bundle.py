#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from exam_builder.bootstrap import ensure_script_runtime

ensure_script_runtime(__file__, required_modules=("yaml", "reportlab", "matplotlib", "PIL"))

from exam_builder.renderers import render_answer_key_pdf, render_answer_sheet_pdf, render_exam_pdf
from exam_builder.schema import build_answer_key, build_summary, load_exam_spec, validate_exam_spec


def main() -> None:
    parser = argparse.ArgumentParser(description="生成高考风格试卷 PDF 与配套答题卡。")
    parser.add_argument("--spec", required=True, help="YAML 配置文件路径")
    parser.add_argument("--output-dir", required=True, help="输出目录")
    parser.add_argument("--paper-name", default="exam-paper.pdf", help="试卷 PDF 文件名")
    parser.add_argument("--answer-sheet-name", default="answer-sheet.pdf", help="答题卡 PDF 文件名")
    parser.add_argument("--answer-key-name", default="reference-answers.pdf", help="参考答案 PDF 文件名")
    parser.add_argument("--answer-key-json-name", default="reference-answers.json", help="参考答案 JSON 文件名")
    parser.add_argument("--summary-name", default="bundle-summary.json", help="摘要 JSON 文件名")
    args = parser.parse_args()

    spec = load_exam_spec(args.spec)
    errors, warnings = validate_exam_spec(spec)
    if errors:
        for error in errors:
            print(f"错误：{error}")
        raise SystemExit(1)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    paper_path = render_exam_pdf(spec, output_dir / args.paper_name)
    answer_sheet_path = render_answer_sheet_pdf(spec, output_dir / args.answer_sheet_name)
    answer_key_path = render_answer_key_pdf(spec, output_dir / args.answer_key_name)
    answer_key_json_path = output_dir / args.answer_key_json_name
    answer_key_json_path.write_text(
        json.dumps(build_answer_key(spec), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    summary = build_summary(spec)
    summary["warnings"] = warnings
    summary["inputs"] = {"spec": str(Path(args.spec).resolve())}
    summary["outputs"] = {
        "paper_pdf": str(paper_path.resolve()),
        "answer_sheet_pdf": str(answer_sheet_path.resolve()),
        "answer_key_pdf": str(answer_key_path.resolve()),
        "answer_key_json": str(answer_key_json_path.resolve()),
    }
    summary_path = output_dir / args.summary_name
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"试卷 PDF：{paper_path}")
    print(f"答题卡 PDF：{answer_sheet_path}")
    print(f"参考答案 PDF：{answer_key_path}")
    print(f"参考答案 JSON：{answer_key_json_path}")
    print(f"摘要 JSON：{summary_path}")
    if warnings:
        print("警告：")
        for warning in warnings:
            print(f"  - {warning}")


if __name__ == "__main__":
    main()
