from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from pygments.token import Generic, Token
from textual.content import Content
from textual.highlight import HighlightTheme, highlight

if TYPE_CHECKING:
    from pathlib import Path

_DIFF_STYLE_MAP: dict[str, str] = {
    "added": "$text-success on $success-muted",
    "removed": "$text-error on $error-muted",
    "context": "$foreground-darken-3 on $surface",
}


class _NoErrorHighlightTheme(HighlightTheme): ...


_NoErrorHighlightTheme.STYLES = {
    token: style
    for token, style in HighlightTheme.STYLES.items()
    if "error-muted" not in style
}


class _DiffHighlightTheme(HighlightTheme): ...


_DiffHighlightTheme.STYLES = {
    **HighlightTheme.STYLES,
    Token: _DIFF_STYLE_MAP["context"],
    Generic.Inserted: _DIFF_STYLE_MAP["added"],
    Generic.Deleted: _DIFF_STYLE_MAP["removed"],
}


def highlight_diff(*, diff_str: str) -> Content:
    return highlight(diff_str, language="diff", theme=_DiffHighlightTheme)


def pad_diff(content: Content, width: int) -> Content:
    if width <= 0:
        return content

    padded_lines: list[Content] = []
    for line in content.split("\n", allow_blank=True):
        plain = line.plain
        if plain.startswith("+") and not plain.startswith("+++"):
            fill_style = _DIFF_STYLE_MAP["added"]
        elif plain.startswith("-") and not plain.startswith("---"):
            fill_style = _DIFF_STYLE_MAP["removed"]
        else:
            fill_style = _DIFF_STYLE_MAP["context"]

        pad_count = width - line.cell_length
        if pad_count > 0:
            padded_lines.append(
                Content.assemble(
                    line, (" " * pad_count, fill_style), strip_control_codes=False
                )
            )
        else:
            padded_lines.append(line)

    return Content("\n").join(padded_lines)


def highlight_str(to_highlight: str, file_path: Path) -> Content:
    return highlight(to_highlight, path=str(file_path), theme=_NoErrorHighlightTheme)


def get_log_time() -> str:
    return f"[{datetime.now().strftime('%H:%M:%S')}]"
