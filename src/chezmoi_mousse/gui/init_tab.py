from __future__ import annotations

from typing import TYPE_CHECKING

from textual import on, work
from textual.containers import Horizontal, HorizontalGroup, Vertical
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


class LeftSideVertical(Vertical):
    def compose(self) -> ComposeResult:
        yield Static(LabelStr.init_repo, classes=Tcss.main_label)
        with HorizontalGroup():
            yield Button(BtnLabel.init, classes=Tcss.init_btn)
            yield Input(
                placeholder="https://github.com/user/dotfiles.git",
                classes=Tcss.input_field,
                id=Tcss.input_field,
            )
        yield Static(LogStr.not_implemented, markup=False, classes=Tcss.cmd_output)


class RightSideVertical(Vertical):
    def compose(self) -> ComposeResult:
        yield HorizontalGroup(
            Switch(id=store.op_ids.switch.enable_guess, name=LabelStr.enable_guess),
            Label(LabelStr.enable_guess),
            classes=Tcss.switch_with_label,
        )
        with RadioSet():
            yield RadioButton(LabelStr.radio_https_mode, compact=True)
            yield RadioButton(LabelStr.radio_ssh_mode, compact=True)


class InitTab(TabPane):
    if TYPE_CHECKING:
        app = getters.app(ChezmoiGui)

    def compose(self) -> ComposeResult:
        yield Horizontal(LeftSideVertical(), RightSideVertical())

    def on_mount(self) -> None:
        self.cmd_output = self.query_one(Tcss.cmd_output.q, Static)
        self.repo_input = self.query_one(Tcss.input_field.q, Input)
        self.init_btn = self.query_one(Tcss.init_btn.q, Button)

    @on(Input.Changed)
    def handle_repo_input_changed(self, event: Input.Changed) -> None:
        event.stop()
        if not event.value:
            self.repo_input.remove_class("-valid", "-invalid")

    @on(Button.Pressed)
    def handle_run_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        repo = self.repo_input.value
        if not repo:
            self.cmd_output.update("No repository entered.")
            return

        if not is_safe_ascii_token(repo):
            self.cmd_output.update("Blocked unsafe input.")
            return

        result = map[ValidatorName.https_url].validate(repo)
        if not result.is_valid:
            reason = (
                result.failure_descriptions[0]
                if result.failure_descriptions
                else "Invalid HTTPS URL."
            )
            self.cmd_output.update(reason)
            return

        self._execute_chezmoi_init(repo)

    @work(exclusive=True, description="run chezmoi init_repo")
    async def _execute_chezmoi_init(self, repo: str) -> None:
        self.init_btn.disabled = True
        try:
            cr = await self.app.run_chezmoi_cmd(WriteCmd.init_repo, verb_arg=repo)
        finally:
            self.init_btn.disabled = False

        self.cmd_output.update(f"$ {cr.full_cmd}")
        self.cmd_output.update(f"Exit code: {cr.returncode}")
        if cr.std_out:
            self.cmd_output.update(f"STDOUT:\n{cr.std_out}")
        if cr.std_err:
            self.cmd_output.update(f"STDERR:\n{cr.std_err}")
