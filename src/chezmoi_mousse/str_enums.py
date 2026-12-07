from __future__ import annotations

from enum import Enum, StrEnum, auto
from functools import cached_property

__all__ = [
    "BindingAction",
    "BindingDescription",
    "BorderStr",
    "BtnLabel",
    "Chars",
    "ColorVar",
    "ContainerName",
    "Crash",
    "InteractiveStr",
    "LabelStr",
    "LogStr",
    "PathFilters",
    "ProblemChars",
    "ReadCmd",
    "Settings",
    "StatusCode",
    "Tcss",
    "TreeName",
    "UrlLibScheme",
    "ValidatorName",
    "WorkerGroup",
    "WriteCmd",
]


class Chars(StrEnum):
    collapse = "\u2194"
    expand = "\u21d5"
    lower_3_8ths_block = "\u2583"  # LOWER THREE EIGHTHS BLOCK
    radio_button = "\u2b24"  # MEDIUM BLACK CIRCLE
    record_separator = "\u001e"  # INFORMATION SEPARATOR TWO / RECORD SEPARATOR
    refresh = "\u21bb"  # CLOCKWISE OPEN CIRCLE ARROW
    unit_separator = "\u001f"  # INFORMATION SEPARATOR ONE / UNIT SEPARATOR

    @property
    def _to_int(self) -> int:
        return ord(self.value)

    @property
    def to_hex(self) -> str:
        return f"{self._to_int:02x}"


class Crash(StrEnum):
    bad_value_combo = "the value has a bad combination of values"
    dest_dir_arg = "destDir passed as an argument"
    enum_property_member = "Enum property not available for the given member"
    failed_to_parse_config = "failed to parse config"
    home_dir_remove = "trying to remove home directory, rejected"
    no_chezmoi_cmd = "trying to run chezmoi when 'which chezmoi' returned None"
    no_tree_displayed = "expected a tree to be displayed"
    none_arg = "None was passed as an argument"
    path_count_mismatch = "mismatch between all paths and node data paths"
    path_not_absolute = "path needs to be absolute, got relative path"
    process_exec_invalid_enum = "wrong enum received for process execution"
    process_not_returned = "process did not return a code"
    process_stderr_is_none = "process stderr is None"
    process_stdin_is_none = "process stdin is None"
    process_stdout_is_none = "process stdout is None"
    str_arg = "string was passed as an argument"
    str_or_none_arg = "string or None was passed as an argument"
    unexpected_none = "The value is None, which is unexpected"
    unknown_chezmoi_prompt = "unknown chezmoi prompt"


class BindingAction(StrEnum):
    toggle_context = auto()
    toggle_maximized = auto()
    toggle_tree = auto()


class BindingDescription(StrEnum):
    hide_context = "Hide Context"
    hide_tree = "Hide Tree"
    show_context = "Show Context"
    show_tree = "Show Tree"
    maximize = "Maximize"
    minimize = "Minimize"


class BorderStr(StrEnum):
    stderr = " stderr "
    stdout = " stdout "
    stderr_no_output = " stderr: no output "
    stdout_no_output = " stdout: no output "


