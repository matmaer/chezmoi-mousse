from __future__ import annotations

import inspect
import os
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

from rich._inspect import Inspect
from rich.markup import escape
from textual import on, work
from textual.containers import Horizontal, ScrollableContainer, Vertical
from textual.widgets import Button, ContentSwitcher, RichLog, Static, TabPane

from chezmoi_mousse import store
from chezmoi_mousse.adapters import parsers
from chezmoi_mousse.debug.test_paths import TestPaths
from chezmoi_mousse.gui.common.actionables import DebugOpBtnGroup, NavBtnVertical
from chezmoi_mousse.str_enums import BtnLabel, ColorVar, Crash, LabelStr, LogStr, Tcss

try:
    import psutil
except ImportError:
    psutil = None


if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

    from textual import getters
    from textual.app import ComposeResult

    from chezmoi_mousse.gui.textual_app import ChezmoiGui

__all__ = ["DebugLog", "DebugTab"]


ENV_KEYS_TO_SHOW: set[str] = {
    "CHEZMOI_MOUSSE_PILOT_MODE",
    "COLORTERM",
    "DESKTOP_SESSION",
    "DISPLAY",
    "HOME",
    "PATH",
    "PYTHONPATH",
    "SHELL",
    "SHLVL",
    "TERM",
    "TERMINFO_DIRS",
    "TERMINFO",
    "USER",
}


class DebugLog(RichLog):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    def __init__(self) -> None:
        super().__init__(id="aoeuaoeuaoeuaoeu", markup=True, max_lines=10000, wrap=True)

    def on_mount(self) -> None:
        self.write_ready(LogStr.debug_log_initialized)

    def _get_log_line(self, msg: str, color: ColorVar) -> str:
        log_time = f"[[green]{datetime.now().strftime('%H:%M:%S')}[/]]"
        msg_color = self.app.theme_variables[color.value]
        return f"{log_time} [{msg_color}]{escape(msg)}[/]"

    def write_app_log_msg(self, message: str) -> None:
        self.write(self._get_log_line(message, ColorVar.secondary))

    def write_cmd(self, pretty_cmd: str, returncode: int) -> None:
        color = ColorVar.text_success if returncode == 0 else ColorVar.text_warning
        self.write(self._get_log_line(f"{pretty_cmd} (returncode {returncode})", color))

    def write_error(self, message: str) -> None:
        self.write(self._get_log_line(message, ColorVar.text_error))

    def write_ready(self, message: str) -> None:
        self.write(self._get_log_line(f"{message}", ColorVar.accent_darken_3))

    def write_success(self, message: str) -> None:
        self.write(self._get_log_line(message, ColorVar.text_success))

    def write_warning(self, message: str) -> None:
        self.write(self._get_log_line(message, ColorVar.text_warning))

    def write_text_block(self, message: str) -> None:
        color = self.app.theme_variables[ColorVar.foreground_darken_2]
        escaped_lines = [
            f"[{color}]{escape(line)}[/]"
            for line in message.splitlines()
            if line.strip() != ""
        ]
        self.write("  \n".join(escaped_lines))

    def write_info(self, message: str) -> None:
        self.write(self._get_log_line(message, ColorVar.foreground_darken_2))

    def write_inspect(self, some_object: object) -> None:
        inspector = Inspect(some_object, all=False, methods=True, private=True)
        self.write(inspector)

    def mro(self, mro: tuple[type, ...]) -> None:
        """Parameter mro accepts self.__class__.__mro__ or SomeClass.__mro__"""
        self.write_info("Method Resolution Order:")

        exclude = {
            "typing.Generic",
            "builtins.object",
            "textual.dom.DOMNode",
            "textual.message_pump.MessagePump",
        }

        pretty_mro = " -> ".join(
            f"{qname}\n"
            for cls in mro
            if not any(
                e in (qname := f"{cls.__module__}.{cls.__qualname__}") for e in exclude
            )
        )
        self.write_text_block(pretty_mro)

    def list_attr(
        self,
        obj: object,
        *,
        filter_text: str | None = None,
        show_method_sources: bool = False,
    ) -> None:
        members = [attr for attr in dir(obj) if not attr.startswith("_")]
        if filter_text is not None:
            members = [m for m in members if filter_text in m]

        if show_method_sources is True:
            for member_name in members:
                member = getattr(obj, member_name)
                if inspect.isroutine(member):
                    self.write_info(f"Source for method {member_name}:")
                    try:
                        source = inspect.getsource(member)
                        self.write_text_block(source)
                    except OSError as e:
                        self.write_error("Could not retrieve source")
                        self.write_text_block(f"{e}")

        def _type_for(name: str) -> str:
            val = getattr(obj, name)
            if inspect.isclass(val):
                return "class"
            if inspect.ismodule(val):
                return "module"
            if inspect.isroutine(val):
                if show_method_sources is True:
                    self.callable_source(val)
                return str(type(val).__name__)
            return str(type(val).__name__)

        members_with_types = [f"{m}: {_type_for(m)}" for m in members]
        self.write_info(f"{obj.__class__.__name__} attributes:")
        self.write_text_block("\n".join(members_with_types))

    def callable_source(self, callable: Callable[..., Any]) -> None:
        self.write_info(f"Function source for {callable.__name__}:")
        try:
            source = inspect.getsource(callable)
            self.write_text_block(source)
        except OSError as e:
            self.write_error("Could not retrieve source")
            self.write_text_block(f"{e}")


