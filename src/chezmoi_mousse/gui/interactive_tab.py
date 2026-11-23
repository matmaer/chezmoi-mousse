from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from textual import on, work
from textual.containers import ScrollableContainer, VerticalGroup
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
from chezmoi_mousse.gui.common import widget_factory
from chezmoi_mousse.gui.common.actionables import FlatBtnHorizontal, PromptBtnGroup
from chezmoi_mousse.str_enums import (
    AssertStr,
    BtnLabel,
    ChezmoiPrompts,
    ColorVar,
    LabelStr,
    Tcss,
)

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from textual import getters
    from textual.app import ComposeResult
    from textual.widget import Widget

    from chezmoi_mousse.data_types import (
        CommandResult,
        DiffData,
        InteractiveData,
        IterDirResult,
    )
    from chezmoi_mousse.gui.textual_app import ChezmoiGui

__all__ = ["InteractiveTab"]

PROMPT_TIMEOUT = 120  # timeout to revert to quit if a modal is forgotten
BUSY_POLL_INTERVAL = 0.05  # quick interval to check for toggling the loading reactive
LOADING_START_DELAY = 0.15  # delay when the loading indicator should start showing
LOADING_STOP_DELAY = 0.3  # delay when the loading indicator should stop showing


class TabHeader(VerticalGroup):
    def __init__(self) -> None:
        super().__init__()

    def compose(self) -> ComposeResult:
        yield MainSectionLabel(LabelStr.select_operation, classes=Tcss.main_label)
        yield Collapsible(
            *self.cm_config_children(),
            title=f"[${ColorVar.text_success}]{'Chezmoi git config'}[/]",
            collapsed=False,
        )

    def cm_config_children(self) -> Iterable[Widget]:
        cfg_items = {
            "autoadd": store.init_data.auto_add,
            "autocommit": store.init_data.auto_commit,
            "autopush": store.init_data.auto_push,
        }
        return (
            widget_factory.truth_widget(label, truth)
            for label, truth in cfg_items.items()
        )

    def on_mount(self) -> None:
        self.main_label = self.query_exactly_one(MainSectionLabel)


class PathsInScope(Collapsible):
    path_scope: reactive[str | None] = reactive(None, init=False)

    def __init__(self) -> None:
        super().__init__(title=f"[${ColorVar.text_success}]{'Paths in scope'}[/]")

    def compose(self) -> ComposeResult:
        if self.path_scope is not None:
            yield Static(self.path_scope, markup=False, classes=Tcss.cmd_output)

    def watch_path_scope(self) -> None:
        self.refresh()


class CmDiff(Collapsible):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    diff_data: reactive[DiffData | None] = reactive(None)

    def __init__(self) -> None:
        self.diff_lines: list[Static] = []
        self.diff_title: str = ""
        super().__init__(collapsed=False, classes=Tcss.op_modal_collapsible)

    def compose(self) -> ComposeResult:
        yield from self.diff_lines

    @work(description="Update diff lines")
    async def update_diff_lines(self, diff_data: DiffData) -> None:
        self.diff_lines = await self.app.cached.get_git_diff(diff_data)
        self.refresh()

    def watch_diff_data(self, diff_data: DiffData | None) -> None:
        if diff_data is None or self.display is False:
            return
        suffix = f": {diff_data.path}" if diff_data.path is not None else ""
        self.title = f"[${ColorVar.text_success}]{'Chezmoi diff'}{suffix}[/]"
        self.update_diff_lines(diff_data)
        self.refresh()