class BtnLabel(StrEnum):
    # Main tabs
    operate = "Operate"
    interactive = "Interactive"
    config = "Config"
    logs = "Logs"
    debug = "Debug"
    init = "Init"

    # Interactive Tab
    run_command = "  Run Command  "
    history = "  History  "
    go_to_operate = "Go to Operate Tab"
    go_to_init = "Go to Init Tab"

    # Config tab flat button labels
    cat_config = "Cat Config"
    diagram = "Diagram"
    dump_config = "Config Dump"
    doctor = "Doctor"
    ignored = "Ignored"
    template_data = "Template Data"

    # Debug tab flat button labels
    debug_dev = "Dev Container"
    debug_test_paths = "Test Paths"
    debug_log = "Debug Log"
    debug_dom_nodes = "DOM Nodes"
    debug_env_vars = "Env Vars"
    debug_colors = "Colors"

    # debug tab operate buttons
    next_commit = "Next Commit"
    next_repo = "Next Repository"
    purge = "Purge"
    list_paths = "List Test Paths"
    create_paths = "Create Test Paths"
    create_diffs = "Create Diffs"
    remove_paths = "Remove Test Paths"
    log_memory = "Log Memory Usage"
    start_auto_log = "Start Auto Log"
    stop_auto_log = "Stop Auto Log"

    # Run chezmoi command buttons
    chezmoi_add = "chezmoi add"
    chezmoi_apply = "chezmoi apply"
    chezmoi_re_add = "chezmoi re-add"
    chezmoi_forget = "chezmoi forget"
    chezmoi_destroy = "chezmoi destroy"
    cm_init = "chezmoi init"

    # Tree header buttons
    dest_dir = "destDir"
    refresh = Chars.refresh
    collapse = Chars.collapse
    expand = Chars.expand

    @property
    def pane_id(self) -> str:
        return f"{self.name}_pane_id"

    @classmethod
    def op_chezmoi(cls) -> tuple[BtnLabel, ...]:
        return tuple(btn for btn in cls if btn.name.startswith("chezmoi_"))

    @classmethod
    def op_dev_cont(cls) -> tuple[BtnLabel, ...]:
        return tuple(
            btn for btn in cls if btn in (cls.next_commit, cls.next_repo, cls.purge)
        )

    @property
    def dry_cmd(self) -> WriteCmd:
        if not self.name.startswith("chezmoi_"):
            raise AttributeError(f"{self}: {Crash.enum_property_member}")
        map = {
            BtnLabel.chezmoi_add: WriteCmd.dry_add,
            BtnLabel.chezmoi_apply: WriteCmd.dry_apply,
            BtnLabel.chezmoi_re_add: WriteCmd.dry_re_add,
            BtnLabel.chezmoi_forget: WriteCmd.dry_forget,
            BtnLabel.chezmoi_destroy: WriteCmd.dry_destroy,
        }
        return map[self]

    @property
    def main_label(self) -> str:
        map = {
            BtnLabel.debug_dev: "Development Container",
            BtnLabel.debug_dom_nodes: "DOM Nodes",
            BtnLabel.debug_log: "Debug and Memory Log",
            BtnLabel.debug_env_vars: "Environment Variables",
            BtnLabel.debug_dom_nodes: "DOM Nodes",
            BtnLabel.debug_colors: "Colors from Theme and ColorVar StrEnum class",
        }
        if self not in map:
            return self.value
        return map[self]

    @property
    def write_cmd(self) -> WriteCmd:
        if not self.name.startswith("chezmoi_"):
            raise AttributeError(f"{self}: {Crash.enum_property_member}")
        map = {
            BtnLabel.chezmoi_add: WriteCmd.add,
            BtnLabel.chezmoi_apply: WriteCmd.apply,
            BtnLabel.chezmoi_destroy: WriteCmd.destroy,
            BtnLabel.chezmoi_forget: WriteCmd.forget,
            BtnLabel.chezmoi_re_add: WriteCmd.re_add,
        }
        return map[self]

    @property
    def q(self) -> str:
        return f"#{self.name}"


class ColorVar(StrEnum):
    error_muted = "error-muted"

    text = "text"
    foreground_darken_1 = "foreground-darken-1"
    foreground_darken_2 = "foreground-darken-2"
    foreground_darken_3 = "foreground-darken-3"
    secondary = "secondary"

    text_accent = "text-accent"
    accent_darken_3 = "accent-darken-3"

    error = "error"
    text_error = "text-error"

    text_primary = "text-primary"
    primary_darken_1 = "primary-darken-1"
    primary_darken_2 = "primary-darken-2"
    primary_darken_3 = "primary-darken-3"

    success = "success"
    success_darken_3 = "success-darken-3"
    text_success = "text-success"

    warning = "warning"
    text_warning = "text-warning"
    warning_lighten_3 = "warning-lighten-3"
    warning_darken_3 = "warning-darken-3"


class ContainerName(StrEnum):
    # Config tab
    doctor = auto()
    cat_config = auto()
    dump_config = auto()
    git_ignored = auto()
    template_data = auto()
    diagram = auto()

    # Debug tab
    dev_container = auto()
    test_paths = auto()
    debug_log = auto()
    dom_nodes = auto()
    env_vars = auto()
    color_vars = auto()


