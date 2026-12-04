from __future__ import annotations

from typing import TYPE_CHECKING

from textual import on, work
from textual.containers import Grid, HorizontalGroup
from textual.widgets import (
    Button,
    Input,
    Label,
    RadioButton,
    RadioSet,
    Static,
    Switch,
    TabPane,
)

from chezmoi_mousse import store
from chezmoi_mousse.gui.common.input_validation import (
    GuessHttps,
    GuessSsh,
    HttpsUrl,
    SshScp,
    SshUrl,
    is_safe_ascii_token,
)
from chezmoi_mousse.str_enums import (
    BtnLabel,
    LabelStr,
    LogStr,
    Tcss,
    ValidatorName,
    WriteCmd,
)

if TYPE_CHECKING:
    from textual import getters
    from textual.app import ComposeResult

    from chezmoi_mousse.gui.textual_app import ChezmoiGui

__all__ = ["InitTab"]

map = {
    ValidatorName.https_url: HttpsUrl(),
    ValidatorName.ssh_url: SshUrl(),
    ValidatorName.ssh_scp: SshScp(),
    ValidatorName.guess_https: GuessHttps(),
    ValidatorName.guess_ssh: GuessSsh(),
}


class GuessSwitch(HorizontalGroup):
    def __init__(self) -> None:
        super().__init__(classes=Tcss.switch_with_label)

    def compose(self) -> ComposeResult:
        yield Switch(id=store.op_ids.switch.enable_guess, name=LabelStr.enable_guess)
        yield Label(LabelStr.enable_guess)


class InitGrid(Grid):
    def compose(self) -> ComposeResult:
        with RadioSet():
            yield RadioButton(LabelStr.radio_https_mode)
            yield RadioButton(LabelStr.radio_ssh_mode)
        yield Input(
            placeholder="enter repository URL",
            classes=Tcss.input_field,
            id=Tcss.input_field,
        )
        yield GuessSwitch()
        yield Button(BtnLabel.cm_init, classes=Tcss.operate_btn)
        yield Static(LogStr.not_implemented, markup=False, classes=Tcss.surface)

    def on_mount(self) -> None:
        switch_id_q = store.op_ids.switch.enable_guess_q
        self.guess_switch = self.query_one(switch_id_q, Switch)
        self.init_op_btn = self.query_one(Tcss.operate_btn.q, Button)

    def _update_operate_btn_label(self) -> None:
        btn_label = WriteCmd.init.pretty_cmd
        guess_enabled = self.guess_switch.query_one(Switch).value
        if guess_enabled:
            btn_label += " --guess"
        self.init_op_btn.label = btn_label

    @on(Switch.Changed)
    def handle_chezmoi_guess(self, event: Switch.Changed) -> None:
        event.stop()
        self.notify(f"{event.switch.id} changed: {event.value}")
        self._update_operate_btn_label()

    @on(RadioSet.Changed)
    def switch_radio_view(self, event: RadioSet.Changed) -> None:
        event.stop()
        self._update_operate_btn_label()


class InitTab(TabPane):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    def compose(self) -> ComposeResult:
        yield Static(LabelStr.init_repo, classes=Tcss.main_label)
        yield InitGrid()

    def on_mount(self) -> None:
        self.surface = self.query_one(Tcss.surface.q, Static)
        self.repo_input = self.query_one(Tcss.input_field.q, Input)
        self.init_btn = self.query_one(Tcss.operate_btn.q, Button)

    @on(Input.Changed)
    def handle_repo_input_changed(self, event: Input.Changed) -> None:
        event.stop()
        if not event.value:
            self.repo_input.remove_class(Tcss.valid_input, Tcss.invalid_input)

    @on(Button.Pressed)
    def handle_run_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        repo = self.repo_input.value
        if not repo:
            self.surface.update("No repository entered.")
            return

        if not is_safe_ascii_token(repo):
            self.surface.update("Blocked unsafe input.")
            return

        result = map[ValidatorName.https_url].validate(repo)
        if not result.is_valid:
            reason = (
                result.failure_descriptions[0]
                if result.failure_descriptions
                else "Invalid HTTPS URL."
            )
            self.surface.update(reason)
            return

        self._execute_chezmoi_init(repo)

    @work(description=WriteCmd.init_repo.pretty_cmd)
    async def _execute_chezmoi_init(self, repo: str) -> None:
        self.init_btn.disabled = True
        try:
            cr = await self.app.run_chezmoi(WriteCmd.init_repo, verb_arg=repo)
        finally:
            self.init_btn.disabled = False

        self.surface.update(f"$ {cr.long_cmd}")
        self.surface.update(f"Exit code: {cr.returncode}")
        if cr.std_out:
            self.surface.update(f"STDOUT:\n{cr.std_out}")
        if cr.std_err:
            self.surface.update(f"STDERR:\n{cr.std_err}")
