from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any

from chezmoi_mousse.str_enums import BtnLabel, LabelStr, TreeName, WriteCmd

if TYPE_CHECKING:
    from chezmoi_mousse.str_enums import ReadCmd, StatusCode


__all__ = [
    "CommandResult",
    "DiffData",
    "DirData",
    "DryDefaults",
    "ExecData",
    "InitData",
    "InteractiveData",
    "IterDirResult",
    "NodeData",
]


@dataclass(slots=True, frozen=True, kw_only=True)
class CommandResult:
    cmd_enum: WriteCmd | ReadCmd
    pretty_cmd: str
    long_cmd: str
    returncode: int | None
    std_err: str
    std_out: str
    time_stamp: str
    interactive_approved: bool | None = None

    @property
    def out_list(self) -> list[str]:
        return self.std_out.splitlines()

    @property
    def dry_run(self) -> bool:
        return self.cmd_enum in WriteCmd.dry_commands()


@dataclass(slots=True, frozen=True)
class DiffData:
    path: Path | None
    reverse: bool
    refresh: bool = False


@dataclass(slots=True)
class DryDefaults:
    _nd: NodeData
    chezmoi_add: str | None = None
    chezmoi_apply: str | None = None
    chezmoi_destroy: str | None = None
    chezmoi_forget: str | None = None
    chezmoi_re_add: str | None = None

    def __post_init__(self) -> None:
        if self._nd.dir_data.dest_dir:
            self._dest_dir_defaults()
        elif self._nd.managed:
            if self._nd.file_path:
                self._managed_file_defaults()
            else:
                self._managed_dir_defaults()
        else:
            self._unmanaged_defaults()

    @property
    def btn_dict(self) -> dict[BtnLabel, str | None]:
        return {label: getattr(self, label.name) for label in BtnLabel.op_chezmoi()}

    def _dest_dir_defaults(self) -> None:
        self.chezmoi_add = ""
        self.chezmoi_forget = ""
        self.chezmoi_destroy = ""
        if self._nd.dir_data.nested_status is False:
            self.chezmoi_apply = ""
            self.chezmoi_re_add = ""
        return

    def _unmanaged_defaults(self) -> None:
        self.chezmoi_apply = ""
        self.chezmoi_destroy = ""
        self.chezmoi_forget = ""
        self.chezmoi_re_add = ""

    def _managed_file_defaults(self) -> None:
        if self._nd.status is None:
            self.chezmoi_apply = ""
            self.chezmoi_re_add = ""
        self._exists_defaults()

    def _managed_dir_defaults(self) -> None:
        dir_data = self._nd.dir_data
        if self._nd.status is None and not dir_data.nested_status:
            self.chezmoi_apply = ""
            self.chezmoi_re_add = ""
        if (
            self._nd.status is None
            and not dir_data.nested_status
            and not dir_data.nested_un_managed
        ):
            self.chezmoi_add = ""
        self._exists_defaults()

    def _exists_defaults(self) -> None:
        if not self._nd.exists:
            self.chezmoi_add = ""
            self.chezmoi_destroy = ""
            self.chezmoi_re_add = ""


@dataclass(slots=True, frozen=True)
class ExecData:
    chezmoi_args: tuple[str, ...]
    pretty_cmd: str
    pretty_long_cmd: str


@dataclass(kw_only=True)
class InitData:
    chezmoi: str
    home_dir: Path
    pilot_mode: bool
    logs_tab_mounted: bool = False
    repo_exists: bool = False
    commits_exist: bool = False
    managed_paths: bool = False
    status_paths: bool = False
    unmanaged_paths: bool = False
    _parsed_cfg: dict[str, Any] = field(default_factory=dict[str, Any])

    async def parse_config(self, dump_config_std_out: str) -> bool:
        try:
            self._parsed_cfg = json.loads(dump_config_std_out)
            return True
        except json.JSONDecodeError:
            self._parsed_cfg = {}
            return False

    @property
    def auto_add(self) -> bool:
        return self._parsed_cfg["git"]["autoadd"]

    @property
    def auto_commit(self) -> bool:
        return self._parsed_cfg["git"]["autocommit"]

    @property
    def auto_push(self) -> bool:
        return self._parsed_cfg["git"]["autopush"]

    @property
    def dest_dir_str(self) -> str:
        return self._parsed_cfg["destDir"]

    @cached_property
    def dest_dir(self) -> Path:
        return Path(self.dest_dir_str)

    @cached_property
    def source_dir_str(self) -> str:
        return self._parsed_cfg["sourceDir"]

    @cached_property
    def source_dir(self) -> Path:
        return Path(self.source_dir_str)

    @cached_property
    def source_dir_exists(self) -> bool:
        return self.source_dir.exists()

    @cached_property
    def git_dir(self) -> Path:
        return Path(self.source_dir / ".git")

    @cached_property
    def git_index(self) -> Path:
        return Path(self.git_dir / "index")


