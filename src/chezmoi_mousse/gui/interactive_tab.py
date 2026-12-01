from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from textual import on, work
from textual.containers import (
    Grid,
    Horizontal,
    ItemGrid,
    ScrollableContainer,
    VerticalGroup,
)
from textual.reactive import reactive
from textual.widgets import (
    Button,
    Checkbox,
    Collapsible,
    Static,
    TabbedContent,
    TabPane,
)

from chezmoi_mousse import path_funcs, store
from chezmoi_mousse.gui.common.actionables import NavBtnHorizontal, SelectedPathsMsg
from chezmoi_mousse.gui.common.widgets import CmdResultCollapsible, TruthItem
from chezmoi_mousse.str_enums import (
    AssertStr,
    BtnLabel,
    ColorVar,
    LabelStr,
    LogStr,
    Tcss,
)

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from textual import getters
    from textual.app import ComposeResult

    from chezmoi_mousse.data_types import (
        CommandResult,
        InteractiveData,
        IterDirResult,
        NodeData,
    )
    from chezmoi_mousse.gui.textual_app import ChezmoiGui

__all__ = ["GitConfigGrid", "InteractiveTab"]

PROMPT_TIMEOUT = 120  # timeout to revert to quit if a prompt is forgotten
BUSY_POLL_INTERVAL = 0.05  # interval to check for toggling the loading reactive
LOADING_START_DELAY = 0.15  # delay before loading indicator starts showing
LOADING_STOP_DELAY = 0.3  # delay before loading indicator stops showing


class OpHistory(ScrollableContainer): ...


class PromptBtnGroup(Grid):
    choices: reactive[list[str] | None] = reactive(None, init=False)

    def on_mount(self) -> None:
        self.display = False

    def on_choices(self, choices: list[str]) -> None:
        self.remove_children()
        buttons: list[Button] = []
        for choice in choices:
            buttons.append(Button(choice, classes=Tcss.prompt_btn))
        self.mount_all(buttons)
        self.notify(f"not yet implemented {choices}")


class GitConfigGrid(ItemGrid):
    def __init__(self) -> None:
        super().__init__(min_column_width=len(LabelStr.auto_commit) + 8, regular=True)
        self.cfg_labels = [
            LabelStr.auto_add,
            LabelStr.auto_commit,
            LabelStr.auto_push,
            LabelStr.git_lfs,
        ]

    def compose(self) -> ComposeResult:
        for label_enum in self.cfg_labels:
            yield TruthItem(label_enum)

    def on_mount(self) -> None:
        for label_str, value in store.init_data.get_git_cfg_dict(
            self.cfg_labels
        ).items():
            self.query_one(label_str.q, TruthItem).value = value


class CmGitConfig(VerticalGroup):
    def compose(self) -> ComposeResult:
        yield Collapsible(
            GitConfigGrid(),
            title=f"[${ColorVar.text_success}]{'Chezmoi git config'}[/]",
        )


class PathsInScope(VerticalGroup):
    data: reactive[InteractiveData | None] = reactive(None)

    def compose(self) -> ComposeResult:
        yield Collapsible(
            Static(LabelStr.not_set, classes=Tcss.cmd_output),
            title=f"[${ColorVar.text_success}]{'Paths in Scope'}[/]",
            collapsed=False,
        )

    def watch_data(self, data: InteractiveData | None) -> None:
        if data is None or data.path_scope is None:
            self.display = False
            return
        static = self.query_one(Tcss.cmd_output.q, Static)
        static.update(data.path_scope)
        self.display = True


