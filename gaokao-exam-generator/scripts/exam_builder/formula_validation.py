from __future__ import annotations

import re


FORMULA_PATTERN = re.compile(
    r"(?P<display>\$\$.*?\$\$|\\\[.*?\\\])|(?P<inline>\$.*?\$|\\\(.*?\\\))",
    re.DOTALL,
)
CHINESE_IN_FORMULA_PATTERN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
LATEX_ENV_PATTERN = re.compile(r"\\(?:begin|end)\s*\{[^{}]+\}")
LATEX_MACRO_PATTERN = re.compile(r"\\(?:newcommand|renewcommand|providecommand|def)\b")
LATEX_LINEBREAK_PATTERN = re.compile(r"\\\\|\\cr\b")
LATEX_ALIGN_MARKER_PATTERN = re.compile(r"(?<!\\)&")
UNSUPPORTED_COMMAND_PATTERNS = [
    (re.compile(r"\\boxed\b"), r"不支持 \boxed，建议改成普通表达式并在公式外用文字说明"),
    (re.compile(r"\\(?:textcolor|color|colorbox|fcolorbox)\b"), "不支持颜色相关命令"),
    (re.compile(r"\\(?:tag|label|ref|eqref)\b"), "不支持公式编号和交叉引用命令"),
    (re.compile(r"\\(?:operatorname\*?|overset|underset|substack)\b"), "该命令在当前 PDF 渲染器中不稳定，建议改写为基础表达式"),
]
CANONICAL_SUGGESTION_PATTERNS = [
    (re.compile(r"\\dfrac\b"), r"建议统一写成 \frac{...}{...}"),
    (re.compile(r"\\tfrac\b"), r"建议统一写成 \frac{...}{...}"),
    (re.compile(r"\\left\b|\\right\b"), r"建议省略 \left 和 \right，直接使用普通括号"),
    (re.compile(r"\\(?:le|ge|ne)(?![A-Za-z])"), r"建议分别改写为 \leq、\geq、\neq"),
    (re.compile(r"\\frac\s*(?!\s*\{)"), r"建议把分式写成标准形式，如 \frac{1}{2}"),
    (re.compile(r"\\sqrt\s*(?!\s*(?:\[[^\]]+\])?\s*\{)"), r"建议把根号写成标准形式，如 \sqrt{2}"),
]


def collect_formula_warnings(text: str) -> list[str]:
    warnings: list[str] = []
    for match in FORMULA_PATTERN.finditer(text or ""):
        token = match.group(0)
        expression = _normalize_formula_token(token)
        issues: list[str] = []

        if CHINESE_IN_FORMULA_PATTERN.search(expression):
            issues.append("公式定界符内不要直接放中文，自然语言说明请移到公式外")
        if LATEX_ENV_PATTERN.search(expression):
            issues.append("不支持 \\begin{...}/\\end{...} 这类完整 LaTeX 环境")
        if LATEX_MACRO_PATTERN.search(expression):
            issues.append("不支持自定义宏命令，如 \\newcommand")
        if LATEX_LINEBREAK_PATTERN.search(expression):
            issues.append(r"不支持公式内换行命令（如 \\）")
        if LATEX_ALIGN_MARKER_PATTERN.search(expression):
            issues.append("不支持对齐标记 &，请改写为单行公式")

        for pattern, message in UNSUPPORTED_COMMAND_PATTERNS:
            if pattern.search(expression):
                issues.append(message)
        for pattern, message in CANONICAL_SUGGESTION_PATTERNS:
            if pattern.search(expression):
                issues.append(message)

        for issue in dict.fromkeys(issues):
            warnings.append(f"{_short_formula(token)}：{issue}")
    return warnings


def _normalize_formula_token(token: str) -> str:
    value = token.strip()
    if value.startswith("$$") and value.endswith("$$"):
        return value[2:-2].strip()
    if value.startswith(r"\[") and value.endswith(r"\]"):
        return value[2:-2].strip()
    if value.startswith(r"\(") and value.endswith(r"\)"):
        return value[2:-2].strip()
    if value.startswith("$") and value.endswith("$"):
        return value[1:-1].strip()
    return value


def _short_formula(token: str, limit: int = 48) -> str:
    compact = re.sub(r"\s+", " ", token.strip())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1] + "…"
