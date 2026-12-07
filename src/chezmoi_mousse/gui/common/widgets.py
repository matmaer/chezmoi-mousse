from __future__ import annotations

from typing import TYPE_CHECKING

from rich.markup import escape
from textual.containers import Horizontal, VerticalGroup
from textual.reactive import reactive
from textual.widgets import Collapsible, Label, Static

from chezmoi_mousse.core.str_enums import BorderStr, ColorVar, Tcss
from chezmoi_mousse.str_enums import ReadCmd

if TYPE_CHECKING:
    from textual.app import ComposeResult

    from chezmoi_mousse.core.models import CommandResult
    from chezmoi_mousse.core.str_enums import LabelStr


__all__ = ["CmdResultCollapsible", "EmptyHatch", "TruthItem"]


class CmdResultCollapsible(VerticalGroup):
    def __init__(self, *, cr: CommandResult) -> None:
        self.cr = cr
        super().__init__()

    def compose(self) -> ComposeResult:
        yield Collapsible(
            *self._cmd_result_content(self.cr), title=self._get_title(self.cr)
        )

    def _get_title(self, cr: CommandResult) -> str:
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
        title = (
            f"[{color}][{ts}] {escape(cr.pretty_cmd)}[/] [{suffix_color}]{suffix}[/]"
        )
        return title

    def _cmd_result_content(self, cr: CommandResult) -> list[Static]:
        result = [Static(cr.long_cmd, markup=False, classes=Tcss.slim_blue_label)]

        # NOTE: Currently set styles programmatically or empty Static is not rendered
        no_show_css = "height: 1; padding: 0 1;"

        stdout = Static(cr.std_out, markup=False, classes=Tcss.cmd_output)
        stdout = stdout.set_styles(no_show_css) if not cr.std_out else stdout
        stdout_border = BorderStr.stdout if cr.std_out else BorderStr.stdout_no_output
        stdout.border_title = stdout_border

        stderr = Static(cr.std_err, markup=False, classes=Tcss.cmd_output)
        stderr = stderr.set_styles(no_show_css) if not cr.std_err else stderr
        stderr_border = BorderStr.stderr if cr.std_err else BorderStr.stderr_no_output
        stderr.border_title = stderr_border

        result.extend([stdout, stderr])
        return result


class EmptyHatch(Static):
    def __init__(self, info_str: str) -> None:
        self.info_str = info_str
        super().__init__(classes=Tcss.empty_hatch)

    def compose(self) -> ComposeResult:
        yield Label(self.info_str)


class TruthItem(Horizontal):
    value: reactive[bool] = reactive(False, init=False)

    def __init__(self, label_str: LabelStr, badge_bool: bool = False) -> None:
        super().__init__(id=label_str.name)
        self.label_str = label_str
        self.badge_bool = badge_bool
        self.badge_class = Tcss.true_label if badge_bool else Tcss.false_label

    def compose(self) -> ComposeResult:
        yield Label(self.label_str.value, classes=Tcss.truth_label)
        yield Label("yes" if self.badge_bool else "no", classes=self.badge_class)

    def watch_value(self, value: bool) -> None:
        badge = self.query_children(Label).last()
        badge.update("yes" if value else "no", layout=False)
        badge.toggle_class(Tcss.true_label, Tcss.false_label)
