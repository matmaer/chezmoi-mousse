from __future__ import annotations

import re
from typing import TYPE_CHECKING

from textual import on
from textual.containers import Horizontal, HorizontalGroup
from textual.validation import URL, Failure, ValidationResult, Validator
from textual.widgets import Input, Select, Static, Switch, TabPane

from chezmoi_mousse.gui.common.actionables import InitSwitchGroup
from chezmoi_mousse.str_enums import LabelStr, LogStr, Tcss

if TYPE_CHECKING:
    from textual import getters
    from textual.app import ComposeResult

    from chezmoi_mousse.gui.textual_app import ChezmoiGui

__all__ = ["InitTab"]


class InitTab(TabPane):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    def compose(self) -> ComposeResult:
        yield Static(LabelStr.init_repo, classes=Tcss.main_label)
        with HorizontalGroup():
            yield Select[str](
                options=[
                    ("https", "https"),
                    ("ssh", "ssh"),
                    ("guess url", "guess url"),
                    ("guess ssh", "guess ssh"),
                ],
                allow_blank=False,
                classes=Tcss.input_select,
                type_to_search=False,
                value="https",
            )
            yield InputURL()
            yield InputSSH()
            yield InputGuessURL()
            yield InputGuessSSH()
        with Horizontal():
            yield Static("command output...")
            yield InitSwitchGroup()

    def on_mount(self) -> None:
        self.input_url = self.query_exactly_one(InputURL)
        self.input_ssh = self.query_exactly_one(InputSSH)
        self.input_guess_url = self.query_exactly_one(InputGuessURL)
        self.input_guess_ssh = self.query_exactly_one(InputGuessSSH)
        self.input_ssh.display = False
        self.input_guess_url.display = False
        self.input_guess_ssh.display = False

    def on_select_changed(self, event: Select.Changed) -> None:
        self.input_url.display = False
        self.input_ssh.display = False
        self.input_guess_url.display = False
        self.input_guess_ssh.display = False

        if event.value == "https":
            self.input_url.display = True
        elif event.value == "ssh":
            self.input_ssh.display = True
        elif event.value == "guess url":
            self.input_guess_url.display = True
        elif event.value == "guess ssh":
            self.input_guess_ssh.display = True

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.validation_result is None:
            self.notify(
                "No validation result available on input submitted.", severity="error"
            )
            return
        select_widget = self.query_exactly_one(Select[str])
        if select_widget.selection is None:
            raise ValueError("No selection in select widget on input submitted event.")
        valid_arg = None
        if select_widget.selection == "https":
            if event.validation_result.is_valid:
                self.notify("Valid URL entered.")
                valid_arg = True
            else:
                self.notify("Invalid URL entered.", severity="error")
                valid_arg = False
        elif select_widget.selection == "ssh":
            if event.validation_result.is_valid:
                self.notify("Valid SSH SCP-style address entered.")
                valid_arg = True
            else:
                self.notify("Invalid SSH SCP-style address entered.", severity="error")
                valid_arg = False
        elif select_widget.selection == "guess url":
            if event.validation_result.is_valid:
                self.notify("Valid input for chezmoi to guess the https URL.")
                valid_arg = True
            else:
                self.notify("Invalid guess input entered for https.", severity="error")
                valid_arg = False
        elif select_widget.selection == "guess ssh":
            if event.validation_result.is_valid:
                self.notify("Valid input for chezmoi to guess the ssh address.")
                valid_arg = True
            else:
                self.notify("Invalid SSH SCP-style address entered.", severity="error")
                valid_arg = False
        if valid_arg is None:
            self.notify("Cannot determine if the input is valid.", severity="warning")
        elif valid_arg is True:
            self.notify("Valid argument found.")
        self.notify(f"{LogStr.not_implemented}")

    @on(Switch.Changed)
    def handle_switch_state(self, event: Switch.Changed) -> None:
        event.stop()
        self.app.notify(LogStr.not_implemented)


class InputURL(HorizontalGroup):
    def compose(self) -> ComposeResult:
        yield Input(
            placeholder="Enter a repo URL",
            validate_on=["submitted"],
            validators=URL(),
            classes=Tcss.input_field,
        )


class InputSSH(HorizontalGroup):
    def compose(self) -> ComposeResult:
        yield Input(
            placeholder="Enter an SSH address",
            validate_on=["submitted"],
            validators=SSHSCP(),
            classes=Tcss.input_field,
        )