class LabelStr(StrEnum):
    # Config tab
    cat_config_output = "Cat Config Output"
    diagram = "Chezmoi Diagram"
    doctor_output = "Doctor Output"
    dump_config_output = "Dump Config Output"
    ignored_output = "Ignored Output"
    template_data_output = "Chezmoi Data Output"

    # Interactive tab
    select_operation = "Select an operation ->"
    no_cmd_history = "No interactive command history in this session"
    ready_to_run = "Ready To Run Command"
    quit_op = "Asked to quit the operation"
    select_all_dirs = "Select all directories"
    select_all_files = "Select all files"
    select_add_paths = "Optionally select additional paths (default is not recursive)"

    # Init tab
    init_repo = "Initialize a Chezmoi Repository"
    radio_https_mode = "https mode"
    radio_ssh_mode = "chezmoi --ssh"
    chezmoi_guess = "Chezmoi Guess"
    init_purge = "Init Purge"
    update_dest_dir = "Update the Destination Directory"
    include_data = "Include Existing Template Data"
    exclude_encrypted = "Exclude Encrypted"
    exclude_scripts = "Exclude Scripts"
    exclude_always = "Exclude Scripts that Always Run"
    exclude_symlinks = "Exclude Symbolic links"
    # Operate tab main Static label text

    dest_dir = "Destination Directory"
    managed_dir = "Managed Directory"
    managed_file = "Managed File"
    un_man_file = "Un-managed File"
    un_man_dir = "Un-managed Directory"

    # Operate tab PathInfo labels
    has_nested_status = "Has nested status"
    is_managed = "Is managed"
    has_nested_managed = "Has nested managed"
    has_nested_un_man = "Has nested un-managed"
    path_exists = "Exists on disk"
    path_has_status = "Has a status"

    # GitConfig labels
    auto_add = "autoadd"
    auto_commit = "autocommit"
    auto_push = "autopush"
    git_lfs = "lfs"

    # Operate tab blue label
    read_file_output = "Read file from disk output"
    select_file_path = "<- Select a file path to view its contents."
    select_status_path = "<- Select a path with a status to view its diff."
    no_git_log_path = "this path has no 'chezmoi git log' output"

    # Operate tab radio buttons
    radio_contents = "Contents View"
    radio_diff = "Diff View"
    radio_diff_reverse = "Diff Reverse View"
    radio_git_log = "Git Log View"
    radio_path_view = "Path Info"

    # Operate tab Switch labels
    show_unchanged = "Show Unchanged"
    show_unmanaged = "Show Unmanaged"
    extended_view = "Extended View"

    # other
    context = "Context"
    not_set = "Not Set"

    @property
    def q(self) -> str:
        return f"#{self.name}"


class LogStr(StrEnum):
    app_log_initialized = "Application log initialized"
    auto_log = "psutil is auto logging"
    auto_log_started = "auto log started"
    auto_log_stopped = "auto log stopped"
    construct_cm_paths = "Construct cm_paths"
    debug_log_initialized = "Debug log initialized"
    debug_tab_enabled = "Running textual --dev: debug tab enabled"
    dismiss_splash_screen = "dismiss SplashScreen"
    doctor_errors_found = "See the Config tab for errors"
    doctor_failed_found = "See the Config tab for failed checks"
    doctor_minor_issues = "Doctor issues are probably safe to ignore"
    doctor_no_issues = "No warnings, failed or error entries reported"
    doctor_not_set_found = "See the Config tab for commands not set"
    doctor_section = "Chezmoi doctor output"
    doctor_warnings_found = "See the Config tab for warnings"
    not_implemented = "Feature not yet implemented"
    proces_completed = "Process completed"
    start_config_tab_commands = "Start Config tab commands"
    start_managed_commands = "Start managed commands"
    warming_top_level_cache = "Start warming top-level cache"

    # Splash log strings, suffixes
    checked = auto()
    completed = auto()
    decoded = auto()
    missing = auto()
    present = auto()
    reports = auto()
    dry_run = auto()
    # skipped = auto() # noqa: ERA001
    success = auto()
    trigger = auto()


