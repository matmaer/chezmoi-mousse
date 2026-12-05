from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from textual.content import Content

from chezmoi_mousse import store
from chezmoi_mousse.adapters import parsers
from chezmoi_mousse.adapters.parsers import ChezmoiFlags
from chezmoi_mousse.core.models import CommandResult
from chezmoi_mousse.data_types import DryDefaults
from chezmoi_mousse.str_enums import (
    BtnLabel,
    LogStr,
    ReadCmd,
    StatusCode as Sc,
    WorkerGroup,
)

if TYPE_CHECKING:
    from chezmoi_mousse.data_types import NodeData
    from chezmoi_mousse.gui.textual_app import ChezmoiGui


type PathDryDict = dict[Path, dict[BtnLabel, str]]
type StatusDict = dict[Path, Sc]


__all__ = ["CachedCommands"]


@dataclass(slots=True)
class CachedCommands:
    _app: ChezmoiGui
    _complete_dicts: dict[Path, dict[BtnLabel, str]] = field(
        default_factory=dict[Path, dict[BtnLabel, str]]
    )
    _git_log_results: dict[str, CommandResult] = field(
        default_factory=dict[str, CommandResult]
    )
    _source_paths: dict[Path, Path | None] = field(
        default_factory=dict[Path, Path | None]
    )
    _file_content: dict[Path, Content] = field(default_factory=dict[Path, Content])
    _diff: dict[Path, Content] = field(default_factory=dict[Path, Content])
    _diff_reverse: dict[Path, Content] = field(default_factory=dict[Path, Content])
    chezmoi_flags: ChezmoiFlags = field(default_factory=ChezmoiFlags)
    managed_dirs: set[Path] = field(default_factory=set[Path])
    managed_files: set[Path] = field(default_factory=set[Path])
    status_dirs: StatusDict = field(default_factory=dict[Path, Sc])
    status_files: StatusDict = field(default_factory=dict[Path, Sc])
    unmanaged_dirs: set[Path] = field(default_factory=set[Path])
    unmanaged_files: set[Path] = field(default_factory=set[Path])

    async def warm_top_level_cache(self, node_dict: dict[Path, NodeData]) -> None:
        self._app.logs_tab.mount_in_log(LogStr.warming_top_level_cache, start=True)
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
            self._app.run_worker(
                warm_node(nd),
                description=str(nd.path),
                group=WorkerGroup.warm_cache.value,
                exit_on_error=False,
            )
            for nd in to_warm
        ]
        await self._app.workers.wait_for_complete(workers)

    async def get_dry_results(self, nd: NodeData) -> dict[BtnLabel, str]:
        if nd.path in self._complete_dicts:
            return self._complete_dicts[nd.path]

        defaults = DryDefaults(_nd=nd)
        path_arg = None if nd.dir_data.dest_dir else str(nd.path)
        new_result = await self._app.collect_chezmoi_paths_in_scope(
            path_arg, defaults.btn_dict
        )

        self._complete_dicts[nd.path] = new_result
        return new_result

    def paths_in_scope(self, path: Path, op_btn: BtnLabel) -> str:
        return self._complete_dicts[path][op_btn]

    async def get_source_path(self, target: Path) -> Path | None:
        if target in self._source_paths:
            return self._source_paths[target]

        cr = await self._app.run_chezmoi(ReadCmd.source_path, str(target))
        source_path = Path(cr.std_out) if cr.returncode == 0 and cr.std_out else None
        self._source_paths[target] = source_path
        return source_path

    async def get_git_log(self, path: str | None) -> CommandResult:
        store_path = store.init_data.dest_dir_str if path is None else path

        if store_path in self._git_log_results:
            return self._git_log_results[store_path]

        new_result = await self._app.run_chezmoi(ReadCmd.git_log, path)
        self._git_log_results[store_path] = new_result
        return new_result

    async def get_chezmoi_diff(self, nd: NodeData, *, reverse: bool) -> Content:
        verb_arg = None if nd.dir_data.dest_dir else nd.path_str
        diff_content: Content = Content()
        if reverse:
            if nd.path in self._diff_reverse:
                diff_content = self._diff_reverse[nd.path]
            else:
                cr = await self._app.run_chezmoi(ReadCmd.diff_reverse, verb_arg)
                diff_content = parsers.highlight_diff(diff_str=cr.std_out)
                self._diff_reverse[nd.path] = parsers.pad_diff(diff_content, 80)
        else:
            if nd.path in self._diff:
                return self._diff[nd.path]
            else:
                cr = await self._app.run_chezmoi(ReadCmd.diff, verb_arg)
                diff_content = parsers.highlight_diff(diff_str=cr.std_out)
                self._diff[nd.path] = parsers.pad_diff(diff_content, 80)
        return diff_content

    async def get_file_content(self, path: Path, *, exists: bool) -> Content:
        if path in self._file_content:
            return self._file_content[path]

        raw = "File is empty or contains only whitespace"
        if not exists:
            cmd_result = await self._app.run_chezmoi(ReadCmd.cat, str(path))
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

        self._file_content[path] = parsers.highlight_str(raw, path)
        return self._file_content[path]
