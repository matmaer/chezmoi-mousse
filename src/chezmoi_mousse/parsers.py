from __future__ import annotations

import re
from dataclasses import dataclass, field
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


COMMAND_LINE_RE = re.compile(r"^  (?P<name>[a-z0-9-]+)\s{2,}")
FLAG_START_RE = re.compile(r"^\s*(?:-\S+,\s+)?(?P<flag>--[^\s\[=]+)(?P<type>.*)$")
DEFAULT_SUFFIX_RE = re.compile(r"^(?P<desc>.*?)\s+\(default\s+(?P<default>.+?)\)$")
DEFAULT_TRUE_RE = re.compile(r"\bdefault\s+true\b", re.IGNORECASE)

type CommandFlags = dict[str, dict[str, ChezmoiFlag]]


@dataclass(slots=True, frozen=True)
class ChezmoiFlag:
    flag_name: str
    flag_type: str
    default: str

    @property
    def kind(self) -> str:
        return "bool" if self.flag_type == "[=true|false]" else self.flag_type


@dataclass(slots=True, frozen=True)
class ChezmoiGlobalHelp:
    global_flags: dict[str, ChezmoiFlag]
    commands: frozenset[str] = field(default_factory=frozenset[str])


@dataclass(slots=True)
class ChezmoiHelp:
    global_help: ChezmoiGlobalHelp
    command_flags: CommandFlags = field(
        default_factory=dict[str, dict[str, ChezmoiFlag]]
    )


def build_flag(flag_name: str, flag_type: str, desc: str, default: str) -> ChezmoiFlag:
    if not default and flag_type == "[=true|false]":
        default = "true" if DEFAULT_TRUE_RE.search(desc) else "false"
    return ChezmoiFlag(flag_name=flag_name, flag_type=flag_type, default=default)


def _section_lines(
    lines: list[str], headers: tuple[str, ...], *, stop_on_blank: bool
) -> list[str]:
    out: list[str] = []
    active = False
    for line in lines:
        if any(line == h or line.endswith(h) for h in headers):
            active = True
        elif active and not line.strip():
            if stop_on_blank:
                break
            active = False
        elif active:
            out.append(line)
    return out


def _parse_flags_from_lines(lines: list[str]) -> dict[str, ChezmoiFlag]:
    flags: dict[str, ChezmoiFlag] = {}
    for line in lines:
        left, _, right = [*re.split(r"\s{2,}", line.strip(), maxsplit=1), ""]
        m = FLAG_START_RE.match(left)
        if not m:
            continue
        dm = DEFAULT_SUFFIX_RE.match(right.strip())
        desc, default = (
            (dm.group("desc").strip(), dm.group("default").strip())
            if dm
            else (right.strip(), "")
        )
        name = m.group("flag")
        flags[name] = build_flag(name, m.group("type").strip(), desc, default)
    return flags


def parse_global_help(help_stdout: str) -> ChezmoiGlobalHelp:
    lines = help_stdout.splitlines()
    cmd_lines = _section_lines(lines, (" commands:",), stop_on_blank=False)
    commands = frozenset(
        m.group("name") for line in cmd_lines if (m := COMMAND_LINE_RE.match(line))
    )
    flag_lines = _section_lines(lines, ("Flags:",), stop_on_blank=True)
    return ChezmoiGlobalHelp(
        global_flags=_parse_flags_from_lines(flag_lines), commands=commands
    )


def parse_command_flags(help_stdout: str) -> dict[str, ChezmoiFlag]:
    flag_lines = _section_lines(
        help_stdout.splitlines(), ("Flags:",), stop_on_blank=True
    )
    return _parse_flags_from_lines(flag_lines)


def assert_all_flag_lines_parsed(help_stdout: str) -> None:
    flag_lines = _section_lines(
        help_stdout.splitlines(), ("Flags:", "Global Flags:"), stop_on_blank=False
    )
    parsed = _parse_flags_from_lines(flag_lines)
    missing = [
        line
        for line in flag_lines
        if not any(
            re.search(rf"(?<!\S){re.escape(name)}(?=\s|\[|=|$)", line)
            for name in parsed
        )
    ]
    assert not missing, "Unparsed flag lines:\n" + "\n".join(missing)