class PathFilters(Enum):
    IGNORED_DIRS = (
        ".venv",
        "trash",
        "Trash",
        "tmp",
        "Temp",
        "temp",
        ".Trash",
        "Crash Reports",
        "Recent",
    )
    EXTENDED_DIRS = (
        ".build",
        ".bundle",
        ".dart_tool",
        ".DS_Store",
        ".env",
        ".ipynb_checkpoints",
        ".mozilla",
        ".pki",
        ".ssh",
        "bin",
        "CMakeFiles",
        "DerivedData",
        "extensions",
        "go-build",
        "node_modules",
        "session-state",
        "state",
    )
    KEY_FILE_NAMES = (
        # As we don't support adding encrypted files yet, we are excluding them.
        # Common private key file names across platforms
        "id_rsa",
        "id_dsa",
        "id_ecdsa",
        "id_ed25519",
        "id_ecdsa_sk",  # FIDO/U2F ECDSA
        "id_ed25519_sk",  # FIDO/U2F Ed25519
        "identity",  # Legacy RSA1
        # Age encryption tool
        "age-key.txt",
        "keys.txt",  # common age key file name
        # Generic private key naming conventions
        "private_key",
        "privatekey",
        "priv_key",
        "privkey",
        # Terraform / cloud provider credentials
        "terraform.tfvars",  # often contains secrets
        "credentials",  # AWS credentials file pattern
        # Kubernetes
        "kubeconfig",
        # Wireguard
        "wg0.conf",  # contains PrivateKey
    )
    KEY_FILE_EXTENSIONS = (
        # Common private key file extensions
        # PuTTY private key files
        ".ppk",
        # GPG / PGP private key exports
        ".gpg",
        ".pgp",
        ".asc",
        # SSL/TLS private keys
        ".key",
        ".p12",
        ".pfx",
        # Generic private key naming conventions
        ".pem",
    )


class ProblemChars(StrEnum):
    BIDI_PDF = "\u202c"
    BIDI_RLO = "\u202e"
    COMBINING = "\u0301"
    VARSEL = "\ufe0f"
    ZWS = "\u200b"


class Settings(Enum):
    # Thresholds for filtering paths
    soft_file_size = 512 * 1024
    hard_file_size = 1024 * 1024 * 2
    soft_dir_children = 100
    hard_dir_children = 500

    # InteractiveTab timing settings
    prompt_timeout = 120  # timeout to revert to quit if a prompt is forgotten
    busy_poll_interval = 0.05  # interval to check for toggling the loading reactive
    loading_start_delay = 0.15  # delay before loading indicator starts showing
    loading_stop_delay = 0.3  # delay before loading indicator stops showing

    # asyncio vars
    inactive_timeout = 15
    sigterm_timeout = 2.0


class UrlLibScheme(StrEnum):
    https_url = "https"
    ssh_url = "ssh"


class ValidatorName(StrEnum):
    https_url = auto()
    ssh_url = auto()
    ssh_scp = auto()
    guess_https = auto()
    guess_ssh = auto()


class WorkerGroup(StrEnum):
    startup_group = "startup group"
    warm_cache = "warm cache"


class StatusCode(StrEnum):
    """
    Status pairs used for coloring and parsing, the comments are potentially not 100%
    correct and are corrected when new, uncounted for scenarios emerge or when it's
    plain wrong.
    """

    # Possible chezmoi status codes in a column
    A = auto()
    D = auto()
    M = auto()
    R = auto()
    S = "\x20"  # single space

    # TODO: We currently completely skip any status R, so currently omitted here
    # NOTE: The first column can only contain M, D or a space, so not applicable

    DA = "DA"  # Target deleted locally; apply will create/restore target file.
    DD = "DD"  # NOTE: probably impossible status pair
    DM = "DM"  # Target deleted locally; apply will create target from source.
    DS = "D\x20"  # Target deleted locally; no target apply action required.

    MA = "MA"  # Target modified outside chezmoi; apply treats path as addition.
    MD = "MD"  # Target modified outside chezmoi; apply deletes target per rules.
    MM = "MM"  # Target modified outside chezmoi; apply will modify target.
    MS = "M\x20"  # Target modified outside chezmoi; no target apply action required.

    SA = "\x20A"  # Applied target missing; apply will create/restore target file.
    SD = "\x20D"  # Applied target clean; apply will delete target per source rules.
    SM = "\x20M"  # Applied target clean; apply will modify target from source updates.


