from __future__ import annotations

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

from chezmoi_mousse import path_funcs, store
from chezmoi_mousse.asyncio_process_exec import (
    create_interactive_process,
    get_process_cmd_result,
)
from chezmoi_mousse.chezmoi_paths import ChezmoiTreePaths
from chezmoi_mousse.debug.debug_tab import DebugLog, DebugTab
from chezmoi_mousse.gui.common.actionables import FlatBtnGroup, OperateBtnGroup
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
    BindingAction,
    BindingDescription,
    BtnLabel,
    Chars,
    ChezmoiPrompts,
    LogStr,
    ReadCmd,
    StatusCode,
    WriteCmd,
)
from chezmoi_mousse.theme import chezmoi_mousse_dark, chezmoi_mousse_light

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from textual.app import ComposeResult
    from textual.containers import Vertical
    from textual.worker import Worker

    from chezmoi_mousse.cached_cmd_results import DryDefaultsDict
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
        self.pre_mount_results: list[CommandResult] = []
        self.init_phase = True
        self.current_node: NodeData
        self.query_exactly_one(TabbedContent).border_title = TITLE
        self.maximize_toggle = False
        self.register_theme(chezmoi_mousse_dark)
        self.theme = "chezmoi-mousse-dark"
        self.splash_screen = SplashScreen(name="splash_screen")
        self.register_theme(chezmoi_mousse_light)
        self._run_startup_worker()

    async def _log_cmd_result(self, cmd_result: CommandResult) -> None:
        if self.init_phase is False:
            self.logs_tab.cmd_result = cmd_result
        if isinstance(self.screen, SplashScreen):
            await self.splash_screen.write_log_msg(cmd_result=cmd_result)

    async def _run_splash_commands(self) -> None:
        splash_workers: list[Worker[CommandResult]] = []
        for cmd in (
            ReadCmd.doctor,
            ReadCmd.template_data,
            ReadCmd.git_remote,
            ReadCmd.cat_config,
            ReadCmd.ignored,
        ):
            splash_worker = self.run_worker(
                get_process_cmd_result(cmd.value, cmd_enum=cmd, verb_arg=None),
                name=f"{cmd.name}",
                group="splash_log_workers",
                exit_on_error=False,
            )
            splash_workers.append(splash_worker)
        await self.workers.wait_for_complete(splash_workers)
        config_tab = self.query_exactly_one(ConfigTab)
        for worker in splash_workers:
            if worker.result is None:
                self.notify(f"Received no result for {worker.name}")
                continue
            if worker.result.cmd_enum is ReadCmd.git_remote:
                continue
            config_tab.cmd_result = worker.result
            await self._log_cmd_result(worker.result)

    async def run_managed_commands(self) -> None:
        read_cmds = (
            ReadCmd.unmanaged_files,
            ReadCmd.unmanaged_dirs,
            ReadCmd.managed_files,
            ReadCmd.managed_dirs,
            ReadCmd.status_files,
            ReadCmd.status_dirs,
        )

        # Run the 6 initial read commands in parallel
        cmd_workers: dict[ReadCmd, Worker[CommandResult]] = {
            cmd: self.run_worker(
                get_process_cmd_result(cmd.value, cmd_enum=cmd, verb_arg=None),
                name=cmd.name,
                group="managed_read_workers",
                exit_on_error=False,
            )
            for cmd in read_cmds
        }
        await self.workers.wait_for_complete(list(cmd_workers.values()))

        cmd_to_cr_map: dict[ReadCmd, (CommandResult)] = {}
        for cmd, worker in cmd_workers.items():
            if worker.result is None:
                self.notify(f"Received no result for {worker.name}")
                continue
            cmd_to_cr_map[cmd] = worker.result
            await self._log_cmd_result(worker.result)

        man_dirs_list = cmd_to_cr_map[ReadCmd.managed_dirs].out_list
        man_files_list = cmd_to_cr_map[ReadCmd.managed_files].out_list

        # Run source-path workers in parallel (only for non-empty target lists)
        source_workers: dict[str, Worker[CommandResult]] = {}
        if man_files_list:
            source_workers["files"] = self.run_worker(
                get_process_cmd_result(
                    (*ReadCmd.source_path.value, *man_files_list),
                    cmd_enum=ReadCmd.source_path,
                    verb_arg=man_files_list,
                ),
                name="source_path_files",
                group="source_path_workers",
                exit_on_error=False,
            )
        if man_dirs_list:
            source_workers["dirs"] = self.run_worker(
                get_process_cmd_result(
                    (*ReadCmd.source_path.value, *man_dirs_list),
                    cmd_enum=ReadCmd.source_path,
                    verb_arg=man_dirs_list,
                ),
                name="source_path_dirs",
                group="source_path_workers",
                exit_on_error=False,
            )

        if source_workers:
            await self.workers.wait_for_complete(list(source_workers.values()))

        raw_source_dirs: list[str] = []
        if "dirs" in source_workers:
            dirs_worker = source_workers["dirs"]
            if dirs_worker.result is None:
                self.notify("Received no result for source_path_dirs")
            else:
                raw_source_dirs = dirs_worker.result.out_list
                await self.splash_screen.write_log_msg(
                    prefix_suffix=(
                        ReadCmd.source_path.pretty_cmd,
                        LogStr.on_managed_dirs,
                    )
                )
                self.logs_tab.cmd_result = dirs_worker.result

        raw_source_files: list[str] = []
        if "files" in source_workers:
            files_worker = source_workers["files"]
            if files_worker.result is None:
                self.notify("Received no result for source_path_files")
            else:
                raw_source_files = files_worker.result.out_list
                await self.splash_screen.write_log_msg(
                    prefix_suffix=(
                        ReadCmd.source_path.pretty_cmd,
                        LogStr.on_managed_files,
                    )
                )
                self.logs_tab.cmd_result = files_worker.result

        # 3. Parse paths & statuses in memory
        managed_dirs = [Path(line) for line in man_dirs_list]
        managed_files = [Path(line) for line in man_files_list]
        source_dirs = [Path(line) for line in raw_source_dirs]
        source_files = [Path(line) for line in raw_source_files]

        status_dirs = {
            Path(line[3:]): StatusCode(line[:2])
            for line in cmd_to_cr_map[ReadCmd.status_dirs].out_list
        }
        status_files = {
            Path(line[3:]): StatusCode(line[:2])
            for line in cmd_to_cr_map[ReadCmd.status_files].out_list
        }

        unmanaged_dirs = {
            Path(line)
            for line in cmd_to_cr_map[ReadCmd.unmanaged_dirs].out_list
            if not path_funcs.is_ignored_dir(Path(line))
        }
        unmanaged_files = {
            Path(line)
            for line in cmd_to_cr_map[ReadCmd.unmanaged_files].out_list
            if not path_funcs.is_ignored_dir(Path(line))
        }

        parsed_counts: dict[ReadCmd, int] = {
            ReadCmd.managed_dirs: len(managed_dirs),
            ReadCmd.managed_files: len(managed_files),
            ReadCmd.status_dirs: len(status_dirs),
            ReadCmd.status_files: len(status_files),
            ReadCmd.unmanaged_dirs: len(unmanaged_dirs),
            ReadCmd.unmanaged_files: len(unmanaged_files),
        }
        lines: list[str] = []
        for cmd, count in parsed_counts.items():
            lines.append(f"{cmd.pretty_cmd} (parsed {count}) paths")
        self.logs_tab.log_lines = lines

        new_tree_paths = ChezmoiTreePaths(
            _dest_dir=store.cfg.dest_dir,
            _man_dirs=dict(zip(managed_dirs, source_dirs, strict=True)),
            _man_files=dict(zip(managed_files, source_files, strict=True)),
            _status_dirs=status_dirs,
            _status_files=status_files,
            _un_man_dirs=unmanaged_dirs,
            _un_man_files=unmanaged_files,
        )
        await store.store_new_tree_paths(self, new_tree_paths)
        await store.init_cached_commands(self)

    @work(description="app startup worker")
    async def _run_startup_worker(self) -> None:
        start_time = time.perf_counter()
        await self.push_screen(self.splash_screen)

        for cmd in (ReadCmd.git_dir, WriteCmd.init, ReadCmd.dump_config):
            cmd_result = await self.run_chezmoi_cmd(cmd, verb_arg=None)
            self.pre_mount_results.append(cmd_result)
        await store.decode_and_store_config(self.pre_mount_results[-1].std_out)
        await self.splash_screen.write_log_msg(
            prefix_suffix=(ReadCmd.dump_config.pretty_cmd, LogStr.decoded)
        )

        tabbed_content = self.query_exactly_one(TabbedContent)

        await tabbed_content.add_pane(
            InitTab(id=BtnLabel.init.pane_id, title=BtnLabel.init)
        )
        await tabbed_content.add_pane(
            LogsTab(id=BtnLabel.logs.pane_id, title=BtnLabel.logs)
        )
        await tabbed_content.add_pane(
            ConfigTab(id=BtnLabel.config.pane_id, title=BtnLabel.config)
        )
        await tabbed_content.add_pane(
            DebugTab(id=BtnLabel.debug.pane_id, title=BtnLabel.debug)
        )

        self.logs_tab = self.query_exactly_one(LogsTab)
        self.debug_log = self.query_exactly_one(DebugLog)
        self.init_phase = False
        await self.run_managed_commands()
        await self._run_splash_commands()

        for cr in self.pre_mount_results:
            self.logs_tab.cmd_result = cr

        await tabbed_content.add_pane(
            OperateTab(id=BtnLabel.operate.pane_id, title=BtnLabel.operate),
            before=BtnLabel.init.pane_id,
        )
        self.current_node = store.cm_paths.dest_dir_node_data
        self.operate_tab = self.query_exactly_one(OperateTab)
        tabbed_content.active = BtnLabel.operate.pane_id
        self.operate_tab.show_dest_dir()
        await tabbed_content.add_pane(InteractiveTab(), after=BtnLabel.operate.pane_id)
        elapsed = time.perf_counter() - start_time
        self.logs_tab.log_lines = [f"Startup completed in {elapsed:.3f}s"]
        await self.splash_screen.dismiss_after_fade_loop()

    async def run_chezmoi_cmd(
        self, cmd_enum: ReadCmd | WriteCmd, *, verb_arg: str | None = None
    ) -> CommandResult:
        chezmoi_args = (*cmd_enum.value, verb_arg) if verb_arg else (*cmd_enum.value,)
        worker = self.run_worker(
            get_process_cmd_result(chezmoi_args, cmd_enum=cmd_enum, verb_arg=verb_arg),
            name=cmd_enum.name,
            exit_on_error=False,
        )
        await self.workers.wait_for_complete([worker])
        if worker.error is not None:
            raise worker.error
        assert worker.result is not None
        await self._log_cmd_result(worker.result)
        return worker.result

    def run_chezmoi_interactive(
        self,
        cmd_enum: WriteCmd,
        verb_arg: Path | list[str] | None,
        prompt_handler: Callable[[str, list[str], str], Awaitable[str]],
        output_handler: Callable[[str], Awaitable[None]],
    ) -> Worker[CommandResult]:
        if cmd_enum in (WriteCmd.add, WriteCmd.destroy, WriteCmd.forget) and (
            verb_arg is None or verb_arg == store.cfg.dest_dir
        ):
            raise ValueError(f"{cmd_enum.pretty_cmd} cannot run on the dest dir.")
        if isinstance(verb_arg, list):
            chezmoi_args = (*cmd_enum.value, *verb_arg)
        elif verb_arg is None or verb_arg == store.cfg.dest_dir:
            chezmoi_args = (*cmd_enum.value,)
        else:
            chezmoi_args = (*cmd_enum.value, str(verb_arg))
        return self.run_worker(
            create_interactive_process(
                chezmoi_args,
                prompt_handler,
                output_handler,
                cmd_enum=cmd_enum,
                verb_arg="",
            ),
            name=f"interactive_{cmd_enum.name}",
            exit_on_error=False,
        )

    async def collect_chezmoi_paths_in_scope(
        self, path: Path, dry_dict: DryDefaultsDict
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
                            f" and {store.cfg.source_dir_str}"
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
            if worker.error is not None:
                raise worker.error
            assert worker.result is not None
            self.logs_tab.cmd_result = worker.result
            if worker.result.out_list:
                return "\n".join(f"{Chars.bullet} {item}" for item in paths)
            return ""

        scope_workers: dict[BtnLabel, Worker[str]] = {
            btn: self.run_worker(
                collect_command(btn), name=f"scope_{btn.name}", exit_on_error=False
            )
            for btn in needs_update
        }
        await self.workers.wait_for_complete(list(scope_workers.values()))
        for btn, worker in scope_workers.items():
            if worker.error is not None:
                raise worker.error
            dry_dict[btn] = worker.result
        return {k: v for k, v in dry_dict.items() if v is not None}

    ############################
    # Message Handling Methods #
    ############################

    @on(Button.Pressed)
    async def handle_operate_button(self, event: Button.Pressed) -> None:
        if event.button.label not in BtnLabel.op_chezmoi():
            return
        event.stop()
        self.notify(f"handle btn {event.button.label} in {self}")
        btn_label = BtnLabel(str(event.button.label))
        dry_run_data = await store.cached.get_dry_results(self.current_node)
        # update interactive tab first
        interactive_tab = self.query_exactly_one(InteractiveTab)
        interactive_tab.prepare_tab(
            op_btn_label=btn_label,
            node_data=self.current_node,
            paths_in_scope=dry_run_data[btn_label],
        )
        self.query_exactly_one(TabbedContent).active = BtnLabel.interactive.pane_id

    ##################
    # Action Methods #
    ##################

    def _update_binding_description(
        self, binding_action: BindingAction, new_description: str
    ) -> None:
        if isinstance(self.screen, (SplashScreen, InteractiveTab)):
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
        if isinstance(self.screen, (SplashScreen, InteractiveTab)):
            return
        active_pane = self.query_exactly_one(TabbedContent).active_pane
        if active_pane is None:
            return
        left_side: FlatBtnGroup | Vertical | None = None
        right_side: RightSideVertical | None = None
        operation_buttons = None

        main_tabs = self.query_exactly_one(Tabs)
        main_tabs.display = not main_tabs.display

        if isinstance(active_pane, OperateTab):
            left_side = self.query_exactly_one(LeftSideVertical)
            right_side = self.query_exactly_one(RightSideVertical)
            operation_buttons = active_pane.query_exactly_one(OperateBtnGroup)
        elif isinstance(active_pane, ConfigTab):
            left_side = active_pane.query_exactly_one(FlatBtnGroup)
        elif isinstance(active_pane, DebugTab):
            left_side = active_pane.query_exactly_one(FlatBtnGroup)
            operation_buttons = active_pane.query_exactly_one(OperateBtnGroup)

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
        if isinstance(self.screen, (SplashScreen, InteractiveTab)):
            return
        active_tab = self.query_exactly_one(TabbedContent).active
        if active_tab != BtnLabel.operate.pane_id:
            return
        right_side = self.query_exactly_one(RightSideVertical)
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
        if isinstance(self.screen, (SplashScreen, InteractiveTab)):
            return
        active_tab = self.query_exactly_one(TabbedContent).active
        if active_tab != BtnLabel.operate.pane_id:
            return
        left_side = self.query_exactly_one(LeftSideVertical)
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
        self.refresh_bindings()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool:
        _ = parameters
        if isinstance(self.screen, (SplashScreen, InteractiveTab)):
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