class InitContext(VerticalGroup):
    data: reactive[InteractiveData | None] = reactive(None)

    def compose(self) -> ComposeResult:
        yield Collapsible(
            Static(LabelStr.not_set, classes=Tcss.cmd_output),
            title=f"[${ColorVar.text_success}]{'Init Context'}[/]",
            collapsed=False,
        )

    def watch_init_context(self, data: InteractiveData | None) -> None:
        if (
            data is None
            or data.btn_label is not BtnLabel.cm_init
            or data.path_scope is None
        ):
            self.display = False
            return
        init_info = data.init_arg if data.init_arg is not None else "no init argument"
        self.query_one(Tcss.cmd_output.q, Static).update(init_info)
        self.display = True


class CmDiff(Collapsible):
    def __init__(self, node_data: NodeData, reverse: bool) -> None:
        self.nd = node_data
        self.reverse = reverse
        title = self.pretty_title(node_data)
        super().__init__(title=title, collapsed=False)

    def on_mount(self) -> None:
        self.collapsible = self.query_exactly_one(Collapsible)

    def pretty_title(self, nd: NodeData) -> str:
        suffix = "" if nd.dir_data.dest_dir else f": {(nd.path)}"
        return f"[${ColorVar.text_success}]{'Chezmoi diff'}{suffix}[/]".rstrip()


class SelectPaths(VerticalGroup):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    data: reactive[InteractiveData | None] = reactive(None, init=False)

    def __init__(self) -> None:
        self.dir_path: Path | None = None
        super().__init__()

    def compose(self) -> ComposeResult:
        yield Collapsible(
            *self._collapsible_contents(),
            title=f"[${ColorVar.text_success}]{LabelStr.select_add_paths}[/]",
            collapsed=False,
        )

    def on_mount(self) -> None:
        self._checkbox_paths: dict[Checkbox, Path] = {}
        self._select_all_sections: dict[Checkbox, list[Checkbox]] = {}

    def _get_selected_paths(self) -> list[Path]:
        if self.data is None or self.data.node_data is None:
            return []
        return path_funcs.sort_paths(
            path for checkbox, path in self._checkbox_paths.items() if checkbox.value
        )

    def _create_select_section(
        self, select_all_label: str, paths: Iterable[Path]
    ) -> list[Checkbox]:
        select_all = Checkbox(select_all_label, classes=Tcss.select_all)
        path_checkboxes: list[Checkbox] = [Checkbox(str(path)) for path in paths]
        self._select_all_sections[select_all] = path_checkboxes
        return [select_all, *path_checkboxes]

    def _collapsible_contents(self) -> list[Checkbox]:
        if self.dir_path is None:
            return []
        dir_children: IterDirResult = path_funcs.get_un_man_children(self.dir_path)
        if dir_children.error:
            self.notify(f"dir children has error {dir_children.error}")
        check_box_list: list[Checkbox] = []
        if dir_children.dirs:
            check_box_list.extend(
                self._create_select_section(LabelStr.select_all_dirs, dir_children.dirs)
            )
        if dir_children.files:
            check_box_list.extend(
                self._create_select_section(
                    LabelStr.select_all_files, dir_children.files
                )
            )
        return check_box_list

    @on(Checkbox.Changed)
    def _update_selected(self, event: Checkbox.Changed) -> None:
        # if event.checkbox.name
        section = self._select_all_sections.get(event.checkbox)
        if section is None:
            return
        for checkbox in section:
            checkbox.value = event.value
        selected_paths: list[str] = [str(p) for p in self._get_selected_paths()]
        self.post_message(SelectedPathsMsg(selected_paths))

    def watch_data(self, data: InteractiveData | None) -> None:
        if (
            data is None
            or data.btn_label is not BtnLabel.chezmoi_add
            or data.node_data is None
            or data.node_data.file_path
        ):
            self.display = False
            return
        # reset
        self.dir_path = data.node_data.path
        self._checkbox_paths: dict[Checkbox, Path] = {}
        self._select_all_sections: dict[Checkbox, list[Checkbox]] = {}
        self.display = True
        self.refresh()