class Tcss(StrEnum):
    # Init tab
    input_field = auto()
    invalid_input = auto()
    valid_input = auto()

    # Operation tab
    operate_pane = auto()

    # Static labels
    slim_blue_label = auto()
    false_label = auto()
    green_label = auto()
    slim_green_label = auto()
    main_label = auto()
    true_label = auto()
    truth_label = auto()

    # Buttons
    current_nav_btn = auto()
    horizontal_nav_btn = auto()
    operate_btn = auto()
    prompt_btn = auto()
    tree_btn = auto()
    vertical_nav_btn = auto()

    # Common
    cmd_output = auto()
    diff_content = auto()
    empty_hatch = auto()
    flow_diagram = auto()
    info = auto()
    op_modal_collapsible = auto()
    select_all_checkbox = auto()
    splash_log = auto()
    surface = auto()

    @property
    def q(self) -> str:
        return f".{self.value}"


class TreeName(StrEnum):
    # the status trees include managed paths with a status or meta status
    managed_sp = auto()
    # the man trees includes all managed paths, with or without a status or meta status
    managed_amp = auto()
    # trees including unmanaged paths without extended paths
    filtered_unman_amp = auto()
    filtered_unman_sp = auto()
    # trees including any unmanaged path, including extended paths
    extended = auto()


##############################################
# Enums for the chezmoi command construction #
##############################################


def _get_bool_flag(flag: str, default: str | None) -> str:
    flag_name, flag_value = flag.split("=", 1)
    if flag_value == default:
        return ""
    if default == "false" and flag_value == "true":
        return flag_name
    return flag


def _flags_to_filter(flag: str, long_cmd: bool) -> bool:
    filter_always = {
        _GlobalFlag.color_off.value,
        _GlobalFlag.progress_false.value,
        _GlobalFlag.debug_false.value,
        _GlobalFlag.less_interactive_false.value,
        _GlobalFlag.no_pager_true.value,
        _GlobalFlag.source_path_false.value,
        *_ChezmoiGitArgs.global_args.value,
        *_ChezmoiGitArgs.git_log_args.value,
        _ChezmoiGitArgs.verbose.value,
    }
    filter_from_pretty_cmd = {
        _GlobalFlag.error_on_conflict_false.value,
        _GlobalFlag.no_tty_true.value,
        _GlobalFlag.skip_secrets_true.value,
        _ChezmoiGitArgs.verbose.value,
    }
    filters = filter_always if long_cmd else filter_always | filter_from_pretty_cmd
    return flag in filters


def _format_pretty_cmd(args: tuple[str, ...]) -> str:
    short_flag_map: dict[str, str] = {
        _GlobalFlag.dry_run_true: _GlobalFlag.dry_run_true.pretty_flag,
        _ChezmoiDiffFlags.reverse_true: _ChezmoiDiffFlags.reverse_true.pretty_flag,
        _ManagedFlags.include_dirs: _ManagedFlags.include_dirs.pretty_flag,
        _ManagedFlags.include_files: _ManagedFlags.include_files.pretty_flag,
    }

    # Plumbing/noise tokens that aren't key=value flags

    parts: list[str] = []
    for arg in args:
        if _flags_to_filter(arg, long_cmd=False):
            continue
        if arg in short_flag_map:
            pretty = short_flag_map[arg]
            if pretty:
                parts.append(pretty)
        elif arg.startswith("--") and arg != _ChezmoiGitArgs.option_terminator.value:
            # Drop all other global and subcommand flags
            continue
        else:
            parts.append(arg)

    verb_str = " ".join(parts)
    if "git" in verb_str and verb_str.count("--") == 1:
        # remove the option terminator
        verb_str = verb_str.replace(" --", "")
    return f"chezmoi {verb_str}"


def _format_long_pretty_cmd(args: tuple[str, ...]) -> str:
    flag_map: dict[str, str] = {f.value: f.pretty_flag for f in _GlobalFlag}
    if "init" in args:
        flag_map.update({f.value: f.pretty_flag for f in _InitFlags})
    elif "add" in args:
        flag_map.update({f.value: f.pretty_flag for f in _ChezmoiAddFlags})
    elif "diff" in args:
        flag_map.update({f.value: f.pretty_flag for f in _ChezmoiDiffFlags})
    elif any(verb in args for verb in ("managed", "status", "unmanaged")):
        flag_map.update({f.value: f.pretty_flag for f in _ManagedFlags})

    parts: list[str] = []
    for arg in args:
        if _flags_to_filter(arg, long_cmd=True):
            continue
        if arg in flag_map:
            pretty = flag_map[arg]
            if pretty:
                parts.append(pretty)
        else:
            parts.append(arg)
    return f"chezmoi {' '.join(parts)}"