@dataclass(slots=True)
class InteractiveData:
    btn_label: BtnLabel
    path_scope: str | None = None
    init_arg: str | None = None
    node_data: NodeData | None = None

    @property
    def verb_arg(self) -> str:
        verb_arg: str = ""
        if self.init_arg is not None:
            verb_arg = self.init_arg
        elif self.node_data is not None:
            verb_arg = str(self.node_data.path)
        return verb_arg


@dataclass(slots=True, frozen=True)
class IterDirResult:
    error: str
    dirs: dict[Path, NodeData]
    files: dict[Path, NodeData]


@dataclass(slots=True, frozen=True)
class DirData:
    nested_managed: bool
    nested_status: bool
    nested_un_managed: bool
    nested_filtered: bool
    dest_dir: bool

    @classmethod
    def for_file(cls) -> DirData:
        return cls(
            nested_managed=False,
            nested_status=False,
            nested_un_managed=False,
            nested_filtered=False,
            dest_dir=False,
        )


@dataclass(slots=True)
class NodeData:
    dir_path: bool
    exists: bool
    managed: bool
    path: Path
    status: StatusCode | None
    filtered: bool | None
    dir_data: DirData = field(default_factory=DirData.for_file)

    @property
    def path_str(self) -> str:
        return str(self.path)

    @property
    def file_path(self) -> bool:
        return not self.dir_path

    @property
    def status_path(self) -> bool:
        return self.status is not None

    @property
    def _filtered_dir(self) -> bool:
        return self.dir_path and self.filtered is True

    @property
    def _filtered_file(self) -> bool:
        return self.file_path and self.filtered is True

    @property
    def _filtered_path(self) -> bool:
        return self._filtered_dir or self._filtered_file

    def get_main_label(self, label_size: int) -> str:
        if self.dir_data.dest_dir:
            label_str = LabelStr.dest_dir
        elif self.dir_path:
            label_str = LabelStr.managed_dir if self.managed else LabelStr.un_man_dir
        else:
            label_str = LabelStr.managed_file if self.managed else LabelStr.un_man_file

        full_label = f"{label_str} {self.path}"
        if len(full_label) <= label_size or self.dir_data.dest_dir:
            return full_label

        max_path_length = label_size - len(label_str) - 5  # space, 3 dots plus os sep

        count = 0
        current_len = 0

        for part in reversed(self.path.parts):
            part_len = len(part) + 1
            if current_len + part_len > max_path_length:
                break
            current_len += part_len
            count += 1

        if count == 0:  # Fallback to full last component if even 1 part doesn't fit
            return f"{label_str} ...{os.sep}{self.path.name}"

        return f"{label_str} ...{os.sep}{Path(*self.path.parts[-count:])}"

    def include_in_tree(self, tree_name: TreeName) -> bool:
        managed_dir = self.dir_path and self.managed
        status_dir = managed_dir and self.status_path
        include_dir_for_sp_tree = status_dir or self.dir_data.nested_status

        managed_file = self.file_path and self.managed
        status_file = managed_file and self.status_path
        include_sp = status_file or include_dir_for_sp_tree

        if tree_name is TreeName.managed_sp:
            return include_sp
        if tree_name is TreeName.managed_amp:
            return self.managed
        if tree_name is TreeName.filtered_unman_sp:
            return include_sp or self.dir_data.nested_filtered or self._filtered_path
        if tree_name is TreeName.filtered_unman_amp:
            return self.managed or self.dir_data.nested_filtered or self._filtered_path
        return True