class ColorVarStatic(Static): ...


class DevContainerStatic(Static): ...


class DomNodeStatic(Static): ...


class EnvVarStatic(Static): ...


class TestPathsStatic(Static): ...


class DebugTab(TabPane):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    MiB = 1024 * 1024

    previous_rss = 0
    peak_rss_mb = 0
    current_rss_mb = 0

    op_btn_map: ClassVar[dict[BtnLabel, tuple[BtnLabel, ...]]] = {
        BtnLabel.debug_dev: (BtnLabel.next_commit, BtnLabel.next_repo, BtnLabel.purge),
        BtnLabel.debug_test_paths: (
            BtnLabel.list_paths,
            BtnLabel.create_diffs,
            BtnLabel.create_paths,
            BtnLabel.remove_paths,
        ),
        BtnLabel.debug_log: (
            BtnLabel.log_memory,
            BtnLabel.start_auto_log,
            BtnLabel.stop_auto_log,
        ),
        BtnLabel.debug_dom_nodes: (),
        BtnLabel.debug_env_vars: (),
        BtnLabel.debug_colors: (),
    }

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield NavBtnVertical(labels=tuple(self.op_btn_map))
            with (
                Vertical(
                    Static(BtnLabel.debug_dev.main_label, classes=Tcss.main_label)
                ),
                ContentSwitcher(initial=store.debug_ids.container.dev_container),
            ):
                yield ScrollableContainer(
                    DevContainerStatic(str(store.HOME_DIR), classes=Tcss.info),
                    DebugOpBtnGroup(labels=self.op_btn_map[BtnLabel.debug_dev]),
                    id=store.debug_ids.container.dev_container,
                )
                yield ScrollableContainer(
                    TestPathsStatic(classes=Tcss.info),
                    DebugOpBtnGroup(labels=self.op_btn_map[BtnLabel.debug_test_paths]),
                    id=store.debug_ids.container.test_paths,
                )
                yield ScrollableContainer(
                    DebugLog(),
                    DebugOpBtnGroup(labels=self.op_btn_map[BtnLabel.debug_log]),
                    id=store.debug_ids.container.debug_log,
                )
                yield ScrollableContainer(
                    DomNodeStatic(LabelStr.not_set, classes=Tcss.surface),
                    id=store.debug_ids.container.dom_nodes,
                )
                yield ScrollableContainer(
                    EnvVarStatic(classes=Tcss.surface),
                    id=store.debug_ids.container.env_vars,
                )
                yield ScrollableContainer(
                    ColorVarStatic(LabelStr.not_set, markup=True, classes=Tcss.surface),
                    id=store.debug_ids.container.color_vars,
                )

    def on_mount(self) -> None:
        container = self.query_one(
            store.debug_ids.container.debug_log_q, ScrollableContainer
        )
        self.debug_log = container.query_exactly_one(DebugLog)
        if psutil is not None:
            self.process = psutil.Process(os.getpid())
            self.previous_rss = self.process.memory_info().rss / self.MiB
            self.peak_rss_mb = self.process.memory_info().rss / self.MiB
            self.current_rss_mb = self.process.memory_info().rss / self.MiB
            self.auto_log_timer = self.set_interval(
                name="auto_log", interval=2, callback=self._log_mem_usage
            )
            self.auto_log = True
            self.debug_log.write_app_log_msg(f"{LogStr.auto_log}")
            self.debug_log.write_app_log_msg(
                f"Pre-init memory peak: {self.peak_rss_mb:5.2f} MiB"
            )
        else:
            container.query_exactly_one(DebugOpBtnGroup).display = False

        self.test_paths = TestPaths()
        all_buttons = self.query(Button).results()
        flat_btn_group = self.query_exactly_one(NavBtnVertical)
        self.cs_buttons = flat_btn_group.query(Button).results()
        self.op_buttons = [b for b in all_buttons if b not in self.cs_buttons]
        self.test_paths_static = self.query_exactly_one(TestPathsStatic)
        self.test_paths_static.update(self.test_paths.report_test_paths())
        self.app.call_later(self._log_dom_nodes)

        self._set_dev_container_info()
        self._log_env_vars()
        self.app.call_later(self._set_color_var_info)

    def _set_dev_container_info(self) -> None:
        dev_container_static = self.query_exactly_one(DevContainerStatic)
        text: list[str] = [f"$HOME env variable: {os.environ.get('HOME', 'not found')}"]
        text.append(f"Path.home() output: {Path.home()}")
        dev_container_static.update("\n".join(text))

    def _log_env_vars(self) -> None:
        ENV_KEYS_TO_SHOW.remove("PATH")
        path_value = os.environ.get("PATH", "No PATH environment variable found")
        paths = path_value.split(os.pathsep)
        path_var_str = "PATH:" + "\nPATH:".join(paths) + "\n\n"
        env_var_str = "\n".join(
            f"{k}: {v}"
            for k, v in os.environ.items()
            if k in ENV_KEYS_TO_SHOW or "chezmoi" in k.lower() or "textual" in k.lower()
        )
        content = parsers.highlight_string(path_var_str + env_var_str, lang="ini")
        self.query_exactly_one(EnvVarStatic).update(content)

    def _set_color_var_info(self) -> None:
        self.color_var_static = self.query_exactly_one(ColorVarStatic)
        title = "ColorVar colors"
        to_write: list[str] = [f"{title}\n{len(title) * '-'}"]
        for color_var in ColorVar:
            color = self.app.theme_variables[color_var.value]
            to_write.append(f"[{color}]{color_var.name}:{color_var.value}[/]")

        cm_cs = self.app.current_theme.to_color_system().generate()
        textual_dark = self.app.get_theme("textual-dark")
        assert textual_dark is not None, Crash.unexpected_none
        td_cs = textual_dark.to_color_system().generate()

        colored_differences = [
            f"{k}: [{td_cs[k]}]{td_cs[k]}[/] -> [{cm_cs[k]}]{cm_cs[k]}[/]"
            for k in sorted(cm_cs)
            if cm_cs[k] != td_cs.get(k)
        ]

        title = "ColorSystem against textual-dark"
        to_write.append(f"\n{title}\n{len(title) * '-'}")
        to_write.append("\n".join(colored_differences))

        title = "ColorSystem chezmoi-mousse-dark"
        to_write.append(f"\n{title}\n{len(title) * '-'}")
        for k, v in cm_cs.items():
            to_write.append(f"[{v}]{k}: {v}[/]")
        self.color_var_static.update("\n".join(to_write))

    def _log_mem_usage(self, manual: bool = False) -> None:
        if not hasattr(self, "process"):
            return
        self.current_rss_mb = self.process.memory_info().rss / self.MiB
        # Check for >2% shift relative to previous reading
        auto_increase = self.current_rss_mb > self.previous_rss * 1.02
        auto_decrease = self.current_rss_mb < self.previous_rss * 0.98
        auto_new_peak = self.current_rss_mb > self.peak_rss_mb * 1.02
        new_peak = self.current_rss_mb > self.peak_rss_mb

        current_rss_str = f"{self.current_rss_mb:5.2f} MiB"

        # Update peak RAM usage
        if new_peak:
            self.peak_rss_mb = self.current_rss_mb
            msg = f"New peak: {self.peak_rss_mb:5.2f} MiB"
        elif auto_increase:
            msg = f"Memory increased: {current_rss_str}"
        elif auto_decrease:
            msg = f"Memory decreased: {current_rss_str}"
        else:
            msg = f"Current memory usage: {current_rss_str}"

        if manual:
            if new_peak:
                self.debug_log.write_warning(f"{msg}")
            self.debug_log.write_info(f"{f'Current memory usage: {current_rss_str}'}")
        elif self.auto_log and auto_new_peak:
            self.debug_log.write_warning(f"{msg}")
        elif self.auto_log and auto_decrease:
            self.previous_rss = self.current_rss_mb
            self.debug_log.write_success(f"{msg}")
        elif self.auto_log and auto_increase:
            self.previous_rss = self.current_rss_mb
            self.debug_log.write_warning(f"{msg}")

    @work(description="Log DOM nodes")
    async def _log_dom_nodes(self) -> None:
        to_log: list[str] = []

        app_nodes = list(self.app.walk_children())
        to_log.append(f"self.app DOMNode count: {len(app_nodes)}\n")

        app_nodes_with_id = [item for item in app_nodes if item.id is not None]
        to_log.append(f"DOMNodes with id: {len(app_nodes_with_id)}")
        for item in sorted(app_nodes_with_id, key=str):
            to_log.append(f"{item}")

        app_nodes_without_id = [item for item in app_nodes if item.id is None]
        to_log.append(f"\nDOMNodes without id: {len(app_nodes_without_id)}")
        for item in sorted(app_nodes_without_id, key=str):
            to_log.append(f"{item}")

        screen_nodes = list(self.screen.walk_children())
        to_log.append(f"\nself.screen DOMNode count: {len(screen_nodes)}\n")

        screen_nodes_with_id = [item for item in screen_nodes if item.id is not None]
        to_log.append(f"DOMNodes with id: {len(screen_nodes_with_id)}")
        for item in sorted(screen_nodes_with_id, key=str):
            to_log.append(f"{item}")

        screen_nodes_without_id = [item for item in screen_nodes if item.id is None]
        to_log.append(f"\nDOMNodes without id: {len(screen_nodes_without_id)}")
        for item in sorted(screen_nodes_without_id, key=str):
            to_log.append(f"{item}")

        to_log_highlighted = parsers.highlight_string("\n".join(to_log))
        self.query_exactly_one(DomNodeStatic).update(to_log_highlighted)

    @on(Button.Pressed)
    def switch_content(self, event: Button.Pressed) -> None:
        event.stop()
        switcher = self.query_exactly_one(ContentSwitcher)
        label_str = str(event.button.label)
        btn_enum = BtnLabel(label_str)
        main_label = self.query_one(Tcss.main_label.q, Static)
        if btn_enum in [*self.op_btn_map]:
            if btn_enum == BtnLabel.debug_dev:
                switcher.current = store.debug_ids.container.dev_container
                main_label.update(BtnLabel.debug_dev.main_label)
            elif btn_enum == BtnLabel.debug_test_paths:
                switcher.current = store.debug_ids.container.test_paths
                main_label.update(BtnLabel.debug_test_paths.main_label)
            elif btn_enum == BtnLabel.debug_log:
                switcher.current = store.debug_ids.container.debug_log
                main_label.update(BtnLabel.debug_log.main_label)
            elif btn_enum == BtnLabel.debug_dom_nodes:
                switcher.current = store.debug_ids.container.dom_nodes
                main_label.update(BtnLabel.debug_dom_nodes.main_label)
            elif btn_enum == BtnLabel.debug_env_vars:
                switcher.current = store.debug_ids.container.env_vars
                main_label.update(BtnLabel.debug_env_vars.main_label)
            elif btn_enum == BtnLabel.debug_colors:
                switcher.current = store.debug_ids.container.color_vars
                main_label.update(BtnLabel.debug_colors.main_label)

        elif btn_enum in self.op_btn_map[BtnLabel.debug_log]:
            if btn_enum is BtnLabel.log_memory:
                self._log_mem_usage(manual=True)
            elif btn_enum is BtnLabel.start_auto_log:
                event.button.disabled = True
                for btn in self.op_buttons:
                    if str(btn.label) == BtnLabel.stop_auto_log:
                        btn.disabled = False
                self.debug_log.write_success(LogStr.auto_log_started)
                self.auto_log_timer.resume()
                self.auto_log = True
                return
            elif btn_enum is BtnLabel.stop_auto_log:
                event.button.disabled = True
                for btn in self.op_buttons:
                    if str(btn.label) == BtnLabel.start_auto_log:
                        btn.disabled = False
                self.auto_log_timer.pause()
                self.auto_log = False
                self.debug_log.write_error(LogStr.auto_log_stopped)

        elif btn_enum in (
            BtnLabel.list_paths,
            BtnLabel.create_diffs,
            BtnLabel.remove_paths,
            BtnLabel.create_paths,
        ):
            result: str | None = None
            if btn_enum is BtnLabel.list_paths:
                result = self.test_paths.report_test_paths()
            elif btn_enum is BtnLabel.create_diffs:
                result = self.test_paths.create_diffs()
            elif btn_enum is BtnLabel.remove_paths:
                result = self.test_paths.remove_existing_test_paths()
            elif btn_enum is BtnLabel.create_paths:
                result = self.test_paths.create_missing_test_paths()
            if result is not None:
                self.test_paths_static.update(result)

        elif btn_enum in (BtnLabel.next_commit, BtnLabel.next_repo, BtnLabel.purge):
            self.notify(LogStr.not_implemented)
