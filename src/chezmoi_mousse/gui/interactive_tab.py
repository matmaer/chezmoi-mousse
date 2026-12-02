from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from textual import on, work
from textual.containers import (
    Grid,
    Horizontal,
    HorizontalGroup,
    ItemGrid,
    ScrollableContainer,
    VerticalGroup,
)
from textual.reactive import reactive
from textual.widgets import Button, Checkbox, Collapsible, Static, TabPane

from chezmoi_mousse import store
from chezmoi_mousse.gui.common.actionables import NavBtnHorizontal, SelectedPathsMsg
from chezmoi_mousse.gui.common.widgets import (
    CmdResultCollapsible,
    EmptyHatch,
    TruthItem,
)
from chezmoi_mousse.str_enums import (
    AssertStr,
    BtnLabel,
    ColorVar,
    LabelStr,
    LogStr,
    Settings,
    Tcss,
    TreeName,
)

if TYPE_CHECKING:
    from pathlib import Path

    from textual import getters
    from textual.app import ComposeResult
    from textual.widget import Widget

    from chezmoi_mousse.data_types import CommandResult, InteractiveData, NodeData
    from chezmoi_mousse.gui.textual_app import ChezmoiGui

__all__ = ["InteractiveTab"]


@dataclass
class _CheckboxGroup:
    select_all: Checkbox
    items: dict[str, Checkbox] = field(default_factory=dict[str, Checkbox])

    def all_checkboxes(self) -> list[Checkbox]:
        return [self.select_all, *self.items.values()]

    def set_all(self, checked: bool) -> None:
        for cb in self.items.values():
            cb.value = checked

    def selected(self) -> list[str]:
        return [name for name, cb in self.items.items() if cb.value]


class OpHistory(ScrollableContainer):
    add_widget: reactive[list[CommandResult]] = reactive([], init=False)
    collapsible_title: str = f"[${ColorVar.text_success}]{'Operation History'}[/]"

    def compose(self) -> ComposeResult:
        yield EmptyHatch(LabelStr.no_cmd_history)

    def on_mount(self) -> None: ...

    def watch_add_widget(self, add_widget: Widget) -> None:
        self.call_after_refresh(self.mount, add_widget)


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


class CmGitConfig(VerticalGroup):
    def __init__(self) -> None:
        super().__init__()
        self.cfg_labels = [
            LabelStr.auto_add,
            LabelStr.auto_commit,
            LabelStr.auto_push,
            LabelStr.git_lfs,
        ]
        self.collapsible_title = f"[${ColorVar.text_success}]{'Chezmoi git config'}[/]"

    def compose(self) -> ComposeResult:
        with (
            Collapsible(title=self.collapsible_title, collapsed=False),
            ItemGrid(min_column_width=len(LabelStr.auto_commit) + 8, regular=True),
        ):
            for label_enum in self.cfg_labels:
                yield TruthItem(label_enum)

    def on_mount(self) -> None:
        for label_str, value in store.init_data.get_git_cfg_dict(
            self.cfg_labels
        ).items():
            self.query_one(label_str.q, TruthItem).value = value


class PathsInScope(VerticalGroup):
    data: reactive[InteractiveData | None] = reactive(None)

    def compose(self) -> ComposeResult:
        yield Collapsible(
            Static(LabelStr.not_set, classes=Tcss.surface),
            title=f"[${ColorVar.text_success}]{'Paths in Scope'}[/]",
            collapsed=False,
        )

    def watch_data(self, data: InteractiveData | None) -> None:
        if data is None or data.path_scope is None:
            self.display = False
            return
        static = self.query_one(Tcss.surface.q, Static)
        static.update(data.path_scope)
        self.display = True


class InitContext(VerticalGroup):
    data: reactive[InteractiveData | None] = reactive(None)

    def compose(self) -> ComposeResult:
        yield Collapsible(
            Static(LabelStr.not_set, classes=Tcss.surface),
            title=f"[${ColorVar.text_success}]{'Init Context'}[/]",
            collapsed=False,
        )

    def watch_data(self, data: InteractiveData | None) -> None:
        if (
            data is None
            or data.btn_label is not BtnLabel.cm_init
            or data.path_scope is None
        ):
            self.display = False
            return
        init_info = data.init_arg if data.init_arg is not None else "no init argument"
        self.query_one(Tcss.surface.q, Static).update(init_info)
        self.display = True


