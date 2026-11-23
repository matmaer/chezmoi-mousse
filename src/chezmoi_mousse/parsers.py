from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from textual.highlight import HighlightTheme, highlight

if TYPE_CHECKING:
    from pathlib import Path

    from textual.content import Content


class _NoErrorHighlightTheme(HighlightTheme): ...


# Content based language guesses can be wrong, don't flag the mismatches as errors in
# the highlighting.
_NoErrorHighlightTheme.STYLES = {
    token: style
    for token, style in HighlightTheme.STYLES.items()
    if "error-muted" not in style
}


def highlight_str(to_highlight: str, file_path: Path) -> Content:
    return highlight(to_highlight, path=str(file_path), theme=_NoErrorHighlightTheme)


def get_log_time() -> str:
    return f"[{datetime.now().strftime('%H:%M:%S')}]"
