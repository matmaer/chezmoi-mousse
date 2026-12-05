from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from chezmoi_mousse import path_funcs, store
from chezmoi_mousse.core.models import DirData, IterDirResult, NodeData
from chezmoi_mousse.str_enums import AssertStr

if TYPE_CHECKING:
    from chezmoi_mousse.str_enums import StatusCode as Sc

__all__ = ["ChezmoiTreePaths", "CmPathChanges"]


type NodeDict = dict[Path, NodeData]


@dataclass(slots=True, kw_only=True)
class ChezmoiTreePaths:
    """The raw source of truth received from chezmoi stdout."""

    _man_dirs: set[Path]
    _man_files: set[Path]
    _status_dirs: dict[Path, Sc]
    _status_files: dict[Path, Sc]
    _un_man_dirs: set[Path]
    _un_man_files: set[Path]

    file_node_data: NodeDict = field(default_factory=dict[Path, NodeData])
    dir_node_data: NodeDict = field(default_factory=dict[Path, NodeData])

    def __post_init__(self) -> None:
        managed_paths = self._man_dirs | self._man_files
        un_man_dirs = {p for p in self._un_man_dirs if not path_funcs.is_ignored_dir(p)}
        un_man_files = {
            p for p in self._un_man_files if not path_funcs.is_ignored_file(p)
        }
        un_managed_paths = un_man_dirs | un_man_files
        status_paths = self._status_dirs.keys() | self._status_files.keys()
        extended_files = {p for p in un_man_files if path_funcs.is_extend_file(p)}
        filtered_files = un_man_files - extended_files
        extended_dirs = {p for p in un_man_dirs if path_funcs.is_extend_dir(p)}
        filtered_dirs = un_man_dirs - extended_dirs
        filtered_paths = filtered_dirs | filtered_files

        self._populate_file_node_data(
            man_files=self._man_files,
            un_man_files=un_man_files,
            filtered_files=filtered_files,
        )
        self._populate_dir_node_data(
            dest_dir=store.init_data.dest_dir,
            extended_dirs=extended_dirs,
            extended_files=extended_files,
            filtered_dirs=filtered_dirs,
            filtered_filess=filtered_files,
            filtered_paths=filtered_paths,
            managed_paths=managed_paths,
            status_paths=status_paths,
            un_man_dirs=un_man_dirs,
        )

        self.file_node_data = path_funcs.sort_path_dict(self.file_node_data)
        self.dir_node_data = path_funcs.sort_path_dict(self.dir_node_data)
        all_paths = managed_paths | un_managed_paths
        all_paths.add(store.init_data.dest_dir)
        node_data_paths = self.dir_node_data.keys() | self.file_node_data.keys()
        assert all_paths == node_data_paths, AssertStr.path_count_mismatch

    @property
    def all_node_data(self) -> NodeDict:
        return self.dir_node_data | self.file_node_data

    def _populate_file_node_data(
        self,
        *,
        man_files: set[Path],
        un_man_files: set[Path],
        filtered_files: set[Path],
    ) -> None:
        for path in man_files | un_man_files:
            managed = path in man_files
            exists = True if not managed else path.exists()
            status: Sc | None = self._status_files.get(path, None)
            self.file_node_data[path] = NodeData(
                dir_path=False,
                exists=exists,
                managed=managed,
                path=path,
                status=status,
                filtered=path in filtered_files,
            )

    def _populate_dir_node_data(
        self,
        *,
        dest_dir: Path,
        extended_dirs: set[Path],
        extended_files: set[Path],
        filtered_dirs: set[Path],
        filtered_filess: set[Path],
        filtered_paths: set[Path],
        managed_paths: set[Path],
        status_paths: set[Path],
        un_man_dirs: set[Path],
    ) -> None:
        for path in {dest_dir} | managed_paths | un_man_dirs:
            nested_status = False
            nested_managed = False
            filtered_dir_children: set[Path] = set()
            filtered_file_children: set[Path] = set()
            extended_dir_children: set[Path] = set()
            extended_file_children: set[Path] = set()

            managed = path in self._man_dirs
            is_dest_dir = path == dest_dir
            status = self._status_dirs.get(path, None)
            exists = True if not managed else path.exists()

            if is_dest_dir:
                nested_status = bool(status_paths)
                nested_managed = bool(managed_paths)
            else:
                filtered_dir_children, filtered_file_children = (
                    path_funcs.get_dir_children(
                        dir_path=path,
                        check_dir_paths=filtered_dirs,
                        check_file_paths=filtered_filess,
                    )
                )
                extended_dir_children, extended_file_children = (
                    path_funcs.get_dir_children(
                        dir_path=path,
                        check_dir_paths=extended_dirs,
                        check_file_paths=extended_files,
                    )
                )
            if managed:
                nested_status = path_funcs.any_nested_in(
                    dir_path=path, check_paths=status_paths
                )
                nested_managed = path_funcs.any_nested_in(
                    dir_path=path, check_paths=managed_paths
                )

            self.dir_node_data[path] = NodeData(
                dir_data=DirData(
                    dest_dir=is_dest_dir,
                    extended_dir_children=extended_dir_children,
                    extended_file_children=extended_file_children,
                    filtered_dir_children=filtered_dir_children,
                    filtered_file_children=filtered_file_children,
                    nested_managed=nested_managed,
                    nested_status=nested_status,
                ),
                dir_path=True,
                exists=exists,
                filtered=path in filtered_paths,
                managed=managed,
                path=path,
                status=status,
            )

    def load_un_man_children(self, dir_path: Path) -> IterDirResult:
        dirs = {p: n for p, n in self.dir_node_data.items() if p.parent == dir_path}
        files = {p: n for p, n in self.file_node_data.items() if p.parent == dir_path}
        if dirs or files:
            return IterDirResult(error="", dirs=dirs, files=files)
        result = path_funcs.get_un_man_children(dir_path)
        self.dir_node_data.update(result.dirs)
        self.file_node_data.update(result.files)
        # The children tell us more about this dir than chezmoi unmanaged did.
        dir_node = self.dir_node_data[dir_path]
        dir_data = DirData(
            dest_dir=dir_node.dir_data.dest_dir,
            extended_dir_children={
                path for path, node in result.dirs.items() if not node.filtered
            },
            extended_file_children={
                path for path, node in result.files.items() if not node.filtered
            },
            filtered_dir_children={
                path for path, node in result.dirs.items() if node.filtered
            },
            filtered_file_children={
                path for path, node in result.files.items() if node.filtered
            },
            nested_managed=dir_node.dir_data.nested_managed,
            nested_status=dir_node.dir_data.nested_status,
        )
        if dir_data != dir_node.dir_data:
            self.dir_node_data[dir_path] = NodeData(
                dir_data=dir_data,
                dir_path=dir_node.dir_path,
                exists=dir_node.exists,
                filtered=dir_node.filtered,
                managed=dir_node.managed,
                path=dir_node.path,
                status=dir_node.status,
            )
        return result

    def reload_un_man_children(self, old_tree_paths: ChezmoiTreePaths) -> None:
        # Reload the unmanaged dirs of which the children were loaded on demand
        old_paths = (
            old_tree_paths.dir_node_data.keys() | old_tree_paths.file_node_data.keys()
        )
        new_paths = self.dir_node_data.keys() | self.file_node_data.keys()
        loaded_dirs = {p.parent for p in old_paths - new_paths}
        # parents first, so nested loaded dirs exist when we get to them
        for dir_path in sorted(loaded_dirs, key=lambda p: len(p.parts)):
            dir_node = self.dir_node_data.get(dir_path)
            if dir_node is None or dir_node.managed or dir_node.dir_data.dest_dir:
                continue
            self.load_un_man_children(dir_path)

    def reuse_unchanged_node_data(self, old_tree_paths: ChezmoiTreePaths) -> None:
        """Keep the old NodeData object for unchanged paths, so the trees and
        store.cm_paths keep sharing the same objects."""
        for new_dict, old_dict in (
            (self.dir_node_data, old_tree_paths.dir_node_data),
            (self.file_node_data, old_tree_paths.file_node_data),
        ):
            for path, node_data in new_dict.items():
                old_node_data = old_dict.get(path)
                if old_node_data is not None and old_node_data == node_data:
                    new_dict[path] = old_node_data


