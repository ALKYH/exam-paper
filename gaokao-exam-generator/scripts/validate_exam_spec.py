#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from exam_builder.bootstrap import ensure_script_runtime

ensure_script_runtime(__file__, required_modules=("yaml",))

from exam_builder.schema import build_summary, load_exam_spec, validate_exam_spec


def main() -> None:
    parser = argparse.ArgumentParser(description="校验高考试卷 YAML 配置。")
    parser.add_argument("--spec", required=True, help="YAML 配置文件路径")
    parser.add_argument("--json", action="store_true", help="以 JSON 形式输出摘要")
    args = parser.parse_args()

    spec = load_exam_spec(args.spec)
    errors, warnings = validate_exam_spec(spec)
    summary = build_summary(spec)

    if args.json:
        print(json.dumps({"summary": summary, "errors": errors, "warnings": warnings}, ensure_ascii=False, indent=2))
    else:
        print(f"标题：{summary['title']}")
        print(f"科目：{summary['subject']}")
        print(f"题目总数：{summary['question_count']}")
        print(f"选择题：{summary['objective_count']} 题")
        print(f"非选择题：{summary['subjective_count']} 题")
        print(f"声明总分：{summary['declared_total_score']}")
        print(f"累计总分：{summary['computed_total_score']}")
        print("分区摘要：")
        for section in summary["sections"]:
            print(
                f"  - {section['title']} | 题型：{section['question_type']} | "
                f"数量：{section['count']} | 分值：{section['score']}"
            )
        if warnings:
            print("警告：")
            for warning in warnings:
                print(f"  - {warning}")
        if errors:
            print("错误：")
            for error in errors:
                print(f"  - {error}")

    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