class CmDiff(Collapsible):
    def __init__(self, node_data: NodeData, reverse: bool) -> None:
        self.nd = node_data
        self.reverse = reverse
        title = self._pretty_title(node_data)
        super().__init__(title=title, collapsed=False)

    def on_mount(self) -> None:
        self.collapsible = self.query_exactly_one(Collapsible)

    def _pretty_title(self, nd: NodeData) -> str:
        suffix = "" if nd.dir_data.dest_dir else f": {(nd.path)}"
        return f"[${ColorVar.text_success}]{'Chezmoi diff'}{suffix}[/]".rstrip()


class SelectPaths(VerticalGroup):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    data: reactive[InteractiveData | None] = reactive(None, init=False)
    dirs_group: _CheckboxGroup | None = None
    files_group: _CheckboxGroup | None = None

    def __init__(self) -> None:
        self.dir_path: Path | None = None
        super().__init__()

    def compose(self) -> ComposeResult:
        yield Collapsible(
            Static(LabelStr.not_set),
            title=f"[${ColorVar.text_success}]{LabelStr.select_add_paths}[/]",
            collapsed=False,
        )

    def on_mount(self) -> None:
        self.collapsible = self.query_exactly_one(Collapsible)

    def _build_groups(self, data: InteractiveData) -> list[Checkbox]:
        self.dirs_group = None
        self.files_group = None
        widgets: list[Checkbox] = []

        if data.node_data is None:
            return widgets

        if data.tree_name is TreeName.extended:
            dir_children = data.node_data.dir_data.extended_dir_children
            file_children = data.node_data.dir_data.extended_file_children
        else:
            dir_children = data.node_data.dir_data.filtered_dir_children
            file_children = data.node_data.dir_data.filtered_file_children

        dir_strings = sorted(str(path) for path in dir_children)
        file_strings = sorted(str(path) for path in file_children)

        if dir_strings:
            self.dirs_group = _CheckboxGroup(
                select_all=Checkbox(
                    LabelStr.select_all_dirs, classes=Tcss.select_all_checkbox
                ),
                items={name: Checkbox(name) for name in dir_strings},
            )
            widgets.extend(self.dirs_group.all_checkboxes())

        if file_strings:
            self.files_group = _CheckboxGroup(
                select_all=Checkbox(
                    LabelStr.select_all_files, classes=Tcss.select_all_checkbox
                ),
                items={name: Checkbox(name) for name in file_strings},
            )
            widgets.extend(self.files_group.all_checkboxes())

        return widgets

    def _emit_selected_paths(self) -> None:
        selected: list[str] = []
        for group in (self.dirs_group, self.files_group):
            if group is not None:
                selected.extend(group.selected())
        self.post_message(SelectedPathsMsg(selected))
        self.notify(f"Selected ({len(selected)}): {selected}")

        self.post_message(SelectedPathsMsg(selected))

    @on(Checkbox.Changed)
    def handle_new_checkbox_selection(self, event: Checkbox.Changed) -> None:
        event.stop()
        for group in (self.dirs_group, self.files_group):
            if group is None:
                continue
            if event.checkbox is group.select_all:
                group.set_all(event.value)
                break
            if not event.value and event.checkbox in group.items.values():
                if group.select_all.value:
                    group.select_all.value = False
                break
        self.app.call_after_refresh(self._emit_selected_paths)

    def watch_data(self, data: InteractiveData | None) -> None:
        if (
            data is None
            or data.btn_label is not BtnLabel.chezmoi_add
            or data.node_data is None
            or data.node_data.file_path
        ):
            self.dirs_group = None
            self.files_group = None
            self.display = False
            return

        checkboxes = self._build_groups(data)
        self.collapsible.remove_children()
        if checkboxes:
            self.collapsible.mount(*checkboxes)
        self.dir_path = data.node_data.path
        self.display = True
        self.app.call_after_refresh(self._emit_selected_paths)


