from __future__ import annotations

from typing import TYPE_CHECKING

from rich.markup import escape
from textual import work
from textual.containers import HorizontalGroup, ItemGrid, ScrollableContainer, Vertical
from textual.reactive import reactive
from textual.widgets import DataTable, Label, Static

from chezmoi_mousse.str_enums import ColorVar, LabelStr, ReadCmd, Tcss

if TYPE_CHECKING:
    from pathlib import Path

    from textual import getters
    from textual.app import ComposeResult

    from chezmoi_mousse.data_types import CommandResult, NodeData
    from chezmoi_mousse.gui.textual_app import ChezmoiGui


__all__ = ["ContentView", "DiffReverseView", "DiffView", "GitLogView", "PathView"]


class ContentView(Vertical):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    node_data: reactive[NodeData | None] = reactive(None, init=False)

    def compose(self) -> ComposeResult:
        yield Static(markup=False, classes=Tcss.slim_blue_label)
        yield ScrollableContainer(Static(markup=False))

    def on_mount(self) -> None:
        self.cmd_label = self.query_one(Tcss.slim_blue_label.q, Static)
        scrollable_container = self.query_exactly_one(ScrollableContainer)
        self.content_static = scrollable_container.query_exactly_one(Static)

    @work(description="update file contents in content view")
    async def _update_file_content(self, path: Path, *, exists: bool) -> None:
        content = await self.app.cached.get_file_content(path, exists=exists)
        self.content_static.update(content)
        if not exists:
            self.cmd_label.update(escape(f"{ReadCmd.cat.pretty_cmd} {path}"))
        else:
            self.cmd_label.update(LabelStr.read_file_output)

    def watch_node_data(self, node_data: NodeData) -> None:
        self._update_file_content(node_data.path, exists=node_data.exists)


class _DiffViewBase(Vertical):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    widgets: reactive[list[Static] | None] = reactive(None, init=False)

    def __init__(self, diff_cmd: ReadCmd) -> None:
        self.diff_cmd = diff_cmd
        super().__init__()

    def compose(self) -> ComposeResult:
        yield ScrollableContainer()

    def on_mount(self) -> None:
        self.scroll = self.query_exactly_one(ScrollableContainer)

    @work(description="remove/mount diff widgets")
    async def _mount_diff_widgets(self, widgets: list[Static]) -> None:
        await self.scroll.remove_children()
        await self.scroll.mount_all(widgets)

    def watch_widgets(self, widgets: list[Static] | None) -> None:
        self._mount_diff_widgets(widgets)


class DiffView(_DiffViewBase):
    def __init__(self) -> None:
        super().__init__(ReadCmd.diff)


class DiffReverseView(_DiffViewBase):
    def __init__(self) -> None:
        super().__init__(ReadCmd.diff_reverse)


class GitLogView(Vertical):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    def compose(self) -> ComposeResult:
        yield Static(markup=False, classes=Tcss.slim_blue_label)
        yield DataTable[str](show_cursor=False)

    def on_mount(self) -> None:
        self.cmd_label = self.query_one(Tcss.slim_blue_label.q, Static)
        self.data_table: DataTable[str] = self.query_exactly_one(DataTable)
        self.data_table.add_columns("COMMIT", "MESSAGE")

    def _get_styled_cells(self, std_out: str) -> list[list[str]]:
        pretty_cells: list[list[str]] = []

        def stylize(columns: list[str], log_color: ColorVar) -> list[str]:
            color = self.app.theme_variables[log_color]
            row: list[str] = [
                f"[{color}]{escape(cell_text)}[/]" for cell_text in columns
            ]
            return row

        # Split on the NUL record terminator only: str.splitlines() also splits
        # on characters like \x1c-\x1e, \x85 and \u2028 if found in commit text!
        for line in std_out.split("\x00"):
            line = line.lstrip("\r\n")
            if not line:
                continue
            no_commit_message = "no commit message"
            rel_date, committer, message = line.split("\x1f", 2)
            column_one = f"{rel_date} by {committer}"
            column_two = message if message.strip() else no_commit_message
            columns: list[str] = [column_one, column_two]
            if column_two.split(maxsplit=1)[0] == "Add":
                row = stylize(columns, ColorVar.text_success)
            elif column_two.split(maxsplit=1)[0] == "Update":
                row = stylize(columns, ColorVar.text_warning)
            elif column_two.split(maxsplit=1)[0] == "Remove":
                row = stylize(columns, ColorVar.text_error)
            elif column_two == no_commit_message:
                row = stylize(columns, ColorVar.secondary)
            else:
                row = stylize(columns, ColorVar.text_primary)
            pretty_cells.append(row)

        return pretty_cells

    async def update_widgets(self, cmd_result: CommandResult) -> None:
        pretty_cells = self._get_styled_cells(cmd_result.std_out)
        self.cmd_label.update(cmd_result.pretty_cmd)

        self.data_table.clear()
        for row in pretty_cells:
            self.data_table.add_row(*row, height=None)


class TruthItem(HorizontalGroup):
    value: reactive[bool] = reactive(False, init=False)

    def __init__(self, label: LabelStr) -> None:
        super().__init__(id=label.name)
        self._label_text = label

    def compose(self) -> ComposeResult:
        yield Label(self._label_text, classes=Tcss.truth_label)
        yield Label("no", classes=Tcss.false_label)

    def watch_value(self, value: bool) -> None:
        badge = self.query_one(f"{Tcss.true_label.q}, {Tcss.false_label.q}", Label)
        badge.set_class(value, Tcss.true_label)
        badge.set_class(not value, Tcss.false_label)
        badge.update("yes" if value else "no")


class PathView(ItemGrid):
    node_data: reactive[NodeData | None] = reactive(None, init=False)

    def __init__(self) -> None:
        super().__init__(min_column_width=len(LabelStr.has_nested_un_man) + 9)

    def compose(self) -> ComposeResult:
        yield TruthItem(LabelStr.is_managed)
        yield TruthItem(LabelStr.path_has_status)
        yield TruthItem(LabelStr.path_exists)
        yield TruthItem(LabelStr.has_nested_status)
        yield TruthItem(LabelStr.has_nested_managed)
        yield TruthItem(LabelStr.has_nested_un_man)

    def watch_node_data(self, n_data: NodeData | None) -> None:
        if n_data is None:
            return

        self.query_one(LabelStr.is_managed.q, TruthItem).value = n_data.managed
        self.query_one(LabelStr.path_has_status.q, TruthItem).value = n_data.status_path
        self.query_one(LabelStr.path_exists.q, TruthItem).value = n_data.exists

        is_dir = bool(n_data.dir_path or n_data.path.is_dir())
        for item in self.query_children(TruthItem)[3:]:
            item.display = is_dir

        if is_dir:
            self.query_one(
                LabelStr.has_nested_status.q, TruthItem
            ).value = n_data.dir_data.nested_status
            self.query_one(
                LabelStr.has_nested_managed.q, TruthItem
            ).value = n_data.dir_data.nested_managed
            self.query_one(
                LabelStr.has_nested_un_man.q, TruthItem
            ).value = n_data.dir_data.nested_un_managed
