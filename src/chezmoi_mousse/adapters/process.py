from __future__ import annotations

import asyncio
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
from contextlib import asynccontextmanager, suppress
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING

from chezmoi_mousse import store
from chezmoi_mousse.core.models import CommandResult, ExecData
from chezmoi_mousse.core.str_enums import Crash
from chezmoi_mousse.str_enums import ReadCmd, Settings, WriteCmd

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Awaitable, Callable

    from chezmoi_mousse.core.models import DynamicCmd


# e.g. "Apply .foo (diff/yes/no/all/quit)? "
_CHOICE_PROMPT_RE = re.compile(r"\(([^()]*)\)\? \Z")

__all__ = ["create_interactive_process", "get_process_cmd_result"]


@cache
def _chezmoi_program() -> str:
    if store.WHICH_CHEZMOI is None:
        raise RuntimeError(Crash.no_chezmoi_cmd)
    else:
        return store.WHICH_CHEZMOI


def _assert_verb_arg(
    cmd_enum: ReadCmd | WriteCmd | DynamicCmd, verb_arg: str | list[str] | None
) -> None:
    error_prefix = f"Command {cmd_enum.name}, argument {verb_arg}:"
    if verb_arg is not None:
        msg = f"{error_prefix} {Crash.dest_dir_arg}"
        if isinstance(verb_arg, str):
            assert Path(verb_arg) != store.cfg_dmp.dest_dir, msg
        else:
            assert all(Path(p) != store.cfg_dmp.dest_dir for p in verb_arg), msg
    if cmd_enum in (
        ReadCmd.cat_config,
        ReadCmd.cm_commits_exist,
        ReadCmd.doctor,
        ReadCmd.dump_config,
        ReadCmd.git_remote,
        ReadCmd.ignored,
        ReadCmd.template_data,
        *ReadCmd.managed_commands(),
        WriteCmd.purge,
    ):
        assert verb_arg is None, f"{error_prefix} {Crash.none_arg}"
    elif cmd_enum in (
        ReadCmd.cat,
        ReadCmd.diff_reverse,
        ReadCmd.diff,
        WriteCmd.destroy,
        WriteCmd.dry_destroy,
        WriteCmd.dry_forget,
        WriteCmd.forget,
        WriteCmd.init_repo,
    ):
        assert isinstance(verb_arg, str), f"{error_prefix} {Crash.str_arg}"
    elif cmd_enum in (
        ReadCmd.cm_repo_exists,
        ReadCmd.git_log,
        ReadCmd.source_path,
        WriteCmd.apply,
        WriteCmd.dry_apply,
        WriteCmd.dry_re_add,
        WriteCmd.init_repo,
        WriteCmd.init,
        WriteCmd.re_add,
    ):
        valid = verb_arg is None or isinstance(verb_arg, str)
        assert valid, f"{error_prefix} {Crash.str_or_none_arg}"
    elif cmd_enum in (WriteCmd.add, WriteCmd.dry_add):
        msg = f"{error_prefix} {Crash.str_or_none_arg}"
        assert isinstance(verb_arg, (str, list)), msg


@cache
def _get_relative_path_str(path: Path) -> str:
    assert path.is_absolute(), Crash.path_not_absolute
    if path.is_relative_to(store.cfg_dmp.source_dir):
        # first check if the path is relative to the source directory, as it's a child
        # of the dest_dir
        return str(path.relative_to(store.cfg_dmp.source_dir))
    return str(path.relative_to(store.cfg_dmp.dest_dir))