class ReadyToRun(VerticalGroup):
    data: reactive[InteractiveData | None] = reactive(None)

    def compose(self) -> ComposeResult:
        yield PathsInScope()
        yield InitContext()
        yield SelectPaths()
        yield Button(LabelStr.not_set, classes=Tcss.operate_btn)

    def on_mount(self) -> None:
        self.init_context = self.query_exactly_one(InitContext)
        self.paths_in_scope = self.query_exactly_one(PathsInScope)
        self.select_paths = self.query_exactly_one(SelectPaths)

    def watch_data(self, data: InteractiveData | None) -> None:

        if data is None:
            self.display = False
            return
        self.notify(f"paths in scope\n{data.path_scope}")
        self.display = False
        self._update_ready_to_run(self.data)

    @work(exclusive=True, description="update ReadyToRun data")
    async def _update_ready_to_run(self, data: InteractiveData | None) -> None:
        if data is None:
            return
        if data.node_data is not None and data.btn_label in BtnLabel.op_chezmoi():
            if data.btn_label is BtnLabel.chezmoi_add and data.node_data.dir_path:
                self.select_paths.data = data
                self.select_paths.display = True
            else:
                self.select_paths.display = False
            self.paths_in_scope.data = data
            self.paths_in_scope.display = True
        elif data.btn_label is BtnLabel.cm_init:
            self.init_context.data = data
            self.init_context.display = True
        else:
            return

        op_btn = self.query_one(Tcss.operate_btn.q, Button)
        pretty_cmd = data.btn_label.write_cmd.long_pretty_cmd
        op_btn.label = f"{pretty_cmd} {data.verb_arg}".rstrip()
        op_btn.display = True

        if not (self.paths_in_scope.display or self.init_context.display):
            return
        op_btn = self.query_one(Tcss.operate_btn.q, Button)
        pretty_cmd = data.btn_label.write_cmd.long_pretty_cmd
        op_btn.label = f"{pretty_cmd} {data.verb_arg}".rstrip()
        op_btn.display = True
        self.display = True


class GoToOtherTab(HorizontalGroup):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    data: reactive[InteractiveData | None] = reactive(None, init=False)

    def compose(self) -> ComposeResult:
        yield Static(LabelStr.select_operation, markup=False, classes=Tcss.green_label)
        yield NavBtnHorizontal(labels=(BtnLabel.go_to_operate, BtnLabel.go_to_init))


class InteractiveTab(TabPane):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    data: reactive[InteractiveData | None] = reactive(None, init=False)

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Button(BtnLabel.run_command, classes=Tcss.border_button)
            yield Button(BtnLabel.history, classes=Tcss.border_button)
        yield CmGitConfig()
        yield OpHistory()
        yield ReadyToRun()
        yield PromptBtnGroup()
        yield GoToOtherTab()

    def on_mount(self) -> None:
        border_buttons = [
            b for b in self.query(Button).results() if b.has_class(Tcss.border_button)
        ]
        border_buttons[0].border_title = BtnLabel.run_command
        border_buttons[1].border_title = BtnLabel.history
        self.notify(f"Found {len(border_buttons)} border buttons")
        self.prompt_future: asyncio.Future[str] | None = None
        for widget in self.children:
            if isinstance(widget, (ReadyToRun, PromptBtnGroup)):
                widget.display = False
        self.goto_other_tab = self.query_exactly_one(GoToOtherTab)
        self.operate_btn = self.query_one(Tcss.operate_btn.q, Button)
        self.nav_btn_horizontal = self.query_exactly_one(NavBtnHorizontal)
        self.ready_to_run = self.query_exactly_one(ReadyToRun)
        self.process_busy: bool = False
        self.op_history = self.query_exactly_one(OpHistory)
        self.prompt_btn_group = self.query_exactly_one(PromptBtnGroup)
        self.prompt_buttons = self.prompt_btn_group.query(Button)
        self.green_label = self.query_one(Tcss.green_label.q, Static)
        self.loading_timer = self.set_interval(
            interval=Settings.busy_poll_interval.value,
            callback=self._check_busy,
            pause=True,
        )

    async def _check_busy(self) -> None:
        if not self.process_busy and self.prompt_btn_group.loading:
            await asyncio.sleep(Settings.loading_stop_delay.value)
        elif self.process_busy and not self.prompt_btn_group.loading:
            await asyncio.sleep(Settings.loading_start_delay.value)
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
            async with asyncio.timeout(Settings.prompt_timeout.value):
                return await self.prompt_future
        except TimeoutError:
            msg = f"No reply within {Settings.prompt_timeout.value} seconds, quitting."
            self.op_history.mount(Static(msg, classes=Tcss.slim_green_label))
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
                        Static(output_chunk, markup=False, classes=Tcss.surface),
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
        self.goto_other_tab.display = False
        self.prompt_btn_group.display = True
        self.ready_to_run.data = data
        if data.path_scope:
            self.nav_btn_horizontal.display = False
        else:
            self.nav_btn_horizontal.display = True

    def watch_data(self, data: InteractiveData | None) -> None:
        if data is None:
            return
        self.query_children().focus()
        self.update_widgets(data)
