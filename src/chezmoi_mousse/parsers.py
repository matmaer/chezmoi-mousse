from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum, auto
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

type FlagDict = dict[str, ChezmoiFlag]


def get_chezmoi_verbs(global_help_stdout: str) -> frozenset[str]:
    cmd_lines = _section_lines(global_help_stdout, (" commands:",), stop_on_blank=False)
    return frozenset(
        m.group("name") for line in cmd_lines if (m := COMMAND_LINE_RE.match(line))
    )


def build_chezmoi_flags(
    help_results: dict[str, str],
    *,
    commands: frozenset[str] | None = None,
    global_help_stdout: str | None = None,
) -> ChezmoiFlags:
    flags_obj = ChezmoiFlags()
    if commands is not None:
        flags_obj.commands = commands
    if global_help_stdout is not None:
        flags_obj.global_flags = _parse_flags_from_lines(global_help_stdout)

    for command, std_out in help_results.items():
        attr_name = command.replace("-", "_")
        parsed = _parse_flags_from_lines(std_out)
        if hasattr(flags_obj, attr_name):
            setattr(flags_obj, attr_name, parsed)
        else:
            flags_obj.other_commands[command] = parsed

    return flags_obj


class FlagValue(StrEnum):
    true = auto()
    false = auto()
    file = auto()
    off = auto()

    @property
    def is_bool(self) -> bool:
        return self in (FlagValue.true, FlagValue.false)

    @property
    def to_bool(self) -> bool:
        if self is FlagValue.true:
            return True
        if self is FlagValue.false:
            return False
        raise ValueError(f"FlagValue {self!r} is not boolean")


@dataclass(slots=True, kw_only=True)
class ChezmoiFlag:
    description: str
    flag_name: str
    flag_type: str
    # many flags require an argument, so they will have None as default
    default: str | None = None

    def __post_init__(self) -> None:

        if self.flag_type == "[=true|false]":
            self.default = (
                FlagValue.true.value
                if DEFAULT_TRUE_RE.search(self.description)
                else FlagValue.false.value
            )

    @property
    def no_default(self) -> bool:
        return self.default is None


@dataclass(slots=True)
class ChezmoiFlags:
    add: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    apply: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    cat: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    cat_config: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    data: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    destroy: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    diff: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    doctor: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    dump_config: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    forget: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    git: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    help: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    ignored: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    init: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    managed: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    purge: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    re_add: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    source_path: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    status: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    unmanaged: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    commands: frozenset[str] = field(default_factory=frozenset[str])
    global_flags: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    other_commands: dict[str, FlagDict] = field(default_factory=dict[str, FlagDict])


def _section_lines(
    std_out: str, headers: tuple[str, ...], *, stop_on_blank: bool
) -> list[str]:
    lines = std_out.splitlines()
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


def _parse_flags_from_lines(help_stdout: str) -> FlagDict:
    flag_lines = _section_lines(help_stdout, ("Flags:",), stop_on_blank=True)
    flags: FlagDict = {}
    for line in flag_lines:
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
        flags[name] = ChezmoiFlag(
            description=desc,
            flag_name=name,
            flag_type=m.group("type").strip(),
            default=default if default else None,
        )
    return flags
