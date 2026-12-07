from __future__ import annotations

import os
import shutil
import sys
import tempfile
import traceback
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING

from chezmoi_mousse.app_ids import AppIds
from chezmoi_mousse.chezmoi_paths import CmPathChanges
from chezmoi_mousse.core.models import DumpConfig
from chezmoi_mousse.str_enums import BtnLabel

if TYPE_CHECKING:
    from chezmoi_mousse.chezmoi_paths import ChezmoiTreePaths
    from chezmoi_mousse.core.models import InitData

HOME_DIR: Path = Path.home()
IN_CHEZMOI_SUBSHELL: bool = os.environ.get("CHEZMOI_SUBSHELL") == "1"
PILOT_MODE: bool = "--pilot-mode" in sys.argv
TEMP_DIR: str = tempfile.gettempdir()

WHICH_CHEZMOI = shutil.which("chezmoi")
WHICH_GIT = shutil.which("git")


cm_paths: ChezmoiTreePaths
cm_changes: CmPathChanges
cfg_dmp: DumpConfig
init_data: InitData

op_ids = AppIds(BtnLabel.operate)
config_ids = AppIds(BtnLabel.config)
debug_ids = AppIds(BtnLabel.debug)


@cache
def temp_dir_path() -> Path:
    return Path(TEMP_DIR)


async def store_dump_config(dump_config_stdout: str) -> None:
    global cfg_dmp
    cfg_dmp = DumpConfig(_dump_config_std_out=dump_config_stdout)


_first_change_calculation: bool = True


async def store_new_tree_paths(new_tree_paths: ChezmoiTreePaths) -> None:
    global cm_paths
    global cm_changes
    global _first_change_calculation

    old_tree_paths = new_tree_paths if _first_change_calculation else cm_paths
    new_tree_paths.reload_un_man_children(old_tree_paths)
    new_tree_paths.reuse_unchanged_node_data(old_tree_paths)
    cm_changes = CmPathChanges(
        _old_tree_paths=old_tree_paths, _new_tree_paths=new_tree_paths
    )
    _first_change_calculation = False
    cm_paths = new_tree_paths


def save_stacktrace() -> None:
    st_dir: Path | None = None
    try:
        st_dir = temp_dir_path() / "chezmoi_mousse_stacktraces"
        st_dir.mkdir(exist_ok=True)
    except OSError:
        pass
    if st_dir is None:
        return
    log_name = f"{datetime.now().strftime('%Y%m%d_%Hh_%Mm_%Ss')}.log"
    to_write = traceback.format_exc().strip()
    new_log_path = st_dir / log_name
    with new_log_path.open("a") as f:
        f.write(to_write)
    _cleanup_logs(st_dir)


def _cleanup_logs(st_dir: Path) -> None:
    all_logs = [p for p in st_dir.glob("*.log") if p.is_file()]
    current_logs = [p for p in all_logs if not p.name.startswith("backup_")]
    # clean up old logs
    if current_logs and len(current_logs) > 1:
        sorted_logs = sorted(current_logs, key=lambda p: p.name, reverse=True)
        to_delete = sorted_logs[1:]
        for old_log in to_delete:
            old_log.unlink(missing_ok=True)
            current_logs.remove(old_log)

    # clean up backups
    backup_logs = [p for p in all_logs if p.name.startswith("backup_")]
    if len(backup_logs) > 5:
        backup_logs = sorted(backup_logs, key=lambda p: p.name, reverse=True)
        to_delete = backup_logs[5:]
        for bu_path in to_delete:
            bu_path.unlink(missing_ok=True)
