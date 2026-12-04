from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum, StrEnum, auto

COMMAND_LINE_RE = re.compile(r"^  (?P<name>[a-z0-9-]+)\s{2,}")
FLAG_START_RE = re.compile(r"^\s*(?:-\S+,\s+)?(?P<flag>--[^\s\[=]+)(?P<type>.*)$")
DEFAULT_SUFFIX_RE = re.compile(r"^(?P<desc>.*?)\s+\(default\s+(?P<default>.+?)\)$")
DEFAULT_TRUE_RE = re.compile(r"\bdefault\s+true\b", re.IGNORECASE)

type FlagDict = dict[str, ChezmoiFlag]


class CmdKind(StrEnum):
    read = auto()
    write = auto()


class CmdMode(StrEnum):
    dry_run = auto()
    dry_run_interactive = auto()
    interactive = auto()
    non_interactive = auto()


class FlagName(StrEnum):
    apply = "--apply"
    color = "--color"
    data = "--data"
    debug = "--debug"
    dry_run = "--dry-run"
    error_on_conflict = "--error-on-conflict"
    exclude = "--exclude"
    force = "--force"
    git_lfs = "--git-lfs"
    guess_repo_url = "--guess-repo-url"
    include = "--include"
    interactive = "--interactive"
    keep_going = "--keep-going"
    less_interactive = "--less-interactive"
    mode = "--mode"
    no_pager = "--no-pager"
    no_tty = "--no-tty"
    one_shot = "--one-shot"
    path_style = "--path-style"
    progress = "--progress"
    prompt = "--prompt"
    prompt_defaults = "--prompt-defaults"
    purge = "--purge"
    recurse_submodules = "--recurse-submodules"
    recursive = "--recursive"
    reverse = "--reverse"
    secrets = "--secrets"
    skip_secrets = "--skip-secrets"
    source_path = "--source-path"
    ssh = "--ssh"
    tree = "--tree"


class FlagValue(StrEnum):
    true = auto()
    false = auto()
    file = auto()
    off = auto()

    @property
    def is_bool(self) -> bool:
        return self in (FlagValue.true, FlagValue.false)

    @property
    def to_bool(self) -> bool:
        assert self.is_bool
        return bool(self)


class GlobalBaseFlags(Enum):
    defaults = (
        f"{FlagName.color}={FlagValue.off}",
        f"{FlagName.debug}={FlagValue.false}",
        f"{FlagName.error_on_conflict}={FlagValue.false}",
        f"{FlagName.keep_going}={FlagValue.false}",
        f"{FlagName.less_interactive}={FlagValue.false}",
        f"{FlagName.mode}={FlagValue.file}",
        f"{FlagName.no_pager}={FlagValue.true}",
        f"{FlagName.no_tty}={FlagValue.true}",
        f"{FlagName.progress}={FlagValue.false}",
        f"{FlagName.skip_secrets}={FlagValue.true}",
    )


class ChezmoiVerb(StrEnum):
    add = "add"
    apply = "apply"
    cat = "cat"
    cat_config = "cat-config"
    data = "data"
    destroy = "destroy"
    diff = "diff"
    doctor = "doctor"
    dump_config = "dump-config"
    forget = "forget"
    git = "git"
    help = "help"
    ignored = "ignored"
    init = "init"
    managed = "managed"
    purge = "purge"
    re_add = "re-add"
    source_path = "source-path"
    status = "status"
    unmanaged = "unmanaged"


@dataclass(slots=True, frozen=True)
class ChezmoiFlag:
    flag_name: str
    flag_type: str
    default: str

    @property
    def kind(self) -> str:
        return "bool" if self.flag_type == "[=true|false]" else self.flag_type