class InteractiveStr(StrEnum):
    # strings parsed from chezmoi interactive prompt context
    has_conflict_str = " has changed since chezmoi last wrote it"


class _GlobalFlag(StrEnum):
    """Flags which default to false if omitted, in a separate enum for pretty command
    construction.
    """

    # Global flags (pure bool flag, default to false if omitted and
    # true if specified without an argument)
    debug_false = "--debug=false"
    dry_run_false = "--dry-run=false"
    dry_run_true = "--dry-run=true"
    error_on_conflict_false = "--error-on-conflict=false"
    force_false = "--force=false"
    force_true = "--force=true"
    interactive_false = "--interactive=false"
    interactive_true = "--interactive=true"
    keep_going_false = "--keep-going=false"
    less_interactive_false = "--less-interactive=false"
    no_pager_true = "--no-pager=true"
    no_tty_true = "--no-tty=true"
    skip_secrets_true = "--skip-secrets=true"  # NOTE: not yet supported
    source_path_false = "--source-path=false"

    # not strictly boolean flags, defaults to auto or file
    color_off = "--color=off"
    progress_false = "--progress=false"
    mode_file = "--mode=file"

    @property
    def pretty_flag(self) -> str:
        if self is _GlobalFlag.mode_file:
            return self.value
        return _get_bool_flag(self.value, "false")


class _ChezmoiGitArgs(Enum):
    option_terminator = "--"
    global_args = ("--no-pager", "--no-advice")
    verbose = "--verbose"
    _rev_parse = "rev-parse"
    _resolve_git_dir = "--resolve-git-dir"
    _HEAD = "HEAD"
    _GIT_LOG_FORMAT = (
        f"%ar%x{Chars.unit_separator.to_hex}"  # commit relative date
        f"%cn%x{Chars.unit_separator.to_hex}"  # committer name
        f"%B%x{Chars.record_separator.to_hex}"  # commit message
    )
    git_log_args = (
        "--date-order",
        f"--format={_GIT_LOG_FORMAT}",
        "--max-count=100",
        "--no-color",
        "--no-decorate",
        "--no-expand-tabs",
    )
    # GIT_DIR=/path/to/repo/.git GIT_WORK_TREE=/path/to/repo git status --porcelain
    cm_commits_exist = (option_terminator, *global_args, _rev_parse, _HEAD)
    cm_repo_exists = (option_terminator, *global_args, _rev_parse, _resolve_git_dir)
    git_log = (option_terminator, *global_args, "log", *git_log_args)
    git_remote = (option_terminator, *global_args, "remote", *verbose)


class _GlobalArgs(Enum):
    _global_defaults = (
        _GlobalFlag.color_off,
        _GlobalFlag.debug_false,
        _GlobalFlag.error_on_conflict_false,
        _GlobalFlag.keep_going_false,
        _GlobalFlag.less_interactive_false,
        _GlobalFlag.mode_file,
        _GlobalFlag.no_pager_true,
        _GlobalFlag.no_tty_true,
        _GlobalFlag.progress_false,
        _GlobalFlag.skip_secrets_true,
    )
    non_interactive = (
        *_global_defaults,
        _GlobalFlag.force_false,
        _GlobalFlag.interactive_false,
    )
    # --no-tty=true makes chezmoi prompt over stdin/stdout instead of /dev/tty
    interactive = (
        *_global_defaults,
        _GlobalFlag.force_false,
        _GlobalFlag.interactive_true,
    )
    dry_interactive = (*interactive, _GlobalFlag.dry_run_true)
    dry_init_interactive = (*non_interactive, _GlobalFlag.dry_run_true)


