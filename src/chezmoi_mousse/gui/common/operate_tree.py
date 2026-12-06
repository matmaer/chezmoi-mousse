from __future__ import annotations

from typing import TYPE_CHECKING

from rich.style import Style
from rich.text import Text
from textual import on, work
from textual.color import Color
from textual.widgets import Tree

from chezmoi_mousse import path_funcs, store
from chezmoi_mousse.core.models import NodeData
from chezmoi_mousse.str_enums import ColorVar, StatusCode as Sc, TreeName

if TYPE_CHECKING:
    from pathlib import Path

    from textual import getters
    from textual.widgets.tree import TreeNode

    from chezmoi_mousse.chezmoi_paths import CmPathChanges
    from chezmoi_mousse.gui.textual_app import ChezmoiGui


__all__ = ["OperateTree"]


class OperateTree(Tree[NodeData]):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    def __init__(self, tree_name: TreeName, tree_id: str) -> None:
        super().__init__(id=tree_id, label="root", name=tree_name.value)

    def on_mount(self) -> None:
        self.iterated_dirs: set[Path] = set()
        self.display = False
        self.guide_depth = 3
        self.show_root = False
        self.root.data = store.cm_paths.dir_node_data[store.init_data.dest_dir]
        self.node_map: dict[Path, TreeNode[NodeData]] = {
            store.init_data.dest_dir: self.root
        }
        self.app.call_later(self._initial_tree_population)

    def render_label(
        self, node: TreeNode[NodeData], base_style: Style, style: Style
    ) -> Text:
        if self.cursor_line != -1 and self.cursor_node is node:
            style = Style(
                bgcolor=base_style.bgcolor,
                bold=style.bold,
                dim=style.dim,
                underline=True,
            )
        text = super().render_label(node, base_style, style)

        if node.data is not None and node is not self.root:
            raw_color = self.app.theme_variables[self._label_color_var(node.data)]
            rich_color = Color.parse(raw_color).rich_color
            prefix_len = len(self.ICON_NODE) if node.allow_expand else 0
            text.stylize(
                Style(color=rich_color, italic=not node.data.exists), start=prefix_len
            )
        return text

    def _label_color_var(self, node_data: NodeData) -> ColorVar:
        status_code = node_data.status
        mapping: dict[str | None, ColorVar] = {
            # D combos
            Sc.DA: ColorVar.text_warning,
            Sc.DD: ColorVar.text_error,
            Sc.DM: ColorVar.text_warning,
            Sc.DS: ColorVar.text_warning,
            # M combos
            Sc.MA: ColorVar.text_warning,
            Sc.MD: ColorVar.text_error,
            Sc.MM: ColorVar.text_warning,
            Sc.MS: ColorVar.text_warning,
            # S combos
            Sc.SA: ColorVar.text_warning,
            Sc.SD: ColorVar.text_error,
            Sc.SM: ColorVar.text_warning,
        }

        if node_data.has_status:
            return mapping.get(status_code, ColorVar.error_muted)

        # from here on we only have paths without a status for themselves
        color_var: ColorVar = mapping.get(status_code, ColorVar.error_muted)
        if node_data.file_path:
            if node_data.managed:
                color_var = ColorVar.foreground_darken_3
            elif node_data.filtered:
                color_var = ColorVar.text_success
            else:
                color_var = ColorVar.text_accent

        elif node_data.dir_path:
            if node_data.managed:
                if node_data.dir_data.has_nested_status:
                    color_var = ColorVar.text_primary
                else:
                    color_var = ColorVar.foreground_darken_3
            else:
                if node_data.filtered:
                    color_var = ColorVar.text_success
                else:
                    color_var = ColorVar.text_accent
        return color_var

    def _include_in_tree(self, nd: NodeData) -> bool:
        managed_dir = nd.dir_path and nd.managed
        status_dir = managed_dir and nd.has_status
        include_dir_for_sp_tree = status_dir or nd.dir_data.has_nested_status

        managed_file = nd.file_path and nd.managed
        status_file = managed_file and nd.has_status
        include_sp = status_file or include_dir_for_sp_tree

        if self.name == TreeName.managed_sp:
            return include_sp
        if self.name == TreeName.managed_amp:
            return nd.managed
        if self.name == TreeName.filtered_unman_sp:
            return include_sp or nd.dir_data.has_nested_filtered or nd.filtered is True
        if self.name == TreeName.filtered_unman_amp:
            return nd.managed or nd.dir_data.has_nested_filtered or nd.filtered is True
        return True

    def _apply_nodes(
        self, dirs: dict[Path, NodeData], files: dict[Path, NodeData]
    ) -> None:
        for allow_expand, nodes in ((True, dirs), (False, files)):
            for path, node_data in nodes.items():
                if path == store.init_data.dest_dir:
                    self.root.data = node_data
                    continue
                in_tree = path in self.node_map
                include = self._include_in_tree(node_data)
                if in_tree and include:
                    self.node_map[path].data = node_data
                elif in_tree:
                    self._remove_node(path)
                elif include:
                    self._add_node_to_tree(path, node_data, allow_expand=allow_expand)

    async def update_nodes(self, changes: CmPathChanges) -> None:
        for path in changes.remove_tree_dirs | changes.remove_tree_files:
            if path in self.node_map:
                self._remove_node(path)

        self._apply_nodes(
            path_funcs.sort_path_dict(changes.add_tree_dirs | changes.change_tree_dirs),
            path_funcs.sort_path_dict(
                changes.add_tree_files | changes.change_tree_files
            ),
        )
        self.refresh(layout=True)

    @work(description="perform initial tree population")
    async def _initial_tree_population(self) -> None:
        self._apply_nodes(store.cm_paths.dir_node_data, store.cm_paths.file_node_data)
        if self.name == TreeName.managed_sp:
            self.display = True

    def _remove_node(self, path: Path) -> None:
        self.node_map[path].remove()
        removed_paths = [p for p in self.node_map if p == path or path in p.parents]
        for removed_path in removed_paths:
            del self.node_map[removed_path]
            self.iterated_dirs.discard(removed_path)

    def _get_before_node(
        self, parent_node: TreeNode[NodeData], node_data: NodeData
    ) -> TreeNode[NodeData] | None:
        target_key = (not node_data.dir_path, node_data.path.name.lower())
        for child in parent_node.children:
            if child.data is not None and target_key < (
                not child.allow_expand,
                child.data.path.name.lower(),
            ):
                return child
        return None

    def _node_label(self, node_data: NodeData) -> Text:
        return Text(node_data.path.name)

    def _add_node_to_tree(
        self, path: Path, node_data: NodeData, *, allow_expand: bool
    ) -> None:
        # Lazily loaded children can arrive through a refresh; skip paths
        # whose parent directory this tree never loaded.
        parent_node = self.node_map.get(path.parent)
        if parent_node is None:
            return
        self.node_map[path] = parent_node.add(
            label=self._node_label(node_data),
            data=node_data,
            before=self._get_before_node(parent_node, node_data),
            allow_expand=allow_expand,
        )

    def expand_top_level(self) -> None:
        collapsed = {
            path: node
            for path, node in self.node_map.items()
            if node.allow_expand
            and node.is_collapsed
            and node.data is not None
            and not node.data.dir_data.is_dest_dir
        }
        top_level = path_funcs.get_common_top_level(dir_paths=collapsed.keys())
        for path in top_level:
            self.node_map[path].expand()

    def collapse_bottom_level(self) -> None:
        expanded = {
            path: node
            for path, node in self.node_map.items()
            if node.allow_expand
            and node.is_expanded
            and node.data is not None
            and not node.data.dir_data.is_dest_dir
        }
        ancestors = {parent for path in expanded for parent in path.parents}
        bottom_level = expanded.keys() - ancestors
        for path in bottom_level:
            self.node_map[path].collapse()

    @on(Tree.NodeExpanded)
    def populate_un_managed_dir(self, event: Tree.NodeExpanded[NodeData]) -> None:
        event.stop()
        node_data = event.node.data
        if (
            node_data is None
            or node_data.dir_data.is_dest_dir
            or node_data.managed
            or node_data.file_path
            or node_data.path in self.iterated_dirs
        ):
            return
        iter_dir_result = store.cm_paths.load_un_man_children(node_data.path)
        self.iterated_dirs.add(node_data.path)
        updated_dir = store.cm_paths.dir_node_data[node_data.path]
        self._apply_nodes(
            path_funcs.sort_path_dict(
                {node_data.path: updated_dir} | iter_dir_result.dirs
            ),
            iter_dir_result.files,
        )