@dataclass(slots=True)
class VerbData:
    verb: ChezmoiVerb
    cmd_kind: CmdKind
    flags: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    global_flags: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    base_args: tuple[str, ...] = ()

    def _has(self, flag_name: str) -> bool:
        return flag_name in self.flags or flag_name in self.global_flags

    def _bool_flag(self, flag: FlagName, *, enabled: bool) -> str | None:
        if not self._has(flag):
            return None
        parsed_flag = self.flags.get(flag) or self.global_flags.get(flag)
        target = FlagValue.true if enabled else FlagValue.false
        if parsed_flag is not None and parsed_flag.default == target:
            return None
        return f"{flag}={target}"

    def _assemble(
        self, *, interactive: bool, dry_run: bool, extra_flags: tuple[str, ...] = ()
    ) -> tuple[str, ...]:
        mode_flags = (
            self._bool_flag(FlagName.interactive, enabled=interactive),
            self._bool_flag(FlagName.force, enabled=False),
            self._bool_flag(FlagName.dry_run, enabled=dry_run),
        )
        global_part = (
            *GlobalBaseFlags.defaults.value,
            *(f for f in mode_flags if f is not None),
        )
        valid_extra = tuple(
            flag for flag in extra_flags if self._has(flag.split("=", 1)[0])
        )
        return (*global_part, self.verb.value, *self.base_args, *valid_extra)

    @property
    def non_interactive(self) -> tuple[str, ...]:
        return self._assemble(interactive=False, dry_run=False)

    @property
    def interactive(self) -> tuple[str, ...]:
        return self._assemble(interactive=True, dry_run=False)

    @property
    def dry_run(self) -> tuple[str, ...]:
        return self._assemble(interactive=False, dry_run=True)

    @property
    def dry_run_interactive(self) -> tuple[str, ...]:
        return self._assemble(interactive=True, dry_run=True)

    def with_flags(
        self, mode: CmdMode = CmdMode.non_interactive, *extra_flags: str
    ) -> tuple[str, ...]:
        interactive = mode in (CmdMode.interactive, CmdMode.dry_run_interactive)
        dry_run = mode in (CmdMode.dry_run, CmdMode.dry_run_interactive)
        return self._assemble(
            interactive=interactive, dry_run=dry_run, extra_flags=extra_flags
        )


@dataclass(slots=True)
class ChezmoiHelp:
    commands: frozenset[str] = field(default_factory=frozenset[str])
    global_flags: FlagDict = field(default_factory=dict[str, ChezmoiFlag])
    add: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.add, CmdKind.write)
    )
    apply: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.apply, CmdKind.write)
    )
    cat: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.cat, CmdKind.read)
    )
    cat_config: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.cat_config, CmdKind.read)
    )
    data: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.data, CmdKind.read)
    )
    destroy: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.destroy, CmdKind.write)
    )
    diff: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.diff, CmdKind.read)
    )
    doctor: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.doctor, CmdKind.read)
    )
    dump_config: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.dump_config, CmdKind.read)
    )
    forget: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.forget, CmdKind.write)
    )
    git: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.git, CmdKind.read)
    )
    help: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.help, CmdKind.read)
    )
    ignored: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.ignored, CmdKind.read)
    )
    init: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.init, CmdKind.write)
    )
    managed: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.managed, CmdKind.read)
    )
    purge: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.purge, CmdKind.write)
    )
    re_add: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.re_add, CmdKind.write)
    )
    source_path: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.source_path, CmdKind.read)
    )
    status: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.status, CmdKind.read)
    )
    unmanaged: VerbData = field(
        default_factory=lambda: VerbData(ChezmoiVerb.unmanaged, CmdKind.read)
    )
    other_commands: dict[str, VerbData] = field(default_factory=dict[str, VerbData])


def build_flag(flag_name: str, flag_type: str, desc: str, default: str) -> ChezmoiFlag:
    if not default and flag_type == "[=true|false]":
        default = (
            FlagValue.true.value
            if DEFAULT_TRUE_RE.search(desc)
            else FlagValue.false.value
        )
    return ChezmoiFlag(flag_name=flag_name, flag_type=flag_type, default=default)


def _section_lines(
    lines: list[str], headers: tuple[str, ...], *, stop_on_blank: bool
) -> list[str]:
    out: list[str] = []
    active = False
    for line in lines:
        if any(line == h or line.endswith(h) for h in headers):
            active = True
        elif active and not line.strip():
            if stop_on_blank:
                break
            active = False
        elif active:
            out.append(line)
    return out


def _parse_flags_from_lines(lines: list[str]) -> FlagDict:
    flags: FlagDict = {}
    for line in lines:
        left, _, right = [*re.split(r"\s{2,}", line.strip(), maxsplit=1), ""]
        m = FLAG_START_RE.match(left)
        if not m:
            continue
        dm = DEFAULT_SUFFIX_RE.match(right.strip())
        desc, default = (
            (dm.group("desc").strip(), dm.group("default").strip())
            if dm
            else (right.strip(), "")
        )
        name = m.group("flag")
        flags[name] = build_flag(name, m.group("type").strip(), desc, default)
    return flags


def parse_global_help(help_stdout: str) -> tuple[frozenset[str], FlagDict]:
    lines = help_stdout.splitlines()
    cmd_lines = _section_lines(lines, (" commands:",), stop_on_blank=False)
    commands = frozenset(
        m.group("name") for line in cmd_lines if (m := COMMAND_LINE_RE.match(line))
    )
    flag_lines = _section_lines(lines, ("Flags:",), stop_on_blank=True)
    return commands, _parse_flags_from_lines(flag_lines)


def parse_command_flags(help_stdout: str) -> FlagDict:
    flag_lines = _section_lines(
        help_stdout.splitlines(), ("Flags:",), stop_on_blank=True
    )
    return _parse_flags_from_lines(flag_lines)
