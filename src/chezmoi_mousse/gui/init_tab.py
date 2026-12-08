from __future__ import annotations

from typing import TYPE_CHECKING

from textual import on
from textual.containers import Grid, Vertical
from textual.widgets import (
    Button,
    Input,
    RadioButton,
    RadioSet,
    Static,
    Switch,
    TabPane,
)

from chezmoi_mousse.core.str_enums import LabelStr, Tcss, ValidatorStr
from chezmoi_mousse.gui.common.actionables import InitSwitchGroup
from chezmoi_mousse.gui.common.input_validation import (
    GuessHttps,
    GuessSsh,
    HttpsUrl,
    SshScp,
    SshUrl,
)
from chezmoi_mousse.str_enums import BtnLabel, WriteCmd

if TYPE_CHECKING:
    from textual import getters
    from textual.app import ComposeResult

    from chezmoi_mousse.gui.textual_app import ChezmoiGui

__all__ = ["InitTab"]


class ValidatorStatic(Static):
    def __init__(self, *, enum_member: ValidatorStr) -> None:
        super().__init__(
            ValidatorStr.no_input.value,
            id=enum_member.name,
            markup=True,
            classes=Tcss.cmd_output,
            disabled=True,
        )
        self.enum_member = enum_member

    def on_mount(self) -> None:
        self.border_title = self.enum_member.value


class ValidateStaticGroup(Vertical):
    def compose(self) -> ComposeResult:
        yield ValidatorStatic(enum_member=ValidatorStr.guess_https)
        yield ValidatorStatic(enum_member=ValidatorStr.guess_ssh)
        yield ValidatorStatic(enum_member=ValidatorStr.https_url)
        yield ValidatorStatic(enum_member=ValidatorStr.ssh_scp)
        yield ValidatorStatic(enum_member=ValidatorStr.ssh_url)

    def on_mount(self) -> None:
        self.guess_https = self.query_one(ValidatorStr.guess_https.q, ValidatorStatic)
        self.guess_ssh = self.query_one(ValidatorStr.guess_ssh.q, ValidatorStatic)
        self.https_url = self.query_one(ValidatorStr.https_url.q, ValidatorStatic)
        self.ssh_scp = self.query_one(ValidatorStr.ssh_scp.q, ValidatorStatic)
        self.ssh_url = self.query_one(ValidatorStr.ssh_url.q, ValidatorStatic)

        for widget in (
            self.guess_https,
            self.guess_ssh,
            self.https_url,
            self.ssh_scp,
            self.ssh_url,
        ):
            widget.border_title = widget.enum_member.value


class InitGrid(Grid):
    def compose(self) -> ComposeResult:
        with RadioSet():
            yield RadioButton(LabelStr.radio_https_mode)
            yield RadioButton(LabelStr.radio_ssh_mode)
            yield RadioButton(LabelStr.radio_any_mode, value=True)
        yield Input(
            placeholder="enter repository URL",
            classes=Tcss.input_field,
            id=Tcss.input_field,
        )
        yield InitSwitchGroup()
        yield ValidateStaticGroup()

    def on_mount(self) -> None:
        self.input_field = self.query_one(Tcss.input_field.q, Input)