def _create_exec_data(
    cmd_enum: ReadCmd | WriteCmd | DynamicCmd, verb_arg: str | list[str] | None
) -> ExecData:

    _assert_verb_arg(cmd_enum, verb_arg)

    chezmoi_args: tuple[str, ...] = tuple(cmd_enum.value)
    pretty_long_cmd: str = cmd_enum.long_pretty_cmd
    pretty_cmd: str = cmd_enum.pretty_cmd
    cm_arg: tuple[str, ...] = ()
    pretty_arg: str | None = None
    pretty_long_arg: str | None = None

    if isinstance(verb_arg, str):
        cm_arg = (verb_arg,)
        if cmd_enum is WriteCmd.init:
            pretty_arg = pretty_long_arg = verb_arg
        else:
            pretty_arg = _get_relative_path_str(Path(verb_arg))
            pretty_long_arg = verb_arg
    elif isinstance(verb_arg, list):
        cm_arg = tuple(verb_arg)
        path_objects: list[Path] = [Path(p) for p in verb_arg]
        pretty_arg = str([_get_relative_path_str(p) for p in path_objects])
        pretty_long_arg = str(verb_arg)

    if verb_arg is not None:
        chezmoi_args += cm_arg
        pretty_cmd += f" {pretty_arg}"
        pretty_long_cmd += f" {pretty_long_arg}"

    return ExecData(
        chezmoi_args=chezmoi_args,
        pretty_cmd=pretty_cmd,
        pretty_long_cmd=pretty_long_cmd,
    )


async def get_process_cmd_result(
    cmd_enum: ReadCmd | WriteCmd | DynamicCmd, verb_arg: str | list[str] | None = None
) -> CommandResult:
    if cmd_enum in WriteCmd.dry_commands():
        raise ValueError(f"{cmd_enum}: {Crash.process_exec_invalid_enum}")
    exec_data = _create_exec_data(cmd_enum, verb_arg)

    async with _managed_process(
        exec_data.chezmoi_args, use_isolated_index=False
    ) as process:
        try:
            async with asyncio.timeout(Settings.inactive_timeout.value):
                stdout_bytes, stderr_bytes = await process.communicate()
        except TimeoutError as time_out_error:
            raise subprocess.TimeoutExpired(
                cmd=_chezmoi_program(), timeout=Settings.inactive_timeout.value
            ) from time_out_error

    std_out = (stdout_bytes or b"").decode("utf-8", errors="replace")
    std_err = (stderr_bytes or b"").decode("utf-8", errors="replace")
    assert process.returncode is not None, Crash.process_not_returned
    return CommandResult(
        cmd_enum=cmd_enum,
        long_cmd=exec_data.pretty_long_cmd,
        pretty_cmd=exec_data.pretty_cmd,
        returncode=process.returncode,
        std_err=std_err.strip(),
        std_out=std_out.strip(),
        time_stamp=f"{datetime.now().strftime('%H:%M:%S')}",
        verb_arg=verb_arg,
    )


