"""Contains only frozen classes."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

from chezmoi_mousse.str_enums import BtnLabel, WriteCmd

if TYPE_CHECKING:
    from chezmoi_mousse.str_enums import ReadCmd, StatusCode, StatusCode as Sc


__all__ = [
    "CommandResult",
    "DirData",
    "DynamicCmd",
    "ExecData",
    "IterDirResult",
    "ManagedCommands",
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
class DirData:
    is_dest_dir: bool
    extended_dir_children: set[Path]
    extended_file_children: set[Path]
    filtered_dir_children: set[Path]
    filtered_file_children: set[Path]
    has_nested_managed: bool
    has_nested_status: bool

    @classmethod
    def for_file(cls) -> DirData:
        return cls(
            is_dest_dir=False,
            extended_dir_children=set(),
            extended_file_children=set(),
            filtered_dir_children=set(),
            filtered_file_children=set(),
            has_nested_managed=False,
            has_nested_status=False,
        )

    @property
    def has_no_nested_status(self) -> bool:
        return not self.has_nested_status

    @property
    def has_nested_filtered(self) -> bool:
        return bool(self.filtered_dir_children or self.filtered_file_children)

    @property
    def has_nested_extended(self) -> bool:
        return bool(self.extended_dir_children or self.extended_file_children)

    @property
    def has_nested_un_managed(self) -> bool:
        return bool(
            self.extended_dir_children
            or self.extended_file_children
            or self.filtered_dir_children
            or self.filtered_file_children
        )

    @property
    def has_no_nested_un_managed(self) -> bool:
        return not self.has_nested_un_managed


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


@dataclass(slots=True, frozen=True)
class ExecData:
    chezmoi_args: tuple[str, ...]
    pretty_cmd: str
    pretty_long_cmd: str


@dataclass(slots=True, frozen=True)
class IterDirResult:
    error: str
    dirs: dict[Path, NodeData]
    files: dict[Path, NodeData]


@dataclass(slots=True, frozen=True, kw_only=True)
class ManagedCommands:
    managed_dirs: set[Path]
    managed_files: set[Path]
    status_files: dict[Path, Sc]
    status_dirs: dict[Path, Sc]
    unmanaged_files: set[Path]
    unmanaged_dirs: set[Path]


@dataclass(frozen=True, kw_only=True)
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
    def has_status(self) -> bool:
        return self.status is not None

    @property
    def has_no_status(self) -> bool:
        return self.status is None

    @cached_property
    def default_btn_dict(self) -> dict[BtnLabel, str | None]:
        btn_dict: dict[BtnLabel, str | None] = {
            BtnLabel.chezmoi_add: None,
            BtnLabel.chezmoi_apply: None,
            BtnLabel.chezmoi_destroy: None,
            BtnLabel.chezmoi_forget: None,
            BtnLabel.chezmoi_re_add: None,
        }
        if not self.managed:
            btn_dict.update(
                {
                    BtnLabel.chezmoi_apply: "",
                    BtnLabel.chezmoi_forget: "",
                    BtnLabel.chezmoi_destroy: "",
                    BtnLabel.chezmoi_re_add: "",
                }
            )
            if self.dir_data.is_dest_dir or self.dir_data.has_no_nested_un_managed:
                btn_dict.update({BtnLabel.chezmoi_add: ""})

        elif self.managed and self.file_path:
            btn_dict.update({BtnLabel.chezmoi_add: ""})
            if not self.has_status:
                btn_dict.update(
                    {BtnLabel.chezmoi_apply: "", BtnLabel.chezmoi_re_add: ""}
                )

        elif self.managed and self.dir_path:
            dir_data = self.dir_data
            if self.has_no_status and dir_data.has_no_nested_status:
                btn_dict.update(
                    {BtnLabel.chezmoi_apply: "", BtnLabel.chezmoi_re_add: ""}
                )
            if self.dir_data.has_no_nested_un_managed:
                btn_dict.update({BtnLabel.chezmoi_add: ""})

        # the same for any NodeData instance
        if not self.exists:
            btn_dict.update(
                {
                    BtnLabel.chezmoi_add: "",
                    BtnLabel.chezmoi_destroy: "",
                    BtnLabel.chezmoi_re_add: "",
                }
            )

        return btn_dict
