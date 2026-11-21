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
        self.dump_config_result = dump_config_result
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

    @work(description="Log initial application messages")
    async def _log_initial(self) -> None:
        if "debug" in self.app.features:
            msg = f"Running textual --dev: {LogStr.debug_tab_enabled}"
            await self.mount_in_log(msg, Cv.warning_darken_3)
        self._mount_collapsible(self.dump_config_result)

    @work(description="Log stdout and stderr in a collapsible")
    async def _mount_collapsible(self, cr: CommandResult) -> None:
        await self.scroll.mount(widget_factory.cmd_result_collapsible(cmd_result=cr))

    async def mount_in_log(self, msg: str, color: Cv = Cv.secondary) -> None:
        log_static = self._log_static(msg, color)
        await self.scroll.mount(log_static)

    async def log_chezmoi_doctor(self, cr: CommandResult) -> None:
        await self.mount_in_log(LogStr.doctor_section.start, Cv.accent_darken_3)
        self.cmd_result = cr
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
        end_msg = self._log_static(LogStr.doctor_section.end, Cv.accent_darken_3)
        log_statics.append(end_msg)
        await self.scroll.mount_all(log_statics)

    def watch_cmd_result(self, cmd_result: CommandResult | None) -> None:
        if cmd_result is None:
            return
        self._mount_collapsible(cmd_result)