class InitTab(TabPane):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    def compose(self) -> ComposeResult:
        yield Static(LabelStr.init_repo, classes=Tcss.main_label)
        yield InitGrid()
        yield Button(BtnLabel.cm_init, classes=Tcss.operate_btn)

    def on_mount(self) -> None:
        self.validate_group = self.query_exactly_one(ValidateStaticGroup)
        self.init_op_btn = self.query_one(Tcss.operate_btn.q, Button)
        self.repo_input = self.query_one(Tcss.input_field.q, Input)
        self.switches = self.query_exactly_one(InitSwitchGroup)
        self.radio_set = self.query_exactly_one(RadioSet)

        self._guess_https = GuessHttps()
        self._guess_ssh = GuessSsh()
        self._https_url = HttpsUrl()
        self._ssh_scp = SshScp()
        self._ssh_url = SshUrl()

    def _outcome_label(self, is_valid: bool) -> str:
        return ValidatorStr.valid.value if is_valid else ValidatorStr.invalid.value

    def _refresh_visual_feedback(self) -> None:
        value = self.repo_input.value
        pressed = self.radio_set.pressed_button
        mode = (
            str(pressed.label) if pressed is not None else LabelStr.radio_any_mode.value
        )
        guess = self.switches.guess.value

        widgets = self.validate_group
        all_statics = (
            widgets.guess_https,
            widgets.guess_ssh,
            widgets.https_url,
            widgets.ssh_scp,
            widgets.ssh_url,
        )

        if not value:
            self.repo_input.remove_class(Tcss.valid_input, Tcss.invalid_input)
            for static in all_statics:
                static.update(ValidatorStr.no_input.value)
            return

        na = ValidatorStr.n_a.value

        match (mode, guess):
            case (LabelStr.radio_https_mode.value, True):
                s_guess_https = self._outcome_label(
                    self._guess_https.validate(value).is_valid
                )
                s_guess_ssh = na
                s_https_url = self._outcome_label(
                    self._https_url.validate(value).is_valid
                )
                s_ssh_scp = na
                s_ssh_url = na
            case (LabelStr.radio_https_mode.value, False):
                s_guess_https = na
                s_guess_ssh = na
                s_https_url = self._outcome_label(
                    self._https_url.validate(value).is_valid
                )
                s_ssh_scp = na
                s_ssh_url = na
            case (LabelStr.radio_ssh_mode.value, True):
                s_guess_https = na
                s_guess_ssh = self._outcome_label(
                    self._guess_ssh.validate(value).is_valid
                )
                s_https_url = na
                s_ssh_scp = self._outcome_label(self._ssh_scp.validate(value).is_valid)
                s_ssh_url = self._outcome_label(self._ssh_url.validate(value).is_valid)
            case (LabelStr.radio_ssh_mode.value, False):
                s_guess_https = na
                s_guess_ssh = na
                s_https_url = na
                s_ssh_scp = self._outcome_label(self._ssh_scp.validate(value).is_valid)
                s_ssh_url = self._outcome_label(self._ssh_url.validate(value).is_valid)
            case (_, True):
                s_guess_https = self._outcome_label(
                    self._guess_https.validate(value).is_valid
                )
                s_guess_ssh = self._outcome_label(
                    self._guess_ssh.validate(value).is_valid
                )
                s_https_url = self._outcome_label(
                    self._https_url.validate(value).is_valid
                )
                s_ssh_scp = self._outcome_label(self._ssh_scp.validate(value).is_valid)
                s_ssh_url = self._outcome_label(self._ssh_url.validate(value).is_valid)
            case _:
                s_guess_https = na
                s_guess_ssh = na
                s_https_url = self._outcome_label(
                    self._https_url.validate(value).is_valid
                )
                s_ssh_scp = self._outcome_label(self._ssh_scp.validate(value).is_valid)
                s_ssh_url = self._outcome_label(self._ssh_url.validate(value).is_valid)

        statuses = (s_guess_https, s_guess_ssh, s_https_url, s_ssh_scp, s_ssh_url)
        for static, status in zip(all_statics, statuses, strict=True):
            static.update(status)

        any_valid = ValidatorStr.valid.value in statuses
        self.repo_input.set_class(any_valid, Tcss.valid_input)
        self.repo_input.set_class(not any_valid, Tcss.invalid_input)

    def _update_operate_btn_label(self) -> None:
        btn_label = WriteCmd.init.pretty_cmd
        if self.switches.guess.value:
            btn_label += " --guess"
            self.init_op_btn.label = btn_label
        else:
            self.notify("not yet implemented")

    @on(Switch.Changed)
    def handle_chezmoi_guess(self, event: Switch.Changed) -> None:
        event.stop()
        self._refresh_visual_feedback()

    @on(RadioSet.Changed)
    def switch_radio_view(self, event: RadioSet.Changed) -> None:
        event.stop()
        self._refresh_visual_feedback()

    @on(Input.Blurred)
    def handle_focus_change(self, event: Input.Blurred) -> None:
        event.stop()
        self._refresh_visual_feedback()

    @on(Input.Changed)
    def handle_repo_input_changed(self, event: Input.Changed) -> None:
        event.stop()
        self._refresh_visual_feedback()

    @on(Input.Submitted)
    def handle_repo_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.notify("not yet implemented")

    @on(Button.Pressed)
    def handle_run_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        self.notify("not yet implemented")
