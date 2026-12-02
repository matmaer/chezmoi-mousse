from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

from textual import on, work
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, RadioButton, RadioSet, Static, TabPane, Tree

from chezmoi_mousse import path_funcs, store
from chezmoi_mousse.cached_cmd_results import CachedCommands
from chezmoi_mousse.data_types import InteractiveData
from chezmoi_mousse.gui.common.actionables import (
    OperateBtnGroup,
    ShowTreeQidMsg,
    TreeBtnGroup,
    TreeSwitchGroup,
)
from chezmoi_mousse.gui.common.operate_tree import OperateTree
from chezmoi_mousse.gui.common.operate_views import (
    ContentView,
    DiffReverseView,
    DiffView,
    GitLogView,
    PathView,
)
from chezmoi_mousse.str_enums import (
    AssertStr,
    BtnLabel,
    LabelStr,
    ReadCmd,
    Tcss,
    TreeName,
)

if TYPE_CHECKING:
    from textual import getters
    from textual.app import ComposeResult

    from chezmoi_mousse.data_types import CommandResult, NodeData
    from chezmoi_mousse.gui.textual_app import ChezmoiGui


__all__ = ["LeftSideVertical", "OperateTab", "RightSideVertical"]


class LeftSideVertical(Vertical):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    def compose(self) -> ComposeResult:
        yield TreeBtnGroup(classes=Tcss.tree_header)
        yield OperateTree(TreeName.managed_sp, store.op_ids.tree.managed_sp)
        yield OperateTree(TreeName.managed_amp, store.op_ids.tree.managed_amp)
        yield OperateTree(
            TreeName.filtered_unman_sp, store.op_ids.tree.filtered_unman_sp
        )
        yield OperateTree(
            TreeName.filtered_unman_amp, store.op_ids.tree.filtered_unman_amp
        )
        yield OperateTree(TreeName.extended, store.op_ids.tree.extended)


class RightSideVertical(Vertical):
    def __init__(self, *, radio_labels: tuple[LabelStr, ...]) -> None:
        self.radio_labels = radio_labels
        super().__init__()

    def compose(self) -> ComposeResult:
        yield Static(LabelStr.context, classes=Tcss.main_label)
        with RadioSet():
            for radio_label in self.radio_labels:
                yield RadioButton(radio_label, compact=True)
        yield TreeSwitchGroup()

    def on_mount(self) -> None:
        radio_set = self.query_exactly_one(RadioSet)
        first_radio = radio_set.query(RadioButton).first()
        buttons = radio_set.query_children(RadioButton).results()
        self.git_view_btn = next(
            b for b in buttons if b.label == LabelStr.radio_git_log
        )
        self.contents_btn = next(
            b for b in buttons if b.label == LabelStr.radio_contents
        )
        self.diff_btn = next(b for b in buttons if b.label == LabelStr.radio_diff)
        self.diff_reverse_btn = next(
            b for b in buttons if b.label == LabelStr.radio_diff_reverse
        )
        self.path_info_btn = next(
            b for b in buttons if b.label == LabelStr.radio_path_view
        )
        with radio_set.prevent(RadioSet.Changed):
            if first_radio:
                first_radio.value = True


class MiddleVertical(Vertical):
    def compose(self) -> ComposeResult:
        yield Static(LabelStr.context, classes=Tcss.main_label)
        yield Static(markup=False, classes=Tcss.slim_blue_label)
        yield Static(markup=False, classes=Tcss.slim_green_label)
        yield GitLogView()
        yield ContentView()
        yield DiffView()
        yield DiffReverseView()
        yield PathView()