class InputGuessURL(HorizontalGroup):
    def compose(self) -> ComposeResult:
        yield Input(
            placeholder="Let chezmoi guess the repo URL",
            validate_on=["submitted"],
            validators=GuessHttps(),
            classes=Tcss.input_field,
        )


class InputGuessSSH(HorizontalGroup):
    def compose(self) -> ComposeResult:
        yield Input(
            placeholder="Let chezmoi guess the SSH repo address",
            validate_on=["submitted"],
            validators=GuessSSH(),
            classes=Tcss.input_field,
        )


# VALIDATORS


class SSHSCP(Validator):
    """Validator that checks if a string is a valid SSH SCP-style address.

    SSH SCP-style addresses use the format `user@host:path` and are commonly used
    with Git and other SSH-based tools, however the format is not formally standardized.

    Examples of valid SSH SCP-style addresses:
        - `git@github.com:user/repo.git`
        - `user@example.com:path/to/repo.git`
        - `deploy@192.168.1.100:repos/myproject.git`
        - `git@gitlab.com:9999/group/project.git`

    Note:
        This validator is specifically for SCP-style syntax. For standard SSH URLs
        with explicit schemes (e.g., `ssh://user@host/path`), the standard `URL`
        validator from textual can be used.
    """

    # Pattern breakdown:
    # ^                           - Start of string
    # (?P<user>[a-zA-Z0-9._-]+)   - Username: alphanumeric, dots, hyphens, underscores
    # @                           - Literal @ separator
    # (?P<host>                   - Host group (domain or IPv4)
    #   (?:[a-zA-Z0-9-]+\.)*      - Subdomains (optional, repeating)
    #   [a-zA-Z0-9-]+             - Domain or last part of domain
    #   |                         - OR
    #   (?:\d{1,3}\.){3}\d{1,3})  - IPv4 address
    # :                           - Literal : separator
    # (?P<path>[^\s:]+)           - Path: any non-whitespace, non-colon characters
    # $                           - End of string
    SCP_PATTERN = re.compile(
        r"^(?P<user>[a-zA-Z0-9._-]+)"
        r"@"
        r"(?P<host>(?:[a-zA-Z0-9-]+\.)*[a-zA-Z0-9-]+|(?:\d{1,3}\.){3}\d{1,3})"
        r":"
        r"(?P<path>[^\s:]+)$"
    )

    class InvalidSSHSCP(Failure):
        """Indicates that the SSH SCP-style address is not valid."""

    def validate(self, value: str) -> ValidationResult:
        """Validates that `value` is a valid SSH SCP-style address.

        Args:
            value: The value to validate.

        Returns:
            The result of the validation.
        """
        if not value:
            return ValidationResult.failure([SSHSCP.InvalidSSHSCP(self, value)])

        if not self.SCP_PATTERN.match(value):
            return ValidationResult.failure([SSHSCP.InvalidSSHSCP(self, value)])

        return self.success()

    def describe_failure(self, failure: Failure) -> str | None:
        """Describes why the validator failed.

        Args:
            failure: Information about why the validation failed.

        Returns:
            A string description of the failure.
        """
        if isinstance(failure, SSHSCP.InvalidSSHSCP):
            return "Must be a valid SSH SCP-style address."
        return None


