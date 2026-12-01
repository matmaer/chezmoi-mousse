from __future__ import annotations

from typing import TYPE_CHECKING

from rich.markup import escape
from textual import work
from textual.containers import ScrollableContainer
from textual.reactive import reactive
from textual.widgets import Static, TabPane

from chezmoi_mousse import parsers
from chezmoi_mousse.gui.common import widgets
from chezmoi_mousse.str_enums import BtnLabel, ColorVar as Cv, LogStr, ReadCmd

if TYPE_CHECKING:
    from collections.abc import Iterable

    from textual import getters
    from textual.app import ComposeResult

    from chezmoi_mousse.data_types import CommandResult
    from chezmoi_mousse.gui.textual_app import ChezmoiGui


__all__ = ["LogsTab"]


class LogsTab(TabPane):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    cmd_result: reactive[CommandResult | None] = reactive(None, init=False)

    def __init__(self, dump_config_result: CommandResult) -> None:
        self.cr = dump_config_result
        super().__init__(id=BtnLabel.logs.pane_id, title=BtnLabel.logs)

    def compose(self) -> ComposeResult:
        yield ScrollableContainer()

    def on_mount(self) -> None:
        self.scroll = self.query_exactly_one(ScrollableContainer)
        self.mount_in_log(LogStr.app_log_initialized, Cv.foreground_darken_1)
        self._mount_collapsible(self.cr)
        self._log_initial()

    def _log_static(self, msg: str, cv: Cv, *, start: bool = False) -> Static:
        log_time = parsers.get_log_time()
        if start:
            msg = "--- " + msg + " ---"
            cv = Cv.accent_darken_3
        return Static(f"  [${cv}]{log_time} {escape(msg)}[/]")

    @work(description="Log initial application messages")
    async def _log_initial(self) -> None:
        if "debug" in self.app.features:
            self.mount_in_log(LogStr.debug_tab_enabled, Cv.warning_darken_3)

    def _mount_collapsible(self, cr: CommandResult) -> None:
        self.scroll.mount(widgets.cmd_result_collapsible(cr))
        self.scroll.scroll_end()

    def mount_in_log(
        self, msg: str, cv: Cv = Cv.secondary, start: bool = False
    ) -> None:
        log_static = self._log_static(msg, cv, start=start)
        self.scroll.mount(log_static)
        self.scroll.scroll_end()

    @work(description="Log chezmoi doctor output")
    async def log_chezmoi_doctor(self, cr: CommandResult) -> None:
        self.mount_in_log(LogStr.doctor_section, start=True)
        self._mount_collapsible(cr)
        log_statics: Iterable[Static] = []
        dr_lines = cr.out_list
        first_col: list[str] = [line.split()[0] for line in dr_lines if line.strip()]
        nothing_serious = True
        if "error" in first_col:
            static = self._log_static(LogStr.doctor_errors_found, Cv.text_error)
            log_statics.append(static)
            nothing_serious = False
        if "failed" in first_col:
            static = self._log_static(LogStr.doctor_failed_found, Cv.text_error)
            log_statics.append(static)
            nothing_serious = False
        if "warning" in first_col:
            static = self._log_static(LogStr.doctor_warnings_found, Cv.text_warning)
            log_statics.append(static)
            nothing_serious = False
        if "not set" in dr_lines:
            static = self._log_static(LogStr.doctor_not_set_found, Cv.text_warning)
            log_statics.append(static)
        if nothing_serious:
            static = self._log_static(LogStr.doctor_no_issue_found, Cv.text_success)
            log_statics.append(static)
        else:
            static = self._log_static(LogStr.doctor_minor_issues_found, Cv.text_warning)
            log_statics.append(static)
        self.scroll.mount_all(log_statics)

    def watch_cmd_result(self, cmd_result: CommandResult | None) -> None:
        if cmd_result is None:
            return
        if cmd_result.cmd_enum is ReadCmd.doctor:
            self.app.call_later(self.log_chezmoi_doctor, cmd_result)
        else:
            self._mount_collapsible(cmd_result)
