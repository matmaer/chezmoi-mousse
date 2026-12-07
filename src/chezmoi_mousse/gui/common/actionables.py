from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

from textual import on
from textual.containers import Grid, HorizontalGroup, ItemGrid, VerticalGroup
from textual.message import Message
from textual.widgets import Button, Label, Switch

from chezmoi_mousse import store
from chezmoi_mousse.core.str_enums import Chars, LabelStr, Tcss
from chezmoi_mousse.str_enums import BtnLabel

if TYPE_CHECKING:
    from textual.app import ComposeResult


__all__ = [
    "DebugOpBtnGroup",
    "InitSwitchGroup",
    "NavBtnVertical",
    "OperateBtnGroup",
    "SelectedPathsMsg",
    "ShowTreeQidMsg",
    "TreeBtnGrid",
    "TreeSwitchGroup",
]


class ShowTreeQidMsg(Message):
    def __init__(self, tree_id_q: str) -> None:
        self.tree_id_q = tree_id_q
        super().__init__()


class SelectedPathsMsg(Message):
    def __init__(self, paths: list[str]) -> None:
        self.paths = paths
        super().__init__()


class NavBtnVertical(Grid):
    def __init__(self, *, labels: tuple[BtnLabel, ...]) -> None:
        self.labels: tuple[BtnLabel, ...] = labels
        super().__init__()

    def compose(self) -> ComposeResult:
        for label in self.labels:
            yield Button(label=label, classes=Tcss.vertical_nav_btn)

    def on_mount(self) -> None:
        button = self.query(Button).first()
        button.add_class(Tcss.current_nav_btn)

    @on(Button.Pressed)
    def update_tcss_classes(self, event: Button.Pressed) -> None:
        buttons = self.query_children(Button).results()
        for btn in buttons:
            if btn.label == event.button.label:
                btn.add_class(Tcss.current_nav_btn)
            elif btn.has_class(Tcss.current_nav_btn):
                btn.remove_class(Tcss.current_nav_btn)


class OperateBtnGroup(ItemGrid):
    def __init__(self) -> None:
        super().__init__(min_column_width=len(BtnLabel.chezmoi_destroy) + 2)

    def compose(self) -> ComposeResult:
        for btn_label in BtnLabel.op_chezmoi():
            yield Button(label=btn_label.value, classes=Tcss.operate_btn)


class DebugOpBtnGroup(Grid):
    def __init__(self, labels: tuple[BtnLabel, ...]) -> None:
        self.labels = labels
        super().__init__()

    def compose(self) -> ComposeResult:
        for btn_label in self.labels:
            yield Button(label=btn_label.value, classes=Tcss.operate_btn)

    def on_mount(self) -> None:
        for btn in self.query_children(Button).results():
            if str(btn.label) in BtnLabel.op_dev_cont():
                btn.disabled = Path("/home/mm") == store.HOME_DIR
            if str(btn.label) == BtnLabel.stop_auto_log:
                btn.disabled = True


class _SwitchWithLabel(HorizontalGroup):
    def __init__(self, switch_label: LabelStr, initial_state: bool) -> None:
        super().__init__()
        self.switch_label = switch_label
        self.initial_state = initial_state

    def compose(self) -> ComposeResult:
        yield Switch(id=self.switch_label.name, value=self.initial_state)
        yield Label(self.switch_label)


class TreeBtnGrid(Grid):
    def compose(self) -> ComposeResult:
        yield Button(label=Chars.expand, tooltip="expand leaves", classes=Tcss.tree_btn)
        yield Button(
            label=Chars.collapse, tooltip="collapse leaves", classes=Tcss.tree_btn
        )
        yield Button(label=BtnLabel.dest_dir, classes=Tcss.tree_btn)
        yield Button(label=Chars.refresh, tooltip="refresh tree", classes=Tcss.tree_btn)

    def on_mount(self) -> None:
        for btn in self.query_children(Button):
            if btn.label == Chars.expand:
                self.expand_btn = btn
            elif btn.label == Chars.collapse:
                self.collapse_btn = btn


class InitSwitchGroup(VerticalGroup):
    @property
    def default_on(self) -> list[LabelStr]:
        return [
            LabelStr.chezmoi_guess,
            LabelStr.one_shot,
            LabelStr.init_apply,
            LabelStr.exclude_symlinks,
            LabelStr.include_data,
        ]

    @property
    def default_off(self) -> list[LabelStr]:
        return [
            LabelStr.exclude_always,
            LabelStr.exclude_encrypted,
            LabelStr.exclude_scripts,
            LabelStr.include_data,
            LabelStr.init_purge,
            LabelStr.one_shot,
        ]

    def compose(self) -> ComposeResult:
        for switch_label in self.default_on:
            yield _SwitchWithLabel(switch_label, initial_state=True)
        for switch_label in self.default_off:
            yield _SwitchWithLabel(switch_label, initial_state=False)

    @on(Switch.Changed)
    def handle_tree_switches(self, event: Switch.Changed) -> None:
        event.stop()
        self.notify(f"{event.switch.id} changed to {event.value}")


class TreeSwitchGroup(VerticalGroup):
    state_to_tree_map: ClassVar[dict[tuple[bool, ...], str]] = {
        # Managed trees including only paths with a status or meta status
        (False, False, False): store.op_ids.tree.managed_sp_q,
        # Managed trees including all managed maths
        (True, False, False): store.op_ids.tree.managed_amp_q,
        # Un-managed trees (show_unchanged is False)
        (False, True, False): store.op_ids.tree.filtered_unman_sp_q,
        # Un-managed trees (show_unchanged is True)
        (True, True, False): store.op_ids.tree.filtered_unman_amp_q,
        # Extended tree
        (False, True, True): store.op_ids.tree.extended_q,
        (False, False, True): store.op_ids.tree.extended_q,
        (True, False, True): store.op_ids.tree.extended_q,
        (True, True, True): store.op_ids.tree.extended_q,
    }

    def compose(self) -> ComposeResult:
        for switch_label in [
            LabelStr.show_unchanged,
            LabelStr.show_unmanaged,
            LabelStr.extended_view,
        ]:
            yield _SwitchWithLabel(switch_label, initial_state=False)

    def on_mount(self) -> None:
        self.show_unchanged = self.query_one(LabelStr.show_unchanged.q, Switch)
        self.show_unmanaged = self.query_one(LabelStr.show_unmanaged.q, Switch)
        self.extended_view = self.query_one(LabelStr.extended_view.q, Switch)

    @on(Switch.Changed)
    def handle_tree_switches(self, event: Switch.Changed) -> None:
        event.stop()
        switch_state = (
            self.show_unchanged.value,
            self.show_unmanaged.value,
            self.extended_view.value,
        )
        if self.extended_view.value is True:
            self.show_unchanged.disabled = True
            self.show_unmanaged.disabled = True
        else:
            self.show_unchanged.disabled = False
            self.show_unmanaged.disabled = False
        self.post_message(ShowTreeQidMsg(self.state_to_tree_map[switch_state]))
