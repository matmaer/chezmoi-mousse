from __future__ import annotations

import asyncio
import dataclasses
import time
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

from rich.color import Color
from rich.segment import Segment, Segments
from rich.style import Style
from textual import on, work
from textual.app import App
from textual.binding import Binding
from textual.scrollbar import ScrollBar, ScrollBarRender
from textual.widgets import Button, Footer, RadioButton, TabbedContent, Tabs

from chezmoi_mousse import store
from chezmoi_mousse.asyncio_process_exec import (
    create_interactive_process,
    get_process_cmd_result,
)
from chezmoi_mousse.cached_cmd_results import CachedCommands
from chezmoi_mousse.chezmoi_paths import ChezmoiTreePaths
from chezmoi_mousse.data_types import InteractiveData
from chezmoi_mousse.debug.debug_tab import DebugLog, DebugTab
from chezmoi_mousse.gui.common.actionables import (
    DebugOpBtnGroup,
    FlatBtnVertical,
    OperateBtnGroup,
)
from chezmoi_mousse.gui.config_tab import ConfigTab
from chezmoi_mousse.gui.init_tab import InitTab
from chezmoi_mousse.gui.interactive_tab import InteractiveTab
from chezmoi_mousse.gui.logs_tab import LogsTab
from chezmoi_mousse.gui.operate_tab import (
    LeftSideVertical,
    OperateTab,
    RightSideVertical,
)
from chezmoi_mousse.gui.splash_screen import SplashScreen
from chezmoi_mousse.str_enums import (
    AssertStr,
    BindingAction,
    BindingDescription,
    BtnLabel,
    Chars,
    ChezmoiPrompts,
    LogStr,
    ReadCmd,
    StatusCode,
    WorkerName,
    WriteCmd,
)
from chezmoi_mousse.theme import chezmoi_mousse_dark

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from textual.app import ComposeResult
    from textual.containers import Vertical
    from textual.worker import Worker

    from chezmoi_mousse.data_types import CommandResult, NodeData


__all__ = ["ChezmoiGui"]

TITLE = " c h e z m o i  m o u s s e "

RadioButton.BUTTON_INNER = Chars.radio_button