class ReadyToRun(Horizontal):
    data: reactive[InteractiveData | None] = reactive(None)

    def compose(self) -> ComposeResult:
        yield PathsInScope()
        if (
            self.data is not None
            and self.data.node_data is not None
            and self.data.node_data.dir_path
        ):
            yield InitContext()
        yield SelectPaths()
        yield Static(LabelStr.run_chezmoi_interactive, classes=Tcss.green_label)
        yield Button(LabelStr.not_set, classes=Tcss.operate_btn)

    def watch_data(self, data: InteractiveData | None) -> None:
        if data is None:
            self.display = False
            return
        self.update_ready_to_run(self.data)

    @work(exclusive=True, description="update ready to run data")
    async def update_ready_to_run(self, data: InteractiveData) -> None:
        self.green_label = self.query_one(Tcss.green_label.q, Static)
        paths_in_scope = self.query_exactly_one(PathsInScope)
        paths_in_scope.data = data
        init_context = self.query_exactly_one(InitContext)
        init_context.data = data
        op_btn = self.query_one(Tcss.operate_btn.q, Button)
        pretty_cmd = data.btn_label.write_cmd.long_pretty_cmd
        op_btn.label = f"{pretty_cmd} {data.verb_arg}".rstrip()
        op_btn.display = True
        if paths_in_scope.display or init_context.display:
            self.green_label.update(LabelStr.ready_to_run)
            op_btn = self.query_one(Tcss.operate_btn.q, Button)
            pretty_cmd = data.btn_label.write_cmd.long_pretty_cmd
            op_btn.label = f"{pretty_cmd} {data.verb_arg}".rstrip()
            op_btn.display = True