class SelectPaths(VerticalGroup):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    def __init__(self, dir_path: Path) -> None:
        self.dir_path = dir_path
        self._checkbox_paths: dict[Checkbox, Path] = {}
        self._select_all_sections: dict[Checkbox, list[Checkbox]] = {}
        super().__init__()

    def compose(self) -> ComposeResult:
        yield Collapsible(
            *self._collapsible_contents(),
            title=f"[${ColorVar.text_success}]{'Select additional paths'}[/]",
            collapsed=False,
        )

    @property
    def selected_paths(self) -> list[Path]:
        return path_funcs.sort_paths(
            path for checkbox, path in self._checkbox_paths.items() if checkbox.value
        )

    def _path_checkbox(self, path: Path) -> Checkbox:
        checkbox = Checkbox(str(path))
        self._checkbox_paths[checkbox] = path
        return checkbox

    def _section(self, select_all_label: str, paths: Iterable[Path]) -> list[Checkbox]:
        select_all = Checkbox(select_all_label, classes=Tcss.select_all)
        path_checkboxes = [self._path_checkbox(path) for path in paths]
        self._select_all_sections[select_all] = path_checkboxes
        return [select_all, *path_checkboxes]

    def _collapsible_contents(self) -> list[Checkbox]:
        dir_children: IterDirResult = path_funcs.get_un_man_children(self.dir_path)
        if dir_children.error:
            self.notify(f"dir children has error {dir_children.error}")
        check_box_list: list[Checkbox] = []
        if dir_children.dirs:
            check_box_list.extend(
                self._section("Select all directories", dir_children.dirs)
            )
        if dir_children.files:
            check_box_list.extend(self._section("Select all files", dir_children.files))
        return check_box_list

    @on(Checkbox.Changed)
    def _apply_select_all(self, event: Checkbox.Changed) -> None:
        section = self._select_all_sections.get(event.checkbox)
        if section is None:
            return
        for checkbox in section:
            checkbox.value = event.value

    def watch_dir_path(self, dir_path: Path | None) -> None:
        if dir_path is None:
            return
        self._checkbox_paths = {}
        self._select_all_sections = {}
        self.refresh()


class PromptWidgets(VerticalGroup):
    def __init__(self) -> None:
        super().__init__()

    def compose(self) -> ComposeResult:
        yield Static(markup=False, classes=Tcss.slim_green_label)
        yield PromptBtnGroup(
            labels=(
                ChezmoiPrompts.diff.prompt_item,
                ChezmoiPrompts.yes.prompt_item,
                ChezmoiPrompts.no.prompt_item,
                ChezmoiPrompts.no_to_all.prompt_item,
                ChezmoiPrompts.edit.prompt_item,
                ChezmoiPrompts.all.prompt_item,
                ChezmoiPrompts.quit.prompt_item,
                BtnLabel.re_run,
            )
        )


class WidgetHistory(ScrollableContainer): ...


class MainSectionLabel(Static): ...