class ChezmoiGui(App[str]):
    BINDINGS: ClassVar = [
        Binding(
            "ctrl+q",
            action="quit",
            description="Quit",
            key_display="Ctrl-q",
            priority=True,
        ),
        Binding(
            key="M,m",
            action=BindingAction.toggle_maximized,
            description=BindingDescription.maximize,
        ),
        Binding(
            key="C,c",
            action=BindingAction.toggle_context,
            description=BindingDescription.hide_context,
        ),
        Binding(
            key="T,t",
            action=BindingAction.toggle_tree,
            description=BindingDescription.hide_tree,
        ),
    ]

    CSS_PATH = "gui.tcss"

    def __init__(self) -> None:
        ScrollBar.renderer = CustomScrollBarRender  # monkey patch
        super().__init__()

    def _handle_exception(self, error: Exception) -> None:
        store.save_stacktrace()
        super()._handle_exception(error)

    def compose(self) -> ComposeResult:
        yield TabbedContent()
        yield Footer()

    def on_mount(self) -> None:
        self.cached = CachedCommands(self)
        self.current_node: NodeData
        self.query_exactly_one(TabbedContent).border_title = TITLE
        self.maximize_toggle = False
        self.register_theme(chezmoi_mousse_dark)
        self.theme = chezmoi_mousse_dark.name
        self.splash_screen = SplashScreen(name="splash_screen")
        self._run_startup_worker()

    async def _log_cmd_result(self, cmd_result: CommandResult) -> None:
        if cmd_result.cmd_enum is ReadCmd.doctor:
            self.logs_tab.log_chezmoi_doctor(cmd_result)
        else:
            self.logs_tab.cmd_result = cmd_result
        if isinstance(self.screen, SplashScreen):
            await self.splash_screen.write_log_msg(cmd_result=cmd_result)

    async def run_chezmoi_and_log(
        self,
        cmd: ReadCmd | WriteCmd,
        verb_arg: str | None = None,
        on_result: Callable[[CommandResult], None] | None = None,
    ) -> CommandResult:
        result = await get_process_cmd_result(cmd_enum=cmd, verb_arg=verb_arg)
        if on_result is not None:
            on_result(result)
        await self._log_cmd_result(result)

        return result

    async def _run_config_tab_commands(self) -> None:
        self.logs_tab.mount_in_log(LogStr.start_config_tab_commands, start=True)
        config_tab = self.query_exactly_one(ConfigTab)

        def update_config_tab(result: CommandResult) -> None:
            config_tab.cmd_result = result

        for cmd in (
            ReadCmd.doctor,
            ReadCmd.template_data,
            ReadCmd.cat_config,
            ReadCmd.ignored,
        ):
            self.run_worker(
                self.run_chezmoi_and_log(cmd, on_result=update_config_tab),
                name=cmd.name,
                description=f"{cmd.value} worker",
                group=WorkerName.startup_group,
                exit_on_error=False,
            )

    async def run_managed_commands(self) -> None:
        self.logs_tab.mount_in_log(LogStr.start_managed_commands, start=True)

        def cache_managed_outputs(cr: CommandResult) -> None:
            if cr.cmd_enum in (ReadCmd.status_files, ReadCmd.status_dirs):
                parsed = {Path(line[3:]): StatusCode(line[:2]) for line in cr.out_list}
            else:
                parsed = {Path(line) for line in cr.out_list}
            setattr(self.cached, cr.cmd_enum.name, parsed)

        managed_cmd_workers: list[Worker[CommandResult]] = [
            self.run_worker(
                self.run_chezmoi_and_log(cmd, on_result=cache_managed_outputs),
                name=cmd.name,
                description=f"{cmd.value} worker",
                group=WorkerName.startup_group,
                exit_on_error=False,
            )
            for cmd in ReadCmd.managed_commands()
        ]
        if self.cached.status_dirs or self.cached.status_files:
            store.init_data.status_paths = True
        if self.cached.managed_dirs or self.cached.managed_files:
            store.init_data.managed_paths = True
        if self.cached.unmanaged_dirs or self.cached.unmanaged_files:
            store.init_data.unmanaged_paths = True
        await self.workers.wait_for_complete(managed_cmd_workers)
        for worker in managed_cmd_workers:
            if worker.error is not None:
                self.notify(f"Command {worker.name} failed: {worker.error}")
        self.logs_tab.mount_in_log(LogStr.construct_cm_paths)
        new_tree_paths = ChezmoiTreePaths(
            _dest_dir=store.init_data.dest_dir,
            _man_dirs=self.cached.managed_dirs,
            _man_files=self.cached.managed_files,
            _status_dirs=self.cached.status_dirs,
            _status_files=self.cached.status_files,
            _un_man_dirs=self.cached.unmanaged_dirs,
            _un_man_files=self.cached.unmanaged_files,
        )
        await store.store_new_tree_paths(new_tree_paths)

    @work(description="app startup worker")
    async def _run_startup_worker(self) -> None:
        start_time = time.perf_counter()
        await self.push_screen(self.splash_screen)

        dump_cfg_cr = await get_process_cmd_result(cmd_enum=ReadCmd.dump_config)
        parsed = await store.init_data.parse_config(dump_cfg_cr.std_out)
        assert parsed, AssertStr.failed_to_parse_config

        tc = self.query_exactly_one(TabbedContent)

        await tc.add_pane(InitTab(id=BtnLabel.init.pane_id, title=BtnLabel.init))

        await tc.add_pane(LogsTab(dump_cfg_cr))
        self.logs_tab = self.query_exactly_one(LogsTab)
        store.init_data.logs_tab_mounted = True

        if store.init_data.source_dir_exists:
            cr = await self.run_chezmoi_and_log(
                ReadCmd.cm_repo_exists, verb_arg=str(store.init_data.git_dir)
            )
            store.init_data.repo_exists = cr.returncode == 0
        if store.init_data.repo_exists:
            cr = await self.run_chezmoi_and_log(ReadCmd.cm_commits_exist)
            store.init_data.commits_exist = cr.returncode == 0

        await tc.add_pane(ConfigTab(id=BtnLabel.config.pane_id, title=BtnLabel.config))
        config_tab = tc.query_exactly_one(ConfigTab)
        config_tab.cmd_result = dump_cfg_cr
        await self._run_config_tab_commands()

        await tc.add_pane(DebugTab(id=BtnLabel.debug.pane_id, title=BtnLabel.debug))
        self.debug_log = self.query_exactly_one(DebugLog)

        await self.run_managed_commands()
        await self.cached.warm_top_level_cache(store.cm_paths.all_node_data)

        await tc.add_pane(
            OperateTab(id=BtnLabel.operate.pane_id, title=BtnLabel.operate),
            before=BtnLabel.init.pane_id,
        )
        self.operate_tab = self.query_exactly_one(OperateTab)

        self.current_node = store.cm_paths.dest_dir_node_data
        self.operate_tab.show_dest_dir()

        await tc.add_pane(
            InteractiveTab(id=BtnLabel.interactive.pane_id, title=BtnLabel.interactive),
            after=BtnLabel.operate.pane_id,
        )
        tc.active = BtnLabel.operate.pane_id
        startup_workers = [
            w for w in self.workers if w.group == WorkerName.startup_group
        ]
        while not all(w.is_finished for w in startup_workers):
            await asyncio.sleep(0.05)
        await self.splash_screen.dismiss_after_fade_loop()
        elapsed = time.perf_counter() - start_time
        self.logs_tab.mount_in_log(f"Startup completed in {elapsed:.3f}s")

    def run_chezmoi_interactive(
        self,
        cmd_enum: WriteCmd,
        verb_arg: str | list[str] | None,
        prompt_handler: Callable[[str, list[str], str], Awaitable[str]],
        output_handler: Callable[[str], Awaitable[None]],
    ) -> Worker[CommandResult]:
        return self.run_worker(
            create_interactive_process(
                cmd_enum,
                verb_arg,
                prompt_handler=prompt_handler,
                output_handler=output_handler,
            ),
            name=f"interactive_{cmd_enum.name}",
            exit_on_error=False,
        )

    async def collect_chezmoi_paths_in_scope(
        self, path: str | None, dry_dict: dict[BtnLabel, str | None]
    ) -> dict[BtnLabel, str]:
        needs_update: list[BtnLabel] = [
            btn for btn, val in dry_dict.items() if val is None
        ]

        async def ignore_output(_output: str) -> None:
            pass

        async def collect_command(btn: BtnLabel) -> str:
            paths: list[str] = []
            conflict_suffix = " has changed since chezmoi last wrote it"

            async def answer_no(
                question: str, options: list[str], _output_before_prompt: str
            ) -> str:
                if question.endswith(conflict_suffix):
                    path_text = question.removesuffix(conflict_suffix)
                else:
                    _, separator, path_text = question.partition(" ")
                    if not separator or not path_text:
                        raise ValueError(f"Unexpected chezmoi question: {question!r}")
                    if btn.dry_cmd is WriteCmd.dry_destroy:
                        path_text = path_text.partition(
                            f" and {store.init_data.source_dir_str}"
                        )[0]
                paths.append(path_text.strip())

                if ChezmoiPrompts.no.prompt_item in options:
                    return ChezmoiPrompts.no.reply
                if ChezmoiPrompts.skip.prompt_item in options:
                    return ChezmoiPrompts.skip.reply
                return ChezmoiPrompts.quit.reply

            worker = self.run_chezmoi_interactive(
                btn.dry_cmd, path, answer_no, ignore_output
            )
            await self.workers.wait_for_complete([worker])
            assert worker.result is not None, AssertStr.unexpected_none
            self.logs_tab.cmd_result = worker.result
            if worker.result.out_list:
                return "\n".join(f"{Chars.bullet} {item}" for item in paths)
            return ""

        scope_workers: dict[BtnLabel, Worker[str]] = {
            btn: self.run_worker(
                collect_command(btn),
                name=btn.name,
                description=f"{btn.value} collect command worker",
                exit_on_error=False,
            )
            for btn in needs_update
        }
        await self.workers.wait_for_complete(list(scope_workers.values()))
        for btn, worker in scope_workers.items():
            dry_dict[btn] = worker.result
        return {k: v for k, v in dry_dict.items() if v is not None}

    ############################
    # Message Handling Methods #
    ############################

    @on(Button.Pressed)
    def handle_operate_button(self, event: Button.Pressed) -> None:
        btn_enum = BtnLabel(str(event.button.label))
        if btn_enum in BtnLabel.op_chezmoi():
            event.stop()
            node = self.current_node
            interactive_tab = self.query_exactly_one(InteractiveTab)
            interactive_tab.data = InteractiveData(
                btn_label=btn_enum, path_scope="", node_data=node
            )
            self.query_exactly_one(TabbedContent).active = BtnLabel.interactive.pane_id

    ##################
    # Action Methods #
    ##################

    def _update_binding_description(
        self, binding_action: BindingAction, new_description: str
    ) -> None:
        if isinstance(self.screen, SplashScreen):
            return
        for key, binding in self._bindings:
            if binding.action == binding_action:
                updated_binding = dataclasses.replace(
                    binding, description=new_description
                )
                if key in self._bindings.key_to_bindings:
                    bindings_list = self._bindings.key_to_bindings[key]
                    for i, b in enumerate(bindings_list):
                        if b.action == binding_action:
                            bindings_list[i] = updated_binding
                            break
                break
        self.refresh_bindings()

    def action_toggle_maximized(self) -> None:
        if isinstance(self.screen, SplashScreen):
            return
        tc = self.query_exactly_one(TabbedContent)
        active_pane = tc.active_pane
        if tc.active_pane is None:
            return
        left_side: FlatBtnVertical | Vertical | None = None
        right_side: RightSideVertical | None = None
        operation_buttons = None

        main_tabs = self.query_exactly_one(Tabs)
        main_tabs.display = not main_tabs.display

        if isinstance(active_pane, OperateTab):
            left_side = active_pane.query_exactly_one(LeftSideVertical)
            right_side = active_pane.query_exactly_one(RightSideVertical)
            operation_buttons = active_pane.query_exactly_one(OperateBtnGroup)
        elif isinstance(active_pane, ConfigTab):
            left_side = active_pane.query_exactly_one(FlatBtnVertical)
        elif isinstance(active_pane, DebugTab):
            left_side = active_pane.query_exactly_one(FlatBtnVertical)
            op_btn_groups = active_pane.query(DebugOpBtnGroup).results()
            for group in op_btn_groups:
                if self.maximize_toggle is False:
                    group.display = False
                elif self.maximize_toggle is True:
                    group.display = True

        if left_side is not None:
            if self.maximize_toggle is False:
                left_side.display = False
            elif self.maximize_toggle is True:
                left_side.display = True
        if right_side is not None:
            if self.maximize_toggle is False:
                right_side.display = False
            elif self.maximize_toggle is True:
                right_side.display = True
        if operation_buttons is not None:
            operation_buttons.display = not operation_buttons.display

        self.maximize_toggle = not self.maximize_toggle
        new_description = (
            BindingDescription.maximize
            if self.maximize_toggle is True
            else BindingDescription.minimize
        )
        self._update_binding_description(
            binding_action=BindingAction.toggle_maximized,
            new_description=new_description,
        )

    def action_toggle_context(self) -> None:
        if isinstance(self.screen, SplashScreen):
            return
        tc = self.query_exactly_one(TabbedContent)
        if tc.active != BtnLabel.operate.pane_id or tc.active_pane is None:
            return
        right_side = tc.active_pane.query_exactly_one(RightSideVertical)
        right_side.display = not right_side.display
        new_description = (
            BindingDescription.hide_context
            if right_side.display is True
            else BindingDescription.show_context
        )
        self._update_binding_description(
            binding_action=BindingAction.toggle_context, new_description=new_description
        )

    def action_toggle_tree(self) -> None:
        if isinstance(self.screen, SplashScreen):
            return
        tc = self.query_exactly_one(TabbedContent)
        if tc.active != BtnLabel.operate.pane_id or tc.active_pane is None:
            return
        left_side = tc.active_pane.query_exactly_one(LeftSideVertical)
        left_side.display = not left_side.display

        new_description = (
            BindingDescription.hide_tree
            if left_side.display is True
            else BindingDescription.show_tree
        )
        self._update_binding_description(
            binding_action=BindingAction.toggle_tree, new_description=new_description
        )

    @on(TabbedContent.TabActivated)
    def handle_tab_activated(self) -> None:
        if isinstance(self.screen, SplashScreen):
            return
        active_pane = self.query_exactly_one(TabbedContent).active_pane
        if active_pane is None:
            return
        self.refresh_bindings()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool:
        _ = parameters
        if isinstance(self.screen, SplashScreen):
            return False
        if action in (BindingAction.toggle_tree, BindingAction.toggle_context):
            return (
                isinstance(
                    self.query_exactly_one(TabbedContent).active_pane, OperateTab
                )
                and self.maximize_toggle is False
            )
        return True


####################################################################################
# For monkey patching the textual ScrollBar.renderer method in ChezmoiGui __init__ #
####################################################################################


class CustomScrollBarRender(ScrollBarRender):
    HORIZONTAL_BARS: ClassVar[list[str]] = [Chars.lower_3_8ths_block] * 7 + [" "]

    @classmethod
    def render_bar(
        cls,
        size: int = 25,
        virtual_size: float = 50,
        window_size: float = 20,
        position: float = 0,
        thickness: int = 1,
        vertical: bool = True,
        back_color: Color = Color.parse("#555555"),  # noqa: B008
        bar_color: Color = Color.parse("bright_magenta"),  # noqa: B008
    ) -> Segments:
        segments_object = super().render_bar(
            size,
            virtual_size,
            window_size,
            position,
            thickness,
            vertical,
            back_color,
            bar_color,
        )

        if vertical:  # For a vertical, render with the original render_bar
            return segments_object

        segments = list(segments_object.segments)

        for i, segment in enumerate(segments):
            if segment.style and segment.style.reverse:
                new_style = segment.style + Style(reverse=False)
                segments[i] = Segment(Chars.lower_3_8ths_block, new_style)

        return Segments(segments, new_lines=False)
