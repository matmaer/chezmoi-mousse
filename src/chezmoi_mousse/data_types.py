from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any

from chezmoi_mousse.str_enums import AssertStr, BtnLabel, LabelStr, WriteCmd

if TYPE_CHECKING:
    from chezmoi_mousse.str_enums import ReadCmd, StatusCode, TreeName


__all__ = [
    "CommandResult",
    "DirData",
    "DryDefaults",
    "DynamicCmd",
    "ExecData",
    "InitData",
    "InteractiveData",
    "IterDirResult",
    "NodeData",
]


@dataclass(slots=True, frozen=True, kw_only=True)
class CommandResult:
    cmd_enum: WriteCmd | ReadCmd | DynamicCmd
    long_cmd: str
    pretty_cmd: str
    returncode: int | None
    verb_arg: str | list[str] | None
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

    @property
    def path_name(self) -> str | None:
        if not isinstance(self.verb_arg, str):
            return
        path = Path(self.verb_arg)
        if path.name in self.long_cmd:
            return path.name


@dataclass(slots=True, frozen=True)
class DynamicCmd:
    global_flags: tuple[str, ...]
    verb: str
    verb_flags: tuple[str, ...]

    @property
    def name(self) -> str:
        return self.verb

    @property
    def value(self) -> tuple[str, ...]:
        return tuple(p for p in (*self.global_flags, self.verb, *self.verb_flags) if p)

    @property
    def pretty_cmd(self) -> str:
        cmd_name = "chezmoi"
        return " ".join((cmd_name, *self.value))

    @property
    def long_pretty_cmd(self) -> str:
        cmd_name = "chezmoi"
        return " ".join((cmd_name, *self.value))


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
    dev_mode: bool
    git: str
    home_dir: Path
    pilot_mode: bool
    commits_exist: bool = False
    logs_tab_mounted: bool = False
    managed_paths: bool = False
    repo_exists: bool = False
    status_paths: bool = False
    temp_dir: Path | None = None
    unmanaged_paths: bool = False
    chezmoi_help: CommandResult | None = None
    dump_config_std_out: CommandResult | None = None
    _parsed_cfg: dict[str, Any] = field(default_factory=dict[str, Any])

    async def parse_config(self, dump_config_std_out: str) -> bool:
        try:
            self._parsed_cfg = json.loads(dump_config_std_out)
            return True
        except json.JSONDecodeError:
            self._parsed_cfg = {}
            return False

    def get_git_cfg_dict(self, keys_to_check: list[LabelStr]) -> dict[LabelStr, bool]:
        git_cfg = self._parsed_cfg.get("git", {})
        return {LabelStr(key): bool(git_cfg.get(key)) for key in keys_to_check}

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
    tree_name: TreeName
    init_arg: str | None = None
    node_data: NodeData | None = None
    path_scope: str | None = None

    def __post_init__(self) -> None:
        assert (
            self.btn_label in BtnLabel.op_chezmoi()
            and self.path_scope is not None
            and self.node_data is not None
            and self.init_arg is None
        ) or (
            self.btn_label is BtnLabel.cm_init
            and self.path_scope is None
            and self.path_scope is None
            and self.node_data is None
        ), AssertStr.bad_value_combo

    @property
    def verb_arg(self) -> str:
        if self.btn_label is BtnLabel.cm_init:
            return self.init_arg if self.init_arg is not None else ""
        elif self.btn_label in BtnLabel.op_chezmoi() and self.node_data is not None:
            return self.node_data.path_str
        else:
            raise ValueError(AssertStr.bad_value_combo)


@dataclass(slots=True, frozen=True)
class IterDirResult:
    error: str
    dirs: dict[Path, NodeData]
    files: dict[Path, NodeData]


@dataclass(slots=True, frozen=True)
class DirData:
    dest_dir: bool
    extended_dir_children: set[Path]
    extended_file_children: set[Path]
    filtered_dir_children: set[Path]
    filtered_file_children: set[Path]
    nested_managed: bool
    nested_status: bool

    @classmethod
    def for_file(cls) -> DirData:
        return cls(
            dest_dir=False,
            extended_dir_children=set(),
            extended_file_children=set(),
            filtered_dir_children=set(),
            filtered_file_children=set(),
            nested_managed=False,
            nested_status=False,
        )

    @property
    def nested_filtered(self) -> bool:
        return bool(self.filtered_dir_children or self.filtered_file_children)

    @property
    def nested_extended(self) -> bool:
        return bool(self.extended_dir_children or self.extended_file_children)

    @property
    def nested_un_managed(self) -> bool:
        return bool(self.extended_dir_children or self.extended_file_children)


@dataclass(slots=True)
class NodeData:
    dir_path: bool
    exists: bool
    managed: bool
    path: Path
    status: StatusCode | None
    filtered: bool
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
