from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

from textual.content import Content
from textual.highlight import HighlightTheme, highlight

from chezmoi_mousse import store
from chezmoi_mousse.asyncio_process_exec import (
    create_interactive_process,
    get_process_cmd_result,
)
from chezmoi_mousse.gui.common.messages import CommandResultMsg
from chezmoi_mousse.str_enums import LogStr, ReadCmd, WriteCmd

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from chezmoi_mousse.data_types import CommandResult
    from chezmoi_mousse.gui.textual_app import ChezmoiGui

_PATH_PATTERN = re.compile(r"^diff --git a/.* b/(.*)$")


class _NoErrorHighlightTheme(HighlightTheme): ...


# Content based language guesses can be wrong, don't flag the mismatches as errors in
# the highlighting.
_NoErrorHighlightTheme.STYLES = {
    token: style
    for token, style in HighlightTheme.STYLES.items()
    if "error-muted" not in style
}


def _highlight_str(to_highlight: str, file_path: Path) -> Content:
    return highlight(to_highlight, path=str(file_path), theme=_NoErrorHighlightTheme)


async def run_chezmoi_cmd(
    app: ChezmoiGui, cmd_enum: ReadCmd | WriteCmd, *, verb_arg: str | list[str] | None
) -> CommandResult:
    chezmoi_args: tuple[str, ...] | None = None
    if cmd_enum is not ReadCmd.source_path and isinstance(verb_arg, list):
        raise ValueError(
            f"Passing verb args as strings is only allowed for "
            f"{ReadCmd.source_path.pretty_cmd}"
        )

    if isinstance(verb_arg, list):
        chezmoi_args = (*cmd_enum.value, *verb_arg)
    elif isinstance(verb_arg, str) and verb_arg != "":
        chezmoi_args = (*cmd_enum.value, verb_arg)
    elif verb_arg is None or verb_arg == "":
        chezmoi_args = (*cmd_enum.value,)

    command_result = await get_process_cmd_result(
        chezmoi_args, cmd_enum=cmd_enum, verb_arg=verb_arg
    )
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
    if app.init_phase is False:
        app.logs_tab.cmd_result = command_result
    app.post_message(CommandResultMsg(command_result))
    return command_result


def get_highlighted_file_contents(file_path: Path) -> Content:
    if file_path.is_dir():
        raise ValueError(f"Trying to get file contents for a directory: {file_path}")
    try:
        max_chars = 500000
        with file_path.open("r", encoding="utf-8") as f:
            # Over-read by 1 char to test truncation in 1 I/O btn_label
            data = f.read(max_chars + 1)
        truncated = len(data) > max_chars
        f_contents = data[:max_chars]
        if not f_contents.strip():
            f_contents = "File is empty or contains only whitespace"
        elif truncated:
            f_contents += f"\n--- Read file limited to {max_chars} characters ---"
    except (PermissionError, OSError, UnicodeDecodeError) as e:
        return Content(str(e))
    return _highlight_str(f_contents, file_path)


async def get_highlighted_chezmoi_cat_output(
    app: ChezmoiGui, *, file_path: Path
) -> Content:
    cmd_result = await run_chezmoi_cmd(app, ReadCmd.cat, verb_arg=str(file_path))
    f_contents = cmd_result.std_out
    if not f_contents.strip():
        return Content("File is empty or contains only whitespace")
    return _highlight_str(f_contents, file_path)


async def run_chezmoi_interactive(
    cmd_enum: WriteCmd,
    verb_arg: Path | list[str] | None,
    prompt_handler: Callable[[str, list[str], str], Awaitable[str]],
    output_handler: Callable[[str], Awaitable[None]],
) -> CommandResult:
    chezmoi_args: tuple[str, ...] | None = None
    if cmd_enum in (WriteCmd.add, WriteCmd.destroy, WriteCmd.forget) and (
        verb_arg is None or verb_arg == store.cfg.dest_dir
    ):
        raise ValueError(f"{cmd_enum.pretty_cmd} cannot run on the dest dir.")
    if isinstance(verb_arg, list):
        chezmoi_args = (*cmd_enum.value, *verb_arg)
    elif verb_arg is None or verb_arg == store.cfg.dest_dir:
        chezmoi_args = (*cmd_enum.value,)
    else:
        chezmoi_args = (*cmd_enum.value, str(verb_arg))
    return await create_interactive_process(
        chezmoi_args, prompt_handler, output_handler, cmd_enum=cmd_enum, verb_arg=""
    )