class _InitFlags(StrEnum):
    # booleans
    apply_false = "--apply=false"
    apply_true = "--apply=true"
    data_false = "--data=false"
    data_true = "--data=true"
    exclude = "--exclude=encrypted,scripts,always,symlinks"
    git_lfs_false = "--git-lfs=false"
    git_lfs_true = "--git-lfs=true"
    guess_repo_false = "--guess-repo-url=false"
    guess_repo_true = "--guess-repo-url=true"
    one_shot_false = "--one-shot=false"
    one_shot_true = "--one-shot=true"
    prompt_defaults_false = "--prompt-defaults=false"
    prompt_defaults_true = "--prompt-defaults=true"
    prompt_false = "--prompt=false"
    prompt_true = "--prompt=true"
    purge_binary_false = "--purge=false"
    purge_binary_true = "--purge=true"
    purge_source_dir_false = "--purge=false"
    purge_source_dir_true = "--purge=true"
    recurse_false = "--recurse-submodules=false"
    recurse_true = "--recurse-submodules=true"
    ssh_false = "--ssh=false"
    ssh_true = "--ssh=true"
    recursive_false = "--recursive=false"

    @property
    def pretty_flag(self) -> str:
        flag_name = self.value.split("=", 1)[0]
        true_by_default = ("--data", "--guess-repo-url", "--recurse-submodules")
        false_by_default = (
            "--apply",
            "--git-lfs",
            "--one-shot",
            "--prompt",
            "--prompt-defaults",
            "--purge",
            "--ssh",
            "--recursive",
        )
        if flag_name in true_by_default:
            default = "true"
        elif flag_name in false_by_default:
            default = "false"
        else:
            default = None
        return _get_bool_flag(self.value, default)


class _ManagedFlags(StrEnum):
    include_dirs = "--include=dirs"
    include_files = "--include=files"
    path_style_absolute = "--path-style=absolute"
    recursive_false = "--recursive=false"
    recursive_true = "--recursive=true"
    tree_true = "--tree=true"
    tree_false = "--tree=false"

    @property
    def pretty_flag(self) -> str:
        if self is _ManagedFlags.path_style_absolute:
            return ""
        flag_name = self.value.split("=", 1)[0]
        if flag_name == "--recursive":
            return _get_bool_flag(self.value, "true")
        if flag_name == "--tree":
            return _get_bool_flag(self.value, "false")
        return self.value


class _ChezmoiAddFlags(StrEnum):
    recursive_false = "--recursive=false"
    recursive_true = "--recursive=true"
    prompt_false = "--prompt=false"
    prompt_true = "--prompt=true"
    secrets_error = "--secrets=error"

    @property
    def pretty_flag(self) -> str:
        flag_name = self.value.split("=", 1)[0]
        if flag_name == "--secrets":
            return ""
        default = "false" if flag_name == "--prompt" else "true"
        return _get_bool_flag(self.value, default)


class _ChezmoiDiffFlags(StrEnum):
    reverse_true = "--reverse=true"
    reverse_false = "--reverse=false"

    @property
    def pretty_flag(self) -> str:
        return _get_bool_flag(self.value, "false")


