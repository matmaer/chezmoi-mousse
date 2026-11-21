from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from textual.content import Content
from textual.widgets import Static

from chezmoi_mousse import store, tchezmoi
from chezmoi_mousse.data_types import CommandResult
from chezmoi_mousse.gui.common import widget_factory
from chezmoi_mousse.str_enums import (
    AssertStr,
    BtnLabel,
    ColorVar as Cv,
    LogStr,
    ReadCmd,
    StatusCode as Sc,
)

if TYPE_CHECKING:
    from chezmoi_mousse.data_types import NodeData
    from chezmoi_mousse.gui.textual_app import ChezmoiGui


type DryDefaultsDict = dict[BtnLabel, str | None]
type PathDryDict = dict[Path, dict[BtnLabel, str]]
type StatusDict = dict[Path, Sc]


__all__ = ["CachedCommands", "DryDefaultsDict"]


@dataclass(slots=True)
class DryResults:
    _nd: NodeData
    is_complete: bool = False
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
    def btn_dict(self) -> DryDefaultsDict:
        self.is_complete = None not in (
            self.chezmoi_add,
            self.chezmoi_apply,
            self.chezmoi_destroy,
            self.chezmoi_forget,
            self.chezmoi_re_add,
        )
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


@dataclass(slots=True)
class CachedCommands:
    _app: ChezmoiGui
    _complete_dicts: dict[Path, dict[BtnLabel, str]] = field(
        default_factory=dict[Path, dict[BtnLabel, str]]
    )
    _dry_defaults: dict[Path, DryResults] = field(
        default_factory=dict[Path, DryResults]
    )
    _git_log_results: dict[str, CommandResult] = field(
        default_factory=dict[str, CommandResult]
    )
    _source_paths: dict[Path, Path | None] = field(
        default_factory=dict[Path, Path | None]
    )
    _file_content: dict[Path, Content] = field(default_factory=dict[Path, Content])
    _git_diff_results: dict[str, list[Static]] = field(
        default_factory=dict[str, list[Static]]
    )
    _git_diff_reverse_results: dict[str, list[Static]] = field(
        default_factory=dict[str, list[Static]]
    )
    managed_dirs: set[Path] = field(default_factory=set[Path])
    managed_files: set[Path] = field(default_factory=set[Path])
    status_dirs: StatusDict = field(default_factory=dict[Path, Sc])
    status_files: StatusDict = field(default_factory=dict[Path, Sc])
    unmanaged_dirs: set[Path] = field(default_factory=set[Path])
    unmanaged_files: set[Path] = field(default_factory=set[Path])

    @classmethod
    async def create(
        cls, app: ChezmoiGui, node_dict: dict[Path, NodeData]
    ) -> CachedCommands:
        start = LogStr.create_cache.start
        await app.logs_tab.mount_in_log(start, Cv.accent_darken_3)
        instance = cls(_app=app)
        await instance._init_dry_defaults(node_dict)
        await instance._warm_top_level_cache(app, node_dict)
        await app.logs_tab.mount_in_log(LogStr.create_cache.end, Cv.accent_darken_3)
        return instance

    async def _init_dry_defaults(self, node_dict: dict[Path, NodeData]) -> None:
        for path, nd in node_dict.items():
            dry_defaults = DryResults(_nd=nd)
            self._dry_defaults[path] = dry_defaults
            if dry_defaults.is_complete:
                self._complete_dicts[path] = {
                    label: getattr(dry_defaults, label.name)
                    for label in BtnLabel.op_chezmoi()
                }

    async def _warm_top_level_cache(
        self, app: ChezmoiGui, node_dict: dict[Path, NodeData]
    ) -> None:
        dest_dir = store.init_data.dest_dir
        to_warm: list[NodeData] = [node_dict[dest_dir]]
        to_warm.extend(
            [nd for p, nd in node_dict.items() if nd.managed and p.parent == dest_dir]
        )

        async def warm_node(nd: NodeData) -> None:
            await self.get_dry_results(nd)
            if nd.dir_data.dest_dir:
                await self.get_git_log(None)
            else:
                source_path = await self.get_source_path(nd.path)
                if source_path is not None:
                    await self.get_git_log(str(source_path))
            if nd.managed and nd.file_path:
                await self.get_file_content(nd.path, exists=nd.exists)

        workers = [
            app.run_worker(
                warm_node(nd),
                description=f"warm_{nd.path.name}",
                group="warm_cache_workers",
                exit_on_error=False,
            )
            for nd in to_warm
        ]
        await app.workers.wait_for_complete(workers)

    async def get_dry_results(self, nd: NodeData) -> dict[BtnLabel, str]:

        if nd.path not in self._dry_defaults:
            defaults = DryResults(_nd=nd)
            self._dry_defaults[nd.path] = defaults
            if defaults.is_complete:
                btn_dict = defaults.btn_dict
                complete = {k: v for k, v in btn_dict.items() if v is not None}
                assert len(complete.keys()) == len(btn_dict.keys()), (
                    AssertStr.dry_results_incomplete
                )
                self._complete_dicts[nd.path] = complete

        if nd.path in self._complete_dicts:
            return self._complete_dicts[nd.path]

        path_arg = None if nd.dir_data.dest_dir else str(nd.path)
        new_result = await self._app.collect_chezmoi_paths_in_scope(
            path_arg, self._dry_defaults[nd.path].btn_dict
        )

        self._complete_dicts[nd.path] = new_result
        return new_result

    async def get_source_path(self, target: Path) -> Path | None:
        if target in self._source_paths:
            return self._source_paths[target]

        cr = await self._app.run_chezmoi_and_log(ReadCmd.source_path, str(target))
        source_path = (
            Path(cr.out_list[0]) if cr.returncode == 0 and cr.out_list else None
        )
        self._source_paths[target] = source_path
        return source_path

    async def get_git_log(self, path: str | None) -> CommandResult:
        store_path = store.init_data.dest_dir_str if path is None else path

        if store_path in self._git_log_results:
            return self._git_log_results[store_path]

        new_result = await self._app.run_chezmoi_and_log(ReadCmd.git_log, path)
        self._git_log_results[store_path] = new_result
        return new_result

    async def get_git_diff(self, path: str | None, *, reverse: bool) -> list[Static]:
        store_path: str = store.init_data.dest_dir_str if path is None else path
        cache = self._git_diff_reverse_results if reverse else self._git_diff_results
        if store_path in cache:
            return cache[store_path]
        cmd_enum = ReadCmd.diff_reverse if reverse else ReadCmd.diff
        new_result: CommandResult = await self._app.run_chezmoi_and_log(cmd_enum, path)
        cache[store_path] = widget_factory.diff_lines(new_result.std_out)
        return cache[store_path]

    async def get_file_content(self, path: Path, *, exists: bool) -> Content:
        if path in self._file_content:
            return self._file_content[path]

        raw = "File is empty or contains only whitespace"
        if not exists:
            cmd_result = await self._app.run_chezmoi_and_log(ReadCmd.cat, str(path))
            if cmd_result.returncode != 0:
                raw = cmd_result.std_err
            elif cmd_result.std_out.strip():
                raw = cmd_result.std_out
        else:
            max_chars = 500000
            limit_line = f"\n--- Read file limited to {max_chars} characters ---"
            if path.is_dir():
                raw = f"Trying to get file contents for a directory: {path}"
            else:
                try:
                    with path.open("r", encoding="utf-8") as f:
                        txt = f.read(max_chars + 2)
                except (PermissionError, OSError, UnicodeDecodeError) as e:
                    txt = str(e)
                if txt.strip():
                    raw = txt + limit_line if len(txt) > max_chars else txt

        self._file_content[path] = tchezmoi.highlight_str(raw, path)
        return self._file_content[path]
