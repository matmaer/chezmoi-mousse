from __future__ import annotations

from itertools import groupby
from typing import TYPE_CHECKING

from rich.markup import escape
from textual.containers import HorizontalGroup
from textual.widgets import Collapsible, Label, Static

from chezmoi_mousse.str_enums import ColorVar, LabelStr, LogStr, ReadCmd, Tcss

if TYPE_CHECKING:
    from chezmoi_mousse.data_types import CommandResult

_DIFF_TCSS_MAP: dict[str, Tcss] = {
    "diff --git a/": Tcss.blue_label,
    " ": Tcss.context,
    "-": Tcss.removed,
    "deleted": Tcss.removed,
    "old mode ": Tcss.removed,
    "+": Tcss.added,
    "new mode ": Tcss.added,
    "new file mode ": Tcss.added,
}


def cmd_result_collapsible(cr: CommandResult) -> Collapsible:
    rc = cr.returncode
    appr = cr.interactive_approved
    color = f"${ColorVar.text_success}" if rc == 0 else f"${ColorVar.text_warning}"
    suffix = f"(returncode {rc})"
    suffix_color = f"${ColorVar.foreground_darken_3}"
    if cr.cmd_enum in ReadCmd.managed_commands():
        parsed_count = f"parsed {len(cr.out_list)} paths"
        suffix = suffix.replace(")", f", {parsed_count})")
    elif "--dry-run" in cr.long_cmd:
        color = f"${ColorVar.text_primary}"
    elif appr is False:
        suffix = "(no operations approved)"
    ts = cr.time_stamp
    title = f"[{color}][{ts}] {escape(cr.pretty_cmd)}[/] [{suffix_color}]{suffix}[/]"
    curated_stdout = cr.std_out or f"{LogStr.no_stdout}"
    curated_stderr = cr.std_err or f"{LogStr.no_stderr}"
    contents: list[Label | Static] = [
        Static(cr.long_cmd, markup=False, classes=Tcss.blue_label)
    ]
    contents.append(Static(LabelStr.stdout_output, classes=Tcss.slim_green_label))
    contents.append(Static(f"{curated_stdout}", markup=False, classes=Tcss.cmd_output))
    contents.append(Static(LabelStr.stderr_output, classes=Tcss.slim_green_label))
    contents.append(Static(f"{curated_stderr}", markup=False, classes=Tcss.cmd_output))
    return Collapsible(*contents, title=title)


def diff_lines(diff_str: str) -> list[Static]:
    diff_lines = diff_str.splitlines()

    def get_prefix(line: str) -> str:
        for p in _DIFF_TCSS_MAP:
            if line.startswith(p):
                return p
        return " "

    groups: list[tuple[str, str]] = []
    for prefix, group_lines in groupby(diff_lines, key=get_prefix):
        group_list = list(group_lines)
        if prefix in ("+", "-", " "):
            groups.append((prefix, "\n".join(group_list)))
        else:
            groups.extend((prefix, line) for line in group_list)

    return [
        Static(text, classes=_DIFF_TCSS_MAP[prefix].value, markup=False)
        for prefix, text in groups
    ]


def truth_widget(label: str, truth: bool) -> HorizontalGroup:
    label_text = "yes" if truth else "no"
    classes = Tcss.true_label if truth else Tcss.false_label
    return HorizontalGroup(
        Label(label, classes=Tcss.truth_label), Label(label_text, classes=classes)
    )