@dataclass(slots=True, kw_only=True)
class CmPathChanges:
    _old_tree_paths: ChezmoiTreePaths
    _new_tree_paths: ChezmoiTreePaths

    changes_available: bool = False
    add_tree_dirs: NodeDict = field(default_factory=dict[Path, NodeData])
    add_tree_files: NodeDict = field(default_factory=dict[Path, NodeData])
    remove_tree_dirs: set[Path] = field(default_factory=set[Path])
    remove_tree_files: set[Path] = field(default_factory=set[Path])
    change_tree_dirs: NodeDict = field(default_factory=dict[Path, NodeData])
    change_tree_files: NodeDict = field(default_factory=dict[Path, NodeData])

    def __post_init__(self) -> None:
        if self._new_tree_paths != self._old_tree_paths:
            self.changes_available = True

        self._update_add_fields()
        self._update_remove_fields()
        self._update_change_fields()

    def _update_add_fields(self) -> None:

        def get_added_dict(new_nodes: NodeDict, old_nodes: NodeDict) -> NodeDict:
            added = {k: v for k, v in new_nodes.items() if k not in old_nodes}
            return path_funcs.sort_path_dict(added)

        self.add_tree_dirs = get_added_dict(
            self._new_tree_paths.dir_node_data, self._old_tree_paths.dir_node_data
        )
        self.add_tree_files = get_added_dict(
            self._new_tree_paths.file_node_data, self._old_tree_paths.file_node_data
        )

    def _update_remove_fields(self) -> None:
        removed_dirs: set[Path] = (
            self._old_tree_paths.dir_node_data.keys()
            - self._new_tree_paths.dir_node_data.keys()
        )
        removed_files: set[Path] = (
            self._old_tree_paths.file_node_data.keys()
            - self._new_tree_paths.file_node_data.keys()
        )
        self.remove_tree_dirs = path_funcs.get_common_top_level(dir_paths=removed_dirs)
        self.remove_tree_files = {
            p for p in removed_files if self.remove_tree_dirs.isdisjoint(p.parents)
        }

    def _update_change_fields(self) -> None:

        def get_changes_dict(dict1: NodeDict, dict2: NodeDict) -> NodeDict:
            return {
                k: node2
                for k, node2 in dict2.items()
                if k in dict1 and dict1[k] != node2
            }

        all_changed_dirs = get_changes_dict(
            self._old_tree_paths.dir_node_data, self._new_tree_paths.dir_node_data
        )
        self.change_tree_dirs = path_funcs.sort_path_dict(all_changed_dirs)
        change_tree_files = get_changes_dict(
            self._old_tree_paths.file_node_data, self._new_tree_paths.file_node_data
        )
        self.change_tree_files = path_funcs.sort_path_dict(change_tree_files)
