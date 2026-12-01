from __future__ import annotations

from typing import TYPE_CHECKING

from rich.markup import escape
from textual.containers import Horizontal, HorizontalGroup
from textual.reactive import reactive
from textual.widgets import Collapsible, Label, Static

from chezmoi_mousse.str_enums import ColorVar, LabelStr, LogStr, ReadCmd, Tcss

if TYPE_CHECKING:
    from textual.app import ComposeResult

    from chezmoi_mousse.data_types import CommandResult


__all__ = ["TruthItem"]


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
        Static(cr.long_cmd, markup=False, classes=Tcss.slim_blue_label)
    ]
    contents.append(Static(LabelStr.stdout_output, classes=Tcss.green_no_border))
    contents.append(Static(f"{curated_stdout}", markup=False, classes=Tcss.cmd_output))
    contents.append(Static(LabelStr.stderr_output, classes=Tcss.green_no_border))
    contents.append(Static(f"{curated_stderr}", markup=False, classes=Tcss.cmd_output))
    return Collapsible(*contents, title=title)


def truth_widget(label: str, truth: bool) -> HorizontalGroup:
    label_text = "yes" if truth else "no"
    classes = Tcss.true_label if truth else Tcss.false_label
    return HorizontalGroup(
        Label(label, classes=Tcss.truth_label), Label(label_text, classes=classes)
    )


class TruthItem(Horizontal):
    value: reactive[bool] = reactive(False, init=False)

    def __init__(self, label: LabelStr) -> None:
        super().__init__(id=label.name)
        self._label_text = label

    def compose(self) -> ComposeResult:
        yield Label(self._label_text, classes=Tcss.truth_label)
        yield Label("no", classes=Tcss.false_label)

    def watch_value(self, value: bool) -> None:
        badge = self.query_children(Label).last()
        change_class = Tcss.true_label if value else Tcss.false_label
        badge.set_class(value, change_class)
        badge.set_class(not value, Tcss.false_label)
        badge.update("yes" if value else "no")