class InteractiveTab(TabPane):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    data: reactive[InteractiveData | None] = reactive(None, init=False)

    def compose(self) -> ComposeResult:
        yield TabHeader()
        yield WidgetHistory()
        yield PromptWidgets()
        yield FlatBtnHorizontal(labels=(BtnLabel.go_to_operate, BtnLabel.go_to_init))

    def on_mount(self) -> None:
        self.process_busy: bool = False
        for widget in self.query_children().results():
            if not isinstance(widget, (MainSectionLabel, FlatBtnHorizontal)):
                widget.display = False
        self.widget_history = self.query_exactly_one(WidgetHistory)
        self.interaction = self.query_exactly_one(ScrollableContainer)

        self.prompt_widgets = self.query_exactly_one(PromptWidgets)
        self.prompt_btn_group = self.prompt_widgets.query_exactly_one(PromptBtnGroup)
        self.prompt_buttons = self.prompt_btn_group.query(Button)

        self.cmd_label = self.query_one(Tcss.slim_green_label.q, Static)
        self.info_label = self.query_one(Tcss.main_label.q, Static)
        for button in self.prompt_buttons:
            if self.data is None:
                break
            if button.label in (BtnLabel.cancel, self.data.btn_label.run_label):
                button.display = True
        self.loading_timer = self.set_interval(
            interval=BUSY_POLL_INTERVAL, callback=self._check_busy
        )

    def _reset_for_new_operation(self) -> None:
        self.process_busy: bool = False
        self.prompt_future: asyncio.Future[str] | None = None
        tc = self.app.query_exactly_one(TabbedContent)
        for tab_pane in tc.query(TabPane).results():
            if tab_pane.id != self.id:
                self.notify("Have to update")

    def _watch_data(self, *, data: InteractiveData) -> None:
        self.prompt_btn_group.mount_button(data.btn_label)
        self.process_busy: bool = False
        self.path_scope = data.path_scope
        nd = data.node_data
        if data.btn_label == BtnLabel.chezmoi_add and nd is not None and nd.dir_path:
            self.interaction.mount(SelectPaths(nd.path))

    async def _check_busy(self) -> None:
        if not self.process_busy and self.prompt_btn_group.loading:
            await asyncio.sleep(LOADING_STOP_DELAY)
        elif self.process_busy and not self.prompt_btn_group.loading:
            await asyncio.sleep(LOADING_START_DELAY)
        self.prompt_btn_group.loading = self.process_busy

    def _collapse_all_collapsibles(self) -> None:
        for collapsible in self.query(Collapsible):
            collapsible.collapsed = True

    def _handle_cmd_result(self, result: CommandResult) -> None:
        container = self.query_exactly_one(ScrollableContainer)
        container.mount(widget_factory.cmd_result_collapsible(result))
        self.app.logs_tab.cmd_result = result
        self.info_label.update(
            "Process completed."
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
            self.interaction.mount(
                Static(
                    f"No reply within {PROMPT_TIMEOUT} seconds, quitting.",
                    classes=Tcss.slim_green_label,
                )
            )
            return ChezmoiPrompts.quit.reply
        finally:
            self.prompt_future = None
            self.process_busy = True
            # chezmoi is busy again, nothing can be answered until the next prompt
            for button in self.prompt_buttons:
                button.disabled = True

    @work(description="run chezmoi interactive")
    async def _run_interactive(self) -> None:
        assert self.data is not None, AssertStr.unexpected_none

        self._collapse_all_collapsibles()
        last_diff_collapsible: CmDiff | None = None
        last_diff_question: str | None = None

        async def handle_output(output_chunk: str) -> None:
            if output_chunk:
                self.interaction.mount(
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
                last_diff_collapsible = self.widget_history.query(CmDiff).last()
            else:
                await handle_output(output_before_prompt)

            self.info_label.update(f"{prompt_question} ({'/'.join(options)})?")
            response = await self._await_user_choice(options)
            # Pressing diff again for the same prompt toggles the existing diff
            while (
                response == ChezmoiPrompts.diff.reply
                and last_diff_collapsible is not None
                and prompt_question == last_diff_collapsible.diff_title
            ):
                collapsible = last_diff_collapsible.query_exactly_one(Collapsible)
                collapsible.collapsed = not collapsible.collapsed
                if not collapsible.collapsed:
                    last_diff_collapsible.scroll_visible()
                response = await self._await_user_choice(options)

            if response == ChezmoiPrompts.no.reply:
                self.interaction.mount(
                    widget_factory.truth_widget(prompt_question, False)
                )
            elif response == ChezmoiPrompts.yes.reply:
                self.interaction.mount(
                    widget_factory.truth_widget(prompt_question, True)
                )
            elif response == ChezmoiPrompts.quit.reply:
                self.interaction.mount(
                    Static(LabelStr.quit_op, classes=Tcss.slim_green_label)
                )

            last_diff_question = (
                prompt_question if response == ChezmoiPrompts.diff.reply else None
            )
            return response

        assert self.data.node_data
        all_paths: list[Path] = [self.data.node_data.path]
        for select_paths in self.query(SelectPaths):
            select_paths.disabled = True
            if selected := select_paths.selected_paths:
                all_paths = [*selected]
                all_paths.extend(selected)
        self.process_busy = True
        verb_arg: list[str] = [str(path) for path in all_paths]
        try:
            worker = self.app.run_chezmoi_interactive(
                self.data.btn_label.write_cmd, verb_arg, handle_prompt, handle_output
            )
            await self.app.workers.wait_for_complete([worker])
            if worker.error is not None:
                raise worker.error
            assert worker.result is not None, AssertStr.unexpected_none
            self._handle_cmd_result(worker.result)
            for button in self.prompt_buttons:
                button.display = button.label == BtnLabel.close
                button.disabled = False
        finally:
            self.process_busy = False

    def on_show(self) -> None:
        # assert self.data is not None
        if self.data is None:
            return
        for btn in self.prompt_buttons:
            if btn.display and btn.label == self.data.btn_label.run_label:
                btn.focus()
                break

    @on(Button.Pressed)
    def handle_prompt_btn_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        assert self.data is not None
        event_label = str(event.button.label)

        if event_label == self.data.btn_label.run_label:
            for button in self.prompt_buttons:
                button.display = False
            self._run_interactive()
        elif self.prompt_future is not None and not self.prompt_future.done():
            for prompt in ChezmoiPrompts:
                if prompt.prompt_item == event_label:
                    self.prompt_future.set_result(prompt.reply)
                    break

    def watch_data(self, data: InteractiveData | None) -> None: ...
