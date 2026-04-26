#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json

from exam_builder.bootstrap import install_runtime


def main() -> None:
    parser = argparse.ArgumentParser(description="为高考试卷生成器准备独立 Python 运行环境。")
    parser.add_argument("--force", action="store_true", help="强制重新安装 requirements.txt 中的依赖")
    parser.add_argument("--json", action="store_true", help="以 JSON 形式输出运行环境信息")
    args = parser.parse_args()

    runtime = install_runtime(force=args.force)
    if args.json:
        print(json.dumps(runtime, ensure_ascii=False, indent=2))
        return

    print("运行环境已就绪：")
    print(f"  项目根目录：{runtime['root']}")
    print(f"  虚拟环境目录：{runtime['venv_dir']}")
    print(f"  Python 解释器：{runtime['python']}")
    print(f"  site-packages：{runtime['site_packages']}")
    print("之后可直接继续运行 create/validate/generate 脚本，它们会优先复用该虚拟环境。")


if __name__ == "__main__":
    main()