class OperateTab(TabPane):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    def compose(self) -> ComposeResult:
        with Horizontal(classes=Tcss.operate_pane):
            yield LeftSideVertical()
            yield MiddleVertical()
            yield RightSideVertical(
                radio_labels=(
                    LabelStr.radio_git_log,
                    LabelStr.radio_contents,
                    LabelStr.radio_diff,
                    LabelStr.radio_diff_reverse,
                    LabelStr.radio_path_view,
                )
            )
        yield OperateBtnGroup()

    def on_mount(self) -> None:
        self.current_node = store.cm_paths.dir_node_data[store.init_data.dest_dir]
        self.source_path_label = self.query_one(Tcss.slim_green_label.q, Static)
        self.op_btn_group = self.query_exactly_one(OperateBtnGroup)
        self.op_buttons: list[Button] = [
            b
            for b in self.op_btn_group.query_children(Button).results()
            if BtnLabel(b.label) in BtnLabel.op_chezmoi()
        ]

        self.left_side_vertical = self.query_exactly_one(LeftSideVertical)
        self.middle_vert = self.query_exactly_one(MiddleVertical)
        self.middle_label = self.middle_vert.query_one(Tcss.main_label.q, Static)
        self.no_show_label = self.middle_vert.query_one(Tcss.slim_blue_label.q, Static)
        self.radio_set = self.query_exactly_one(RadioSet)

        self.paths_without_git_log: set[Path] = set()
        self.git_log_view = self.query_exactly_one(GitLogView)
        self.content_view = self.query_exactly_one(ContentView)
        self.diff_view = self.query_exactly_one(DiffView)
        self.diff_reverse_view = self.query_exactly_one(DiffReverseView)
        self.path_view = self.query_exactly_one(PathView)

    @property
    def current_displayed_tree(self) -> OperateTree:
        trees = self.left_side_vertical.query_children(OperateTree).results()
        for tree in trees:
            if tree and tree.display is True:
                return tree
        raise RuntimeError("Expected a tree to be displayed.")

    def show_dest_dir(self) -> None:
        if self.current_displayed_tree.root.data is None:
            return
        self._update_widgets(store.cm_paths.dir_node_data[store.init_data.dest_dir])
        self.current_displayed_tree.unselect()
        self.current_displayed_tree.scroll_home()

    def _get_main_label(self, nd: NodeData, label_size: int) -> str:
        if nd.dir_data.dest_dir:
            prefix = LabelStr.dest_dir
        elif nd.managed:
            prefix = LabelStr.managed_dir if nd.dir_path else LabelStr.un_man_dir
        else:
            prefix = LabelStr.managed_file if nd.file_path else LabelStr.un_man_file

        full_label = f"{prefix} {nd.path}"
        if len(full_label) <= label_size:
            return full_label

        # check if path.name would fit, if notshorten it and return early
        max_path_length = label_size - len(prefix) - 5  # space, 3 dots plus os sep
        if len(nd.path.name) > max_path_length:
            return f"{prefix} ...{nd.path.name[-max_path_length:]}"

        # trim path but not in the middle of a path part
        count = 0
        current_len = 0
        for part in reversed(nd.path.parts):
            part_len = len(part) + 1
            if current_len + part_len > max_path_length:
                break
            current_len += part_len
            count += 1
        return f"{prefix} ...{os.sep}{Path(*nd.path.parts[-count:])}"

    def _update_widgets(self, node_data: NodeData) -> None:
        self.current_node = node_data
        size = self.middle_label.container_size.width
        self.middle_label.update(self._get_main_label(node_data, size))
        self._update_op_buttons(node_data)
        self._update_view_widgets(node_data)

    @work(description="update operate buttons enabled/disabled state")
    async def _update_op_buttons(self, node_data: NodeData) -> None:
        dry_results = await self.app.cached.get_dry_results(node_data)
        for btn in self.op_buttons:
            btn.disabled = not bool(dry_results[BtnLabel(str(btn.label))])

    @work(description="update view widgets")
    async def _update_view_widgets(self, nd: NodeData) -> None:
        def show_source_path() -> None:
            if source_path is None:
                return
            rel_source_path = path_funcs.get_rel_path_str(str(source_path))
            self.source_path_label.update(f"source path: {rel_source_path}")
            self.source_path_label.display = True

        source_path: Path | None = None
        if nd.managed and not nd.dir_data.dest_dir:
            source_path = await self.app.cached.get_source_path(nd.path)

        if source_path is None or nd.exists:
            self.source_path_label.display = False
        else:
            show_source_path()
        self.no_show_label.display = False
        for view in (
            self.git_log_view,
            self.content_view,
            self.diff_view,
            self.diff_reverse_view,
            self.path_view,
        ):
            view.display = False
        assert self.radio_set.pressed_button is not None, AssertStr.unexpected_none
        radio_label = str(self.radio_set.pressed_button.label)
        if radio_label == LabelStr.radio_git_log and (
            nd.dir_data.dest_dir or source_path is not None
        ):
            git_log_arg = None if nd.dir_data.dest_dir else str(source_path)
            cr: CommandResult = await self.app.cached.get_git_log(git_log_arg)
            if cr.returncode == 0:
                await self.git_log_view.update_widgets(cr)
                self.git_log_view.display = True
        elif radio_label == LabelStr.radio_contents and (
            nd.file_path or nd.path.is_file()
        ):
            self.content_view.node_data = nd
            self.content_view.display = True
        elif radio_label == LabelStr.radio_diff and nd.managed:
            self.source_path_label.display = False
            diff = await self.app.cached.get_chezmoi_diff(nd, reverse=False)
            if diff:
                self.diff_view.diff = diff
                self.diff_view.display = True
        elif radio_label == LabelStr.radio_diff_reverse and nd.managed:
            self.source_path_label.display = False
            diff = await self.app.cached.get_chezmoi_diff(nd, reverse=True)
            if diff:
                self.diff_reverse_view.diff = diff
                self.diff_reverse_view.display = True
        elif radio_label == LabelStr.radio_path_view:
            self.path_view.node_data = nd
            self.path_view.display = True
            show_source_path()
        if (
            not (
                self.git_log_view.display
                or self.content_view.display
                or self.diff_view.display
                or self.diff_reverse_view.display
            )
            and radio_label != LabelStr.radio_path_view
        ):
            map: dict[str, LabelStr] = {
                LabelStr.radio_git_log: LabelStr.no_git_log_path,
                LabelStr.radio_contents: LabelStr.select_file_path,
                LabelStr.radio_diff: LabelStr.select_status_path,
                LabelStr.radio_diff_reverse: LabelStr.select_status_path,
            }
            self.no_show_label.update(map[radio_label])
            self.no_show_label.display = True
            self.path_view.node_data = nd
            self.path_view.display = True

    @work(description="refresh trees")
    async def refresh_trees(self) -> bool:
        await self.app.run_chezmoi_and_log(ReadCmd.git_log)
        await self.app.run_managed_commands()
        if not store.cm_changes.changes_available:
            return False
        for tree in self.left_side_vertical.query_children(OperateTree).results():
            await tree.update_nodes(store.cm_changes)
        self.app.cached = CachedCommands(_app=self.app)
        tree_node = self.current_displayed_tree.node_map.get(self.current_node.path)
        if tree_node is None or tree_node.data is None:
            self.show_dest_dir()
        else:
            self._update_widgets(tree_node.data)
        return True

    #################################
    # Watchers and message handling #
    #################################

    @on(Tree.NodeSelected)
    def set_path_for_views(self, event: Tree.NodeSelected[NodeData]) -> None:
        event.stop()
        if (
            event.node.data is None
            or event.control.id != self.current_displayed_tree.id
        ):
            return
        self._update_widgets(event.node.data)

    @on(Button.Pressed)
    def handle_dest_dir_btn(self, event: Button.Pressed) -> None:
        if (
            event.button.label == BtnLabel.dest_dir
            and self.current_node.path != store.init_data.dest_dir
        ):
            event.stop()
            self.show_dest_dir()

    @on(Button.Pressed)
    def handle_refresh_tree_btn(self, event: Button.Pressed) -> None:
        if event.button.label == BtnLabel.refresh:
            event.stop()
            refreshed = self.refresh_trees()
            if not refreshed:
                self.app.notify("No changes available, skipping refresh.")

    @on(Button.Pressed)
    def handle_expand_btn(self, event: Button.Pressed) -> None:
        if event.button.label == BtnLabel.expand:
            event.stop()
            self.current_displayed_tree.expand_top_level()

    @on(Button.Pressed)
    def handle_collapse_btn(self, event: Button.Pressed) -> None:
        if event.button.label == BtnLabel.collapse:
            event.stop()
            self.current_displayed_tree.collapse_bottom_level()

    @on(Button.Pressed)
    def handle_operate_btn(self, event: Button.Pressed) -> None:
        btn_enum = BtnLabel(str(event.button.label))
        tree_name = self.current_displayed_tree.name
        if btn_enum not in BtnLabel.op_chezmoi() or tree_name is None:
            return
        event.stop()
        current_node = self.current_node
        data = InteractiveData(
            btn_label=btn_enum,
            tree_name=TreeName(tree_name),
            path_scope=self.app.cached.paths_in_scope(current_node.path, btn_enum),
            node_data=current_node,
        )
        self.app.interactive_tab.data = data

    @on(ShowTreeQidMsg)
    def handle_show_tree(self, msg: ShowTreeQidMsg) -> None:
        msg.stop()
        previous_tree = self.current_displayed_tree
        show_tree = self.query_one(msg.tree_id_q, OperateTree)
        previous_tree.display = False
        show_tree.display = True
        self._copy_expand_state(previous_tree, show_tree)
        self._select_current_node(show_tree)

    def _copy_expand_state(self, from_tree: OperateTree, to_tree: OperateTree) -> None:
        for path, from_node in from_tree.node_map.items():
            to_node = to_tree.node_map.get(path)
            if (
                to_node is None
                or to_node is to_tree.root
                or not to_node.allow_expand
                or to_node.is_expanded == from_node.is_expanded
            ):
                continue
            if from_node.is_expanded:
                to_node.expand()
            else:
                to_node.collapse()

    def _select_current_node(self, tree: OperateTree) -> None:
        node = tree.node_map.get(self.current_node.path)
        if node is None or node.data is None:
            return
        if node is tree.root:
            for tree in self.left_side_vertical.query_children(OperateTree).results():
                tree.unselect()
                tree.scroll_home() if tree.display else tree.scroll_home(animate=False)
            return
        parent = node.parent
        while parent is not None and parent is not tree.root:
            if not parent.is_expanded:
                parent.expand()
            parent = parent.parent

        def move_cursor() -> None:
            # After a refresh, so the node line numbers include the expanded parents.
            tree.move_cursor(node)
            tree.scroll_to_node(node)

        tree.call_after_refresh(move_cursor)
        self._update_view_widgets(node.data)

    @on(RadioSet.Changed)
    def switch_radio_view(self, event: RadioSet.Changed) -> None:
        event.stop()
        self._update_view_widgets(self.current_node)
