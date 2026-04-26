from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from .bootstrap import ensure_local_packages

ensure_local_packages()

from reportlab.pdfbase import pdfmetrics

try:
    from matplotlib import rc_context, use as matplotlib_use

    matplotlib_use("Agg")
    from matplotlib.font_manager import FontProperties
    from matplotlib.mathtext import math_to_image
    from PIL import Image

    MATHTEXT_AVAILABLE = True
except Exception:
    Image = None
    FontProperties = None
    math_to_image = None
    MATHTEXT_AVAILABLE = False


FORMULA_PATTERN = re.compile(
    r"(?P<display>\$\$.*?\$\$|\\\[.*?\\\])|(?P<inline>\$.*?\$|\\\(.*?\\\))",
    re.DOTALL,
)
TEXT_MACRO_PATTERN = re.compile(r"\\text\s*\{([^{}]*)\}")
SIZING_COMMAND_PATTERN = re.compile(r"\\(?:left|right|big|Big|bigg|Bigg)(?:l|r|m)?")
FORMULA_COMMAND_ALIAS_PATTERN = re.compile(r"\\(le|ge|ne)(?![A-Za-z])")
FORMULA_COMMAND_ALIASES = {
    "le": r"\leq",
    "ge": r"\geq",
    "ne": r"\neq",
}
FORMULA_OPERATOR_ALIAS_PATTERN = re.compile(r"\\(Log|Arg|Res|PV)(?![A-Za-z])")
FORMULA_OPERATOR_ALIASES = {
    "Log": r"\mathrm{Log}",
    "Arg": r"\mathrm{Arg}",
    "Res": r"\mathrm{Res}",
    "PV": r"\mathrm{PV}",
}
UNICODE_FORMULA_REPLACEMENTS = {
    "∞": r"\infty",
    "≤": r"\le",
    "≥": r"\ge",
    "≠": r"\ne",
    "∈": r"\in",
    "∉": r"\notin",
    "∪": r"\cup",
    "∩": r"\cap",
    "⊂": r"\subset",
    "⊆": r"\subseteq",
    "→": r"\to",
    "←": r"\leftarrow",
    "↔": r"\leftrightarrow",
    "⇒": r"\Rightarrow",
    "⇔": r"\Leftrightarrow",
    "±": r"\pm",
    "×": r"\times",
    "÷": r"\div",
    "·": r"\cdot",
    "∥": r"\parallel",
    "⊥": r"\perp",
    "∠": r"\angle",
    "△": r"\triangle",
}
FORMULA_RC_PARAMS = {
    "font.family": "STIXGeneral",
    "font.serif": ["STIXGeneral", "Times New Roman", "Times", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "mathtext.default": "rm",
    "mathtext.rm": "STIXGeneral",
    "mathtext.it": "STIXGeneral:italic",
    "mathtext.bf": "STIXGeneral:weight=bold",
}


@dataclass(frozen=True)
class FormulaAsset:
    path: Path
    width_pt: float
    height_pt: float


class FormulaRenderer:
    def __init__(self, cache_dir: str | Path, dpi: int = 180):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.dpi = dpi

    def render(self, token: str, font_size: float) -> FormulaAsset | None:
        if not MATHTEXT_AVAILABLE:
            return None

        is_display = token.startswith("$$") or token.startswith(r"\[")
        expression = _normalize_formula_token(token)
        if not expression:
            return None

        effective_size = font_size * (1.18 if is_display else 1.0)
        for candidate in _candidate_formula_expressions(expression):
            cache_key = hashlib.sha1(
                f"stix|{candidate}|{effective_size:.2f}|{self.dpi}".encode("utf-8")
            ).hexdigest()
            output_path = self.cache_dir / f"{cache_key}.png"
            if not output_path.exists():
                try:
                    with rc_context(FORMULA_RC_PARAMS):
                        math_to_image(
                            f"${candidate}$",
                            str(output_path),
                            prop=FontProperties(family="STIXGeneral", size=effective_size),
                            dpi=self.dpi,
                            format="png",
                        )
                except Exception:
                    continue
            asset = _load_formula_asset(output_path, self.dpi)
            if asset:
                return asset
        return None


def rich_text_markup(
    value: str,
    fonts: dict[str, str],
    formula_renderer: FormulaRenderer | None = None,
    font_size: float = 10.5,
) -> str:
    if not value:
        return ""

    parts: list[str] = []
    cursor = 0
    for match in FORMULA_PATTERN.finditer(value):
        parts.append(_markup_plain_text(value[cursor : match.start()], fonts))
        token = match.group(0)
        asset = formula_renderer.render(token, font_size) if formula_renderer else None
        if asset:
            parts.append(
                f"<img src='{asset.path.resolve().as_posix()}' "
                f"width='{asset.width_pt:.2f}' height='{asset.height_pt:.2f}' valign='middle'/>"
            )
        else:
            parts.append(_markup_plain_text(_formula_fallback_text(token), fonts))
        cursor = match.end()
    parts.append(_markup_plain_text(value[cursor:], fonts))
    return "".join(parts)


def font_name_for_text(text: str, fonts: dict[str, str], default_role: str = "body") -> str:
    stripped = str(text or "").strip()
    if stripped and all(ord(char) < 128 for char in stripped):
        return fonts["english"]
    return fonts[default_role]


def draw_mixed_string(
    pdf_canvas,
    fonts: dict[str, str],
    x: float,
    y: float,
    text: str,
    size: float,
    default_role: str = "body",
    align: str = "left",
) -> None:
    runs = _font_runs(text, fonts, default_role)
    total_width = sum(pdfmetrics.stringWidth(chunk, font_name, size) for font_name, chunk in runs)
    cursor = x
    if align == "center":
        cursor -= total_width / 2
    elif align == "right":
        cursor -= total_width

    for font_name, chunk in runs:
        pdf_canvas.setFont(font_name, size)
        pdf_canvas.drawString(cursor, y, chunk)
        cursor += pdfmetrics.stringWidth(chunk, font_name, size)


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


def _candidate_formula_expressions(expression: str) -> list[str]:
    normalized = _sanitize_formula_expression(expression)
    candidates = [expression]
    if normalized != expression:
        candidates.append(normalized)
    return list(dict.fromkeys(candidate for candidate in candidates if candidate))


def _sanitize_formula_expression(expression: str) -> str:
    sanitized = expression.replace("\r", " ").replace("\n", " ").strip()
    for source, target in (
        (r"\dfrac", r"\frac"),
        (r"\tfrac", r"\frac"),
        (r"\limits", ""),
        (r"\nolimits", ""),
    ):
        sanitized = sanitized.replace(source, target)
    sanitized = FORMULA_COMMAND_ALIAS_PATTERN.sub(
        lambda match: FORMULA_COMMAND_ALIASES[match.group(1)],
        sanitized,
    )
    sanitized = FORMULA_OPERATOR_ALIAS_PATTERN.sub(
        lambda match: FORMULA_OPERATOR_ALIASES[match.group(1)],
        sanitized,
    )
    previous = None
    while sanitized != previous:
        previous = sanitized
        sanitized = _expand_compact_fraction_syntax(sanitized)
        sanitized = _expand_compact_sqrt_syntax(sanitized)
    sanitized = SIZING_COMMAND_PATTERN.sub("", sanitized)
    sanitized = TEXT_MACRO_PATTERN.sub(_replace_text_macro, sanitized)
    for symbol, replacement in UNICODE_FORMULA_REPLACEMENTS.items():
        sanitized = sanitized.replace(symbol, f" {replacement} ")
    return re.sub(r"\s+", " ", sanitized).strip()


def _replace_text_macro(match: re.Match[str]) -> str:
    content = match.group(1).strip()
    if not content:
        return ""
    if all(ord(char) < 128 for char in content):
        escaped = content.replace(" ", r"\ ")
        return rf"\mathrm{{{escaped}}}"
    return content


def _expand_compact_fraction_syntax(expression: str) -> str:
    parts: list[str] = []
    index = 0

    while index < len(expression):
        if not expression.startswith(r"\frac", index):
            parts.append(expression[index])
            index += 1
            continue

        parts.append(r"\frac")
        cursor = index + len(r"\frac")
        numerator, cursor = _consume_math_argument(expression, cursor)
        denominator, cursor = _consume_math_argument(expression, cursor)
        if numerator is None or denominator is None:
            parts.append(expression[index + len(r"\frac") :])
            break

        parts.append(_ensure_braced_math_argument(numerator))
        parts.append(_ensure_braced_math_argument(denominator))
        index = cursor

    return "".join(parts)


def _expand_compact_sqrt_syntax(expression: str) -> str:
    parts: list[str] = []
    index = 0

    while index < len(expression):
        if not expression.startswith(r"\sqrt", index):
            parts.append(expression[index])
            index += 1
            continue

        parts.append(r"\sqrt")
        cursor = _skip_formula_whitespace(expression, index + len(r"\sqrt"))
        if cursor < len(expression) and expression[cursor] == "[":
            optional_end = _consume_balanced(expression, cursor, "[", "]")
            if optional_end is None:
                parts.append(expression[index + len(r"\sqrt") :])
                break
            parts.append(expression[cursor:optional_end])
            cursor = _skip_formula_whitespace(expression, optional_end)

        argument, cursor = _consume_math_argument(expression, cursor)
        if argument is None:
            index += len(r"\sqrt")
            continue

        parts.append(_ensure_braced_math_argument(argument))
        index = cursor

    return "".join(parts)


def _consume_math_argument(expression: str, index: int) -> tuple[str | None, int]:
    cursor = _skip_formula_whitespace(expression, index)
    if cursor >= len(expression):
        return None, cursor

    char = expression[cursor]
    if char == "{":
        end = _consume_balanced(expression, cursor, "{", "}")
        if end is None:
            return None, cursor
        return expression[cursor:end], end
    if char == "\\":
        end = cursor + 1
        while end < len(expression) and expression[end].isalpha():
            end += 1
        if end == cursor + 1 and end < len(expression):
            end += 1
        return expression[cursor:end], end
    return expression[cursor], cursor + 1


def _skip_formula_whitespace(expression: str, index: int) -> int:
    while index < len(expression) and expression[index].isspace():
        index += 1
    return index


def _consume_balanced(expression: str, index: int, opening: str, closing: str) -> int | None:
    if index >= len(expression) or expression[index] != opening:
        return None

    depth = 0
    cursor = index
    while cursor < len(expression):
        char = expression[cursor]
        if char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return cursor + 1
        cursor += 1
    return None


def _ensure_braced_math_argument(argument: str) -> str:
    stripped = argument.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        inner = stripped[1:-1]
        previous = None
        while inner != previous:
            previous = inner
            inner = _expand_compact_fraction_syntax(inner)
            inner = _expand_compact_sqrt_syntax(inner)
        return f"{{{inner}}}"
    return f"{{{stripped}}}"


def _formula_fallback_text(token: str) -> str:
    return _normalize_formula_token(token) or token


def _load_formula_asset(path: Path, dpi: int) -> FormulaAsset | None:
    if Image is None or not path.exists():
        return None
    with Image.open(path) as image:
        width_px, height_px = image.size
    return FormulaAsset(
        path=path,
        width_pt=width_px * 72.0 / dpi,
        height_pt=height_px * 72.0 / dpi,
    )


def _markup_plain_text(text: str, fonts: dict[str, str]) -> str:
    if not text:
        return ""

    parts: list[str] = []
    buffer: list[str] = []
    ascii_mode: bool | None = None

    def flush() -> None:
        nonlocal buffer, ascii_mode
        if not buffer:
            return
        raw = "".join(buffer)
        escaped = escape(raw)
        if ascii_mode and raw.strip():
            parts.append(f"<font name='{fonts['english']}'>{escaped}</font>")
        else:
            parts.append(escaped)
        buffer = []
        ascii_mode = None

    for char in text:
        if char == "\n":
            flush()
            parts.append("<br/>")
            continue
        current_ascii = ord(char) < 128
        if ascii_mode is None:
            ascii_mode = current_ascii
        elif ascii_mode != current_ascii:
            flush()
            ascii_mode = current_ascii
        buffer.append(char)

    flush()
    return "".join(parts)


def _font_runs(text: str, fonts: dict[str, str], default_role: str) -> list[tuple[str, str]]:
    runs: list[tuple[str, str]] = []
    buffer: list[str] = []
    current_font: str | None = None

    for char in str(text or ""):
        font_name = fonts["english"] if ord(char) < 128 and not char.isspace() else fonts[default_role]
        if current_font is None:
            current_font = font_name
        elif current_font != font_name:
            runs.append((current_font, "".join(buffer)))
            buffer = []
            current_font = font_name
        buffer.append(char)

    if buffer and current_font is not None:
        runs.append((current_font, "".join(buffer)))
    return runs
