from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from rich.markup import escape
from textual import work
from textual.containers import ScrollableContainer
from textual.reactive import reactive
from textual.widgets import Static, TabPane

from chezmoi_mousse.gui.common import widget_factory
from chezmoi_mousse.str_enums import BtnLabel, ColorVar as Cv, LogStr

if TYPE_CHECKING:
    from textual import getters
    from textual.app import ComposeResult

    from chezmoi_mousse.data_types import CommandResult
    from chezmoi_mousse.gui.textual_app import ChezmoiGui


__all__ = ["LogsTab"]


class LogsTab(TabPane):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    cmd_result: reactive[CommandResult | None] = reactive(None, init=False)
    log_lines: reactive[list[str] | None] = reactive(None, init=False)

    def __init__(self, pre_mount_results: list[CommandResult]) -> None:
        self.pre_mount_results = pre_mount_results
        super().__init__(id=BtnLabel.logs.pane_id, title=BtnLabel.logs)

    def compose(self) -> ComposeResult:
        with ScrollableContainer():
            yield self._log_static(LogStr.app_log_initialized, Cv.foreground_darken_1)

    def on_mount(self) -> None:
        self.scroll = self.query_exactly_one(ScrollableContainer)
        self._log_initial()

    def _log_static(self, msg: str, color: Cv) -> Static:
        log_time = f"[{datetime.now().strftime('%H:%M:%S')}]"
        return Static(f"  [${color}]{log_time} {escape(msg)}[/]")

    @work(description="Log stdout and stderr in a collapsible")
    async def _mount_collapsible(self, cr: CommandResult) -> None:
        await self.scroll.mount(widget_factory.cmd_result_collapsible(cmd_result=cr))

    async def mount_in_log(self, msg: str, color: Cv = Cv.secondary) -> None:
        log_static = self._log_static(msg, color)
        await self.scroll.mount(log_static)

    async def _mount_all_in_log(self, tuples: list[tuple[str, Cv]]) -> None:
        for tup in tuples:
            msg, color = tup
            log_static = self._log_static(msg, color)
            await self.scroll.mount(log_static)

    @work(description="Log initial application messages")
    async def _log_initial(self) -> None:
        if "debug" in self.app.features:
            msg = f"Running textual --dev: {LogStr.debug_tab_enabled}"
            await self.mount_in_log(msg, Cv.warning_darken_3)
        for cmd_result in self.pre_mount_results:
            self._mount_collapsible(cmd_result)

    async def log_doctor_summary(self, dr_lines: list[str]) -> None:
        await self.mount_in_log(LogStr.doctor_section.start, Cv.accent_darken_3)
        tuples: list[tuple[str, Cv]] = []
        first_col: list[str] = [line.split()[0] for line in dr_lines if line.strip()]
        nothing_serious = True
        if "error" in first_col:
            tuples.append((LogStr.doctor_errors_found, Cv.text_error))
            nothing_serious = False
        if "failed" in first_col:
            tuples.append((LogStr.doctor_failed_found, Cv.text_error))
            nothing_serious = False
        if "warning" in first_col:
            tuples.append((LogStr.doctor_warnings_found, Cv.text_warning))
            nothing_serious = False
        if "not set" in dr_lines:
            tuples.append((LogStr.doctor_not_set_found, Cv.text_warning))
        if nothing_serious:
            tuples.append((LogStr.doctor_no_issue_found, Cv.text_success))
        else:
            tuples.append((LogStr.doctor_minor_issues_found, Cv.text_warning))

        await self._mount_all_in_log(tuples)
        await self.mount_in_log(LogStr.doctor_section.end, Cv.accent_darken_3)

    @work(description="Log command output lines")
    async def _log_cmd_lines(
        self, log_lines: list[str], color_var: Cv = Cv.secondary
    ) -> None:
        log_statics: list[Static] = []
        for line in log_lines:
            log_statics.append(self._log_static(line, color_var))
        await self.scroll.mount_all(log_statics)

    def watch_cmd_result(self, cmd_result: CommandResult | None) -> None:
        if cmd_result is None:
            return
        self._mount_collapsible(cmd_result)

    async def watch_log_lines(self, log_lines: list[str] | None) -> None:
        if log_lines is None:
            return
        tuples = [(line, Cv.secondary) for line in log_lines]
        await self._mount_all_in_log(tuples)