class ReadCmd(Enum):
    cat = (*_GlobalArgs.non_interactive.value, "cat")
    cat_config = (*_GlobalArgs.non_interactive.value, "cat-config")
    diff = (*_GlobalArgs.non_interactive.value, "diff")
    diff_reverse = (
        *_GlobalArgs.non_interactive.value,
        "diff",
        _ChezmoiDiffFlags.reverse_true.value,
    )
    doctor = (*_GlobalArgs.non_interactive.value, "doctor")
    dump_config = (*_GlobalArgs.non_interactive.value, "dump-config")
    cm_repo_exists = (
        *_GlobalArgs.non_interactive.value,
        "git",
        *_ChezmoiGitArgs.cm_repo_exists.value,
    )
    cm_commits_exist = (
        *_GlobalArgs.non_interactive.value,
        "git",
        *_ChezmoiGitArgs.cm_commits_exist.value,
    )
    git_log = (
        *_GlobalArgs.non_interactive.value,
        "git",
        *_ChezmoiGitArgs.git_log.value,
    )
    git_remote = (
        *_GlobalArgs.non_interactive.value,
        "git",
        *_ChezmoiGitArgs.git_remote.value,
    )
    help = (*_GlobalArgs.non_interactive.value, "help")
    ignored = (*_GlobalArgs.non_interactive.value, "ignored")
    managed_dirs = (
        *_GlobalArgs.non_interactive.value,
        "managed",
        _ManagedFlags.path_style_absolute.value,
        _ManagedFlags.include_dirs.value,
    )
    managed_files = (
        *_GlobalArgs.non_interactive.value,
        "managed",
        _ManagedFlags.path_style_absolute.value,
        _ManagedFlags.include_files.value,
    )
    source_path = (*_GlobalArgs.non_interactive.value, "source-path")
    status_dirs = (
        *_GlobalArgs.non_interactive.value,
        "status",
        _ManagedFlags.path_style_absolute.value,
        _ManagedFlags.include_dirs.value,
    )
    status_files = (
        *_GlobalArgs.non_interactive.value,
        "status",
        _ManagedFlags.path_style_absolute.value,
        _ManagedFlags.include_files.value,
    )
    unmanaged_dirs = (
        *_GlobalArgs.non_interactive.value,
        "unmanaged",
        _ManagedFlags.path_style_absolute.value,
        _ManagedFlags.include_dirs.value,
    )
    unmanaged_files = (
        *_GlobalArgs.non_interactive.value,
        "unmanaged",
        _ManagedFlags.path_style_absolute.value,
        _ManagedFlags.include_files.value,
    )
    template_data = (*_GlobalArgs.non_interactive.value, "data")

    @classmethod
    def managed_commands(cls) -> list[ReadCmd]:
        return [
            cls.unmanaged_files,
            cls.unmanaged_dirs,
            cls.managed_files,
            cls.managed_dirs,
            cls.status_files,
            cls.status_dirs,
        ]

    @cached_property
    def pretty_cmd(self) -> str:
        return _format_pretty_cmd(self.value)

    @cached_property
    def long_pretty_cmd(self) -> str:
        return _format_long_pretty_cmd(self.value)

    @cached_property
    def pretty_splash_cmd(self) -> str:
        return self.pretty_cmd.replace("--include=", "")


class _WriteVerb(StrEnum):
    init = "init"
    add = "add"
    apply = "apply"
    destroy = "destroy"
    forget = "forget"
    re_add = "re-add"
    purge = "purge"


class WriteCmd(Enum):
    init = (*_GlobalArgs.non_interactive.value, _WriteVerb.init.value)
    init_repo = (
        *_GlobalArgs.dry_init_interactive.value,
        _WriteVerb.init.value,
        _InitFlags.guess_repo_false.value,
        _InitFlags.apply_false.value,
        _InitFlags.data_false.value,
        _InitFlags.exclude.value,
        _InitFlags.recurse_false.value,
    )
    purge = (*_GlobalArgs.interactive.value, _WriteVerb.purge.value)

    add = (
        *_GlobalArgs.interactive.value,
        _WriteVerb.add.value,
        _ChezmoiAddFlags.prompt_true.value,
        _ChezmoiAddFlags.recursive_false.value,
    )
    apply = (*_GlobalArgs.interactive.value, _WriteVerb.apply.value)
    destroy = (*_GlobalArgs.interactive.value, _WriteVerb.destroy.value)
    forget = (*_GlobalArgs.interactive.value, _WriteVerb.forget.value)
    re_add = (*_GlobalArgs.interactive.value, _WriteVerb.re_add.value)

    dry_add = (
        *_GlobalArgs.dry_interactive.value,
        _WriteVerb.add.value,
        _ChezmoiAddFlags.prompt_true.value,
        _ChezmoiAddFlags.recursive_false.value,
    )
    dry_apply = (*_GlobalArgs.dry_interactive.value, _WriteVerb.apply.value)
    dry_destroy = (*_GlobalArgs.dry_interactive.value, _WriteVerb.destroy.value)
    dry_forget = (*_GlobalArgs.dry_interactive.value, _WriteVerb.forget.value)
    dry_re_add = (*_GlobalArgs.dry_interactive.value, _WriteVerb.re_add.value)

    @classmethod
    def init_command(cls, switch_state: tuple[bool, ...], ssh: bool) -> str: ...

    @cached_property
    def pretty_cmd(self) -> str:
        return _format_pretty_cmd(self.value)

    @cached_property
    def long_pretty_cmd(self) -> str:
        return _format_long_pretty_cmd(self.value)

    @classmethod
    def dry_commands(cls) -> tuple[WriteCmd, ...]:
        return tuple(cmd for cmd in cls if cmd.name.startswith("dry_"))
