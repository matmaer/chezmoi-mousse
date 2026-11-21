from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from textual.highlight import HighlightTheme, highlight

from chezmoi_mousse import store
from chezmoi_mousse.asyncio_process_exec import get_process_cmd_result
from chezmoi_mousse.gui.common.messages import CommandResultMsg
from chezmoi_mousse.str_enums import LogStr, ReadCmd

if TYPE_CHECKING:
    from textual.content import Content

    from chezmoi_mousse.data_types import CommandResult
    from chezmoi_mousse.gui.textual_app import ChezmoiGui
    from chezmoi_mousse.str_enums import WriteCmd

_PATH_PATTERN = re.compile(r"^diff --git a/.* b/(.*)$")


class _NoErrorHighlightTheme(HighlightTheme): ...


# Content based language guesses can be wrong, don't flag the mismatches as errors in
# the highlighting.
_NoErrorHighlightTheme.STYLES = {
    token: style
    for token, style in HighlightTheme.STYLES.items()
    if "error-muted" not in style
}


def highlight_str(to_highlight: str, file_path: Path) -> Content:
    return highlight(to_highlight, path=str(file_path), theme=_NoErrorHighlightTheme)


async def run_chezmoi_cmd(
    app: ChezmoiGui, cmd_enum: ReadCmd | WriteCmd, *, verb_arg: str | list[str] | None
) -> CommandResult:
    command_result = await get_process_cmd_result(cmd_enum, verb_arg=verb_arg)
    if app.screen.name == "splash_screen":
        if cmd_enum is ReadCmd.source_path and isinstance(verb_arg, list):
            suffix = (
                LogStr.on_managed_dirs
                if Path(verb_arg[0]).is_dir()
                else LogStr.on_managed_files
            )
            prefix_suffix = (ReadCmd.source_path.pretty_cmd, suffix)
            await app.splash_screen.write_log_msg(prefix_suffix=prefix_suffix)
        else:
            await app.splash_screen.write_log_msg(cmd_result=command_result)
    if store.init_data.init_completed is False:
        app.logs_tab.cmd_result = command_result
    app.post_message(CommandResultMsg(command_result))
    return command_result
