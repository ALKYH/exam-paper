from __future__ import annotations

from pathlib import Path

from .bootstrap import ensure_local_packages

ensure_local_packages()

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


FONT_FAMILIES = {
    "title": ["simhei.ttf", "msyhbd.ttf", "simsunb.ttf", "simsun.ttf", "simsun.ttc"],
    "body": ["simsun.ttf", "simsun.ttc", "simsunb.ttf", "simfang.ttf", "STFANGSO.TTF"],
    "emphasis": ["simhei.ttf", "msyhbd.ttf", "simsunb.ttf", "simsun.ttf", "simsun.ttc"],
    "english": ["times.ttf", "times new roman.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf", "georgia.ttf"],
}

FONT_DIRS = [
    Path("C:/Windows/Fonts"),
]

REGISTERED = False


def _find_font_path(font_file: str | None) -> Path | None:
    if not font_file:
        return None
    candidate = Path(font_file)
    if candidate.exists():
        return candidate
    for directory in FONT_DIRS:
        resolved = directory / font_file
        if resolved.exists():
            return resolved
    return None


def _pick_font(candidates: list[str]) -> Path | None:
    for name in candidates:
        matched = _find_font_path(name)
        if matched:
            return matched
    return None


def register_exam_fonts(font_overrides: dict[str, str] | None = None) -> dict[str, str]:
    global REGISTERED
    if REGISTERED:
        return {
            "title": "ExamTitle",
            "body": "ExamBody",
            "emphasis": "ExamEmphasis",
            "english": "ExamEnglish",
        }

    overrides = font_overrides or {}
    mapping: dict[str, str] = {}

    for role, reportlab_name in (
        ("title", "ExamTitle"),
        ("body", "ExamBody"),
        ("emphasis", "ExamEmphasis"),
        ("english", "ExamEnglish"),
    ):
        font_path = _find_font_path(overrides.get(role)) or _pick_font(FONT_FAMILIES[role])
        if font_path:
            pdfmetrics.registerFont(TTFont(reportlab_name, str(font_path)))
            mapping[role] = reportlab_name
        else:
            if role in {"title", "emphasis"}:
                mapping[role] = "Helvetica-Bold"
            elif role == "english":
                mapping[role] = "Times-Roman"
            else:
                mapping[role] = "Helvetica"

    REGISTERED = True
    return mapping