class GuessHttps(Validator):
    """Lenient validator for chezmoi HTTPS guess inputs.

    Validates inputs that will be guessed as HTTPS URLs by chezmoi.
    This is intentionally permissive since chezmoi will handle the actual
    guessing and transformation logic. If the input doesn't match any known
    pattern, chezmoi will pass it through unchanged and report an error
    during the clone operation.

    Accepts HTTPS-style formats:
        - Shorthand paths without @ symbols (chezmoi expands to HTTPS)
        - Optional https:// scheme prefix
        - Tildes (for SourceHut ~user format)

    Examples:
        - `user/repo` → `https://github.com/user/repo.git`
        - `github.com/user/repo` → `https://github.com/user/repo.git`
        - `gitlab.com/org/project` → `https://gitlab.com/org/project.git`
        - `sr.ht/~user/dotfiles` → `https://git.sr.ht/~user/dotfiles`
        - `https://example.com/user/repo` → `https://example.com/user/repo.git`
    """

    # Pattern breakdown:
    # ^                    - Start of string
    # (?:https?://)?       - Optional http:// or https:// scheme (non-capturing group)
    # [                    - Character class start
    #   a-zA-Z             - Letters (uppercase and lowercase)  # noqa: ERA001
    #   0-9                - Digits
    #   .                  - Dots (for domains like github.com)
    #   _                  - Underscores (for usernames/repos)
    #   /                  - Forward slashes (for paths)
    #   :                  - Colons (for schemes or ports)
    #   \-                 - Hyphens (escaped in character class)
    #   ~                  - Tildes (for SourceHut ~user format)
    # ]+                   - One or more of the above characters
    # $                    - End of string
    # Note: Excludes @ symbol as it indicates SSH-style format
    VALID_PATTERN = re.compile(r"^(?:https?://)?[a-zA-Z0-9._/:\-~]+$")

    class InvalidGuessHTTPS(Failure):
        """Indicates that the HTTPS guess input contains invalid characters."""

    def validate(self, value: str) -> ValidationResult:
        """Validates that `value` is suitable for HTTPS guessing.

        Args:
            value: The value to validate.

        Returns:
            The result of the validation.
        """
        if not value:
            return ValidationResult.failure([GuessHttps.InvalidGuessHTTPS(self, value)])

        if not self.VALID_PATTERN.match(value):
            return ValidationResult.failure([GuessHttps.InvalidGuessHTTPS(self, value)])

        return self.success()

    def describe_failure(self, failure: Failure) -> str | None:
        """Describes why the validator failed.

        Args:
            failure: Information about why the validation failed.

        Returns:
            A string description of the failure.
        """
        if isinstance(failure, GuessHttps.InvalidGuessHTTPS):
            return "Must be valid for HTTPS guessing (a-z, 0-9, . / : - ~, optional https://)"
        return None


class GuessSSH(Validator):
    """Lenient validator for chezmoi SSH guess inputs.

    Validates inputs that will be guessed as SSH addresses by chezmoi.
    This is intentionally permissive since chezmoi will handle the actual
    guessing and transformation logic. If the input doesn't match any known
    pattern, chezmoi will pass it through unchanged and report an error
    during the clone operation.

    Accepts SSH-style formats:
        - Shorthand paths (chezmoi expands to SSH SCP-style)
        - Optional @ symbols for explicit user@host format
        - Tildes (for SourceHut ~user format)

    Examples:
        - `user/repo` → `git@github.com:user/repo.git`
        - `github.com/user/repo` → `git@github.com:user/repo.git`
        - `gitlab.com/org/project` → `git@gitlab.com:org/project.git`
        - `sr.ht/~user/dotfiles` → `git@git.sr.ht:~user/dotfiles`
        - `git@github.com:user/repo.git` → `git@github.com:user/repo.git`
    """

    # Pattern breakdown:
    # ^                - Start of string
    # [                - Character class start
    #   a-zA-Z         - Letters (uppercase and lowercase)  # noqa: ERA001
    #   0-9            - Digits
    #   .              - Dots (for domains like github.com)
    #   _              - Underscores (for usernames)
    #   /              - Forward slashes (for paths)
    #   :              - Colons (for SCP-style user@host:path format)
    #   \-             - Hyphens (escaped in character class)
    #   ~              - Tildes (for SourceHut ~user format)
    #   @              - At symbols (for user@host format)
    # ]+               - One or more of the above characters
    # $                - End of string
    VALID_PATTERN = re.compile(r"^[a-zA-Z0-9._/:\-~@]+$")

    class InvalidGuessSSH(Failure):
        """Indicates that the SSH guess input contains invalid characters."""

    def validate(self, value: str) -> ValidationResult:
        """Validates that `value` is suitable for SSH guessing.

        Args:
            value: The value to validate.

        Returns:
            The result of the validation.
        """
        if not value:
            return ValidationResult.failure([GuessSSH.InvalidGuessSSH(self, value)])

        if not self.VALID_PATTERN.match(value):
            return ValidationResult.failure([GuessSSH.InvalidGuessSSH(self, value)])

        return self.success()

    def describe_failure(self, failure: Failure) -> str | None:
        """Describes why the validator failed.

        Args:
            failure: Information about why the validation failed.

        Returns:
            A string description of the failure.
        """
        if isinstance(failure, GuessSSH.InvalidGuessSSH):
            return "Must be valid for SSH guessing (a-z, 0-9, . / : - ~ @)"
        return None