class InteractiveTab(TabPane):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    data: reactive[InteractiveData | None] = reactive(None, init=False)

    def compose(self) -> ComposeResult:
        yield Static(LabelStr.run_chezmoi_interactive, classes=Tcss.main_label)
        yield CmGitConfig()
        yield OpHistory()
        yield Static(LabelStr.select_operation, markup=False, classes=Tcss.green_label)
        yield ReadyToRun()
        yield PromptBtnGroup()
        yield NavBtnHorizontal(labels=(BtnLabel.go_to_operate, BtnLabel.go_to_init))

    def on_mount(self) -> None:
        self.prompt_future: asyncio.Future[str] | None = None
        for widget in self.children:
            if isinstance(widget, (OpHistory, ReadyToRun, PromptBtnGroup)):
                widget.display = False

        self.operate_btn = self.query_one(Tcss.operate_btn.q, Button)
        self.operate_btn.display = False

        self.process_busy: bool = False
        self.op_history = self.query_exactly_one(OpHistory)
        self.op_history.display = False
        self.prompt_btn_group = self.query_exactly_one(PromptBtnGroup)
        self.prompt_buttons = self.prompt_btn_group.query(Button)
        self.green_label = self.query_one(Tcss.green_label.q, Static)
        self.loading_timer = self.set_interval(
            interval=BUSY_POLL_INTERVAL, callback=self._check_busy, pause=True
        )

    def _reset_for_new_operation(self) -> None:
        self.process_busy: bool = False
        self.prompt_future: asyncio.Future[str] | None = None
        tc = self.app.query_exactly_one(TabbedContent)
        for tab_pane in tc.query(TabPane).results():
            if tab_pane.id != self.id:
                self.notify("Have to update")

    async def _check_busy(self) -> None:
        if not self.process_busy and self.prompt_btn_group.loading:
            await asyncio.sleep(LOADING_STOP_DELAY)
        elif self.process_busy and not self.prompt_btn_group.loading:
            await asyncio.sleep(LOADING_START_DELAY)
        self.prompt_btn_group.loading = self.process_busy

    def _handle_cmd_result(self, result: CommandResult) -> None:
        container = self.query_exactly_one(ScrollableContainer)
        container.mount(CmdResultCollapsible(cr=result))
        self.app.logs_tab.cmd_result = result
        self.green_label.update(
            LogStr.proces_completed
            if result.returncode == 0
            else f"Process exit, returncode {result.returncode})."
        )
        self.app.operate_tab.refresh_trees()

    async def _await_user_choice(self, options: list[str]) -> str:
        self.process_busy = False
        offered = set(options)
        for button in self.prompt_buttons:
            button.display = str(button.label) in offered
            button.disabled = False

        self.prompt_future = asyncio.get_running_loop().create_future()
        try:
            async with asyncio.timeout(PROMPT_TIMEOUT):
                return await self.prompt_future
        except TimeoutError:
            self.op_history.mount(
                Static(
                    f"No reply within {PROMPT_TIMEOUT} seconds, quitting.",
                    classes=Tcss.slim_green_label,
                )
            )
            return "quit"
        finally:
            self.prompt_future = None
            self.process_busy = True
            # chezmoi is busy again, nothing can be answered until the next prompt
            for button in self.prompt_buttons:
                button.disabled = True

    @work(description="run chezmoi interactive")
    async def _run_interactive(self, verb_arg: str | list[str]) -> None:
        assert self.data is not None, AssertStr.unexpected_none
        last_diff_collapsible: CmDiff | None = None
        last_diff_question: str | None = None

        async def handle_output(output_chunk: str) -> None:
            if output_chunk:
                self.op_history.mount(
                    Collapsible(
                        Static(output_chunk, markup=False, classes=Tcss.cmd_output),
                        title="Chezmoi output",
                        collapsed=False,
                        classes=Tcss.op_modal_collapsible,
                    )
                )

        async def handle_prompt(
            prompt_question: str, options: list[str], output_before_prompt: str
        ) -> str:
            nonlocal last_diff_collapsible, last_diff_question

            if last_diff_question is not None:
                last_diff_collapsible = self.op_history.query(CmDiff).last()
            else:
                await handle_output(output_before_prompt)

            self.green_label.update(f"{prompt_question} ({'/'.join(options)})?")
            response = await self._await_user_choice(options)
            # Pressing diff again for the same prompt toggles the existing diff
            while (
                response == "diff"
                and last_diff_collapsible is not None
                and prompt_question == last_diff_collapsible.title
            ):
                collapsible = last_diff_collapsible.query_exactly_one(Collapsible)
                collapsible.collapsed = not collapsible.collapsed
                if not collapsible.collapsed:
                    last_diff_collapsible.scroll_visible()
                response = await self._await_user_choice(options)

            self.op_history.mount(Static(f"{prompt_question}: answer {response}"))
            last_diff_question = prompt_question if response == "diff" else None
            return response

        self.process_busy = True
        try:
            worker = self.app.run_chezmoi_interactive(
                self.data.btn_label.write_cmd, verb_arg, handle_prompt, handle_output
            )
            await self.app.workers.wait_for_complete([worker])
            if worker.error is not None:
                raise worker.error
            assert worker.result is not None, AssertStr.unexpected_none
            self._handle_cmd_result(worker.result)
        finally:
            self.process_busy = False

    @on(Button.Pressed)
    def handle_prompt_btn_pressed(self, event: Button.Pressed) -> None:
        prompt_btn_group = self.query_exactly_one(PromptBtnGroup)
        current_prompt_buttons: list[Button] = [
            b for b in prompt_btn_group.children if isinstance(b, Button)
        ]
        if event.button not in current_prompt_buttons:
            self.notify(f"not a prompt button {event.button.label}")
        else:
            event.stop()
            self.notify(f"not yet implemented {event.button.label}")

    @work(exclusive=True, description="update ready to run data")
    async def update_widgets(self, data: InteractiveData) -> None:
        ready_to_run = self.query_exactly_one(ReadyToRun)
        ready_to_run.data = data

    def watch_data(self, data: InteractiveData | None) -> None:
        if data is None:
            return
        self.query_children().focus()
        self.update_widgets(data)
