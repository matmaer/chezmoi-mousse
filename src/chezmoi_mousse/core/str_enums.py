from __future__ import annotations

from enum import StrEnum, auto

__all__ = [
    "BindingAction",
    "BindingDescription",
    "BorderStr",
    "Chars",
    "ColorVar",
    "ContainerName",
    "Crash",
    "LabelStr",
    "LogStr",
    "ProblemChars",
    "StatusCode",
    "Tcss",
    "TreeName",
    "UrlLibScheme",
    "ValidatorStr",
    "WorkerGroup",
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
    # Interactive tab
    interactive_main = "Chezmoi Interactive Command"
    select_operation = "Select an operation ->"
    no_cmd_history = "No interactive command history in this session"
    quit_op = "Asked to quit the operation"
    select_all_dirs = "Select all directories"
    select_all_files = "Select all files"
    select_add_paths = "Optionally select additional paths (default is not recursive)"

    # Init tab
    init_repo = "Initialize a Chezmoi Repository"
    radio_https_mode = "https"
    radio_ssh_mode = "ssh"
    radio_any_mode = "any mode"
    chezmoi_guess = "Chezmoi Guess"
    init_purge = "Init Purge"
    init_apply = "Update the destDir"
    include_data = "Include Existing Template Data"
    exclude_encrypted = "Exclude Encrypted"
    exclude_scripts = "Exclude Scripts"
    exclude_always = "Exclude Always Run Scripts"
    exclude_symlinks = "Exclude Symbolic links"
    one_shot = "Run in one-shot mode"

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


class ProblemChars(StrEnum):
    BIDI_PDF = "\u202c"
    BIDI_RLO = "\u202e"
    COMBINING = "\u0301"
    VARSEL = "\ufe0f"
    ZWS = "\u200b"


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
    empty_hatch = auto()
    flow_diagram = auto()
    op_modal_collapsible = auto()
    select_all_checkbox = auto()
    splash_log = auto()
    switch_group = auto()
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


class UrlLibScheme(StrEnum):
    https_url = "https"
    ssh_url = "ssh"


class ValidatorStr(StrEnum):
    """
    There's a member for each conclusion and each validator.
    - The name of the member is used for the Static its ID.
    - The value is used for the title of the widget, shown it its border.
    - The `q` property returns string to query the static widget by its ID.
    """

    guess_https = "guess https"
    guess_ssh = "guess ssh"
    https_url = "https url"
    ssh_scp = "ssh scp style"
    ssh_url = "ssh url"

    invalid = "Input Considered Invalid"
    n_a = "Not Applicable"
    no_input = "No Input"
    valid = "Likely Valid Input"

    @property
    def q(self) -> str:
        return f"#{self.name}"


class WorkerGroup(StrEnum):
    startup_group = "startup group"
    warm_cache = "warm cache"