@asynccontextmanager
async def _managed_process(
    chezmoi_args: tuple[str, ...], use_isolated_index: bool = False
) -> AsyncGenerator[asyncio.subprocess.Process]:
    env_vars: dict[str, str] | None = None
    temp_index_path: Path | None = None
    try:
        # Parallel scope checks must not compete for the real Git index.
        if use_isolated_index and store.cfg_dmp.git_index.exists():
            with tempfile.NamedTemporaryFile(
                prefix="cm_git_idx", delete=False
            ) as tmp_file:
                temp_index_path = Path(tmp_file.name)
            shutil.copyfile(store.cfg_dmp.git_index, temp_index_path)
            env_vars = os.environ.copy()
            env_vars["GIT_INDEX_FILE"] = str(temp_index_path)
        process = await asyncio.create_subprocess_exec(
            _chezmoi_program(),
            *chezmoi_args,
            env=env_vars,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            yield process
        finally:
            await _stop_process(process)
    finally:
        if temp_index_path is not None:
            temp_index_path.unlink(missing_ok=True)
            Path(f"{temp_index_path}.lock").unlink(missing_ok=True)


async def _stop_process(process: asyncio.subprocess.Process) -> None:
    """SIGTERM first, SIGKILL if the process hasn't exited after 2 seconds."""
    if process.returncode is not None:
        return
    with suppress(ProcessLookupError):
        process.send_signal(signal.SIGTERM)
    try:
        await asyncio.wait_for(process.wait(), timeout=Settings.sigterm_timeout.value)
    except TimeoutError:
        with suppress(ProcessLookupError):
            process.kill()
        await process.wait()


async def create_interactive_process(
    cmd_enum: WriteCmd | DynamicCmd,
    verb_arg: str | list[str] | None,
    prompt_handler: Callable[[str, list[str], str], Awaitable[str]],
    output_handler: Callable[[str], Awaitable[None]],
) -> CommandResult:
    read_timeout: float = 0.05
    interactive_approved = False

    exec_data = _create_exec_data(cmd_enum=cmd_enum, verb_arg=verb_arg)
    async with _managed_process(
        exec_data.chezmoi_args, use_isolated_index=cmd_enum in WriteCmd.dry_commands()
    ) as process:
        pipe_stdout = process.stdout
        pipe_stdin = process.stdin
        pipe_stderr = process.stderr
        assert pipe_stdout is not None, Crash.process_stdout_is_none
        assert pipe_stdin is not None, Crash.process_stdin_is_none
        assert pipe_stderr is not None, Crash.process_stderr_is_none

        buffer = b""
        stdout_chunks: list[bytes] = []
        stderr_chunks: list[bytes] = []
        displayed_stderr_chunks = 0
        last_activity = time.monotonic()
        timed_out = False

        async def read_stderr() -> None:
            nonlocal last_activity
            while stderr_chunk := await pipe_stderr.read(1024):
                stderr_chunks.append(stderr_chunk)
                last_activity = time.monotonic()

        async with asyncio.TaskGroup() as task_group:
            task_group.create_task(read_stderr())

            while not pipe_stdout.at_eof():
                try:
                    raw_chunk = await asyncio.wait_for(
                        pipe_stdout.read(1024), timeout=read_timeout
                    )
                except TimeoutError:
                    if (
                        time.monotonic() - last_activity
                        > Settings.inactive_timeout.value
                    ):
                        timed_out = True
                        break

                    decoded_buffer = buffer.decode("utf-8", errors="replace")
                    prompt_match = _CHOICE_PROMPT_RE.search(decoded_buffer)
                    if prompt_match is None:
                        continue
                    prompt_options = prompt_match.group(1).split("/")
                    output_before_prompt, separator, prompt_question = decoded_buffer[
                        : prompt_match.start()
                    ].rpartition("\n")
                    pending_stderr = b"".join(
                        stderr_chunks[displayed_stderr_chunks:]
                    ).decode("utf-8", errors="replace")
                    displayed_stderr_chunks = len(stderr_chunks)
                    if pending_stderr:
                        await output_handler(pending_stderr)
                    buffer = b""
                    user_choice = await prompt_handler(
                        prompt_question.strip(),
                        prompt_options,
                        output_before_prompt + separator,
                    )
                    pipe_stdin.write(f"{user_choice}\n".encode())
                    await pipe_stdin.drain()
                    stdout_chunks.append(b"\n")
                    last_activity = time.monotonic()
                    continue

                if not raw_chunk:
                    break

                last_activity = time.monotonic()
                stdout_chunks.append(raw_chunk)
                buffer += raw_chunk

            if timed_out:
                await _stop_process(process)
            returncode = await process.wait()

        remaining_output = buffer.decode("utf-8", errors="replace") + b"".join(
            stderr_chunks[displayed_stderr_chunks:]
        ).decode("utf-8", errors="replace")
        if remaining_output:
            await output_handler(remaining_output)
        std_err = b"".join(stderr_chunks).decode("utf-8", errors="replace")
        if timed_out:
            msg = f"Chezmoi inactive for {Settings.inactive_timeout.value} seconds."
            std_err = f"{std_err}\n{msg}"
        return CommandResult(
            cmd_enum=cmd_enum,
            interactive_approved=interactive_approved,
            long_cmd=exec_data.pretty_long_cmd,
            pretty_cmd=exec_data.pretty_cmd,
            returncode=returncode,
            std_err=std_err.strip(),
            std_out=b"".join(stdout_chunks).decode("utf-8", errors="replace").strip(),
            time_stamp=f"{datetime.now().strftime('%H:%M:%S')}",
            verb_arg=verb_arg,
        )
