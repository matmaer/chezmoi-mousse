from __future__ import annotations

from typing import TYPE_CHECKING

from textual import on, work
from textual.containers import Horizontal, ItemGrid, ScrollableContainer, Vertical
from textual.highlight import highlight
from textual.reactive import reactive
from textual.widgets import Button, Collapsible, ContentSwitcher, Static, TabPane

from chezmoi_mousse import store
from chezmoi_mousse.gui.common.ascii_constants import FLOW_DIAGRAM
from chezmoi_mousse.gui.common.doctor_data import DoctorTable
from chezmoi_mousse.gui.common.widgets import TruthItem
from chezmoi_mousse.str_enums import BtnLabel, ColorVar, LabelStr, ReadCmd, Tcss

from .common.actionables import NavBtnVertical

if TYPE_CHECKING:
    from textual.app import ComposeResult

    from chezmoi_mousse.core.models import CommandResult


__all__ = ["ConfigTab"]


class CatConfigStatic(Static): ...


class DumpConfigStatic(Static): ...


class IgnoredStatic(Static): ...


class TemplateDataStatic(Static): ...


class CmGitConfig(Collapsible):
    def __init__(self) -> None:
        super().__init__(
            ItemGrid(
                min_column_width=len(LabelStr.auto_commit) + 8,
                regular=True,
                stretch_height=False,
            ),
            title=f"[${ColorVar.text_success}]{'Chezmoi git config'}[/]",
        )

    def on_mount(self) -> None:
        item_grid = self.query_exactly_one(ItemGrid)
        truth_data: dict[LabelStr, bool] = {
            LabelStr.auto_add: store.cfg_dmp.get_git_cfg_bool(LabelStr.auto_add),
            LabelStr.auto_commit: store.cfg_dmp.get_git_cfg_bool(LabelStr.auto_commit),
            LabelStr.auto_push: store.cfg_dmp.get_git_cfg_bool(LabelStr.auto_push),
            LabelStr.git_lfs: store.cfg_dmp.get_git_cfg_bool(LabelStr.git_lfs),
        }
        widgets = [
            TruthItem(label, badge_bool=value) for label, value in truth_data.items()
        ]
        item_grid.mount(*widgets)


class ConfigTab(TabPane):
    cmd_result: reactive[CommandResult | None] = reactive(None, init=False)

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield NavBtnVertical(
                labels=(
                    BtnLabel.doctor,
                    BtnLabel.cat_config,
                    BtnLabel.dump_config,
                    BtnLabel.ignored,
                    BtnLabel.template_data,
                    BtnLabel.diagram,
                )
            )
            with (
                Vertical(Static(BtnLabel.doctor.main_label, classes=Tcss.main_label)),
                ContentSwitcher(initial=store.config_ids.container.doctor),
            ):
                yield Vertical(
                    DoctorTable(show_cursor=False), id=store.config_ids.container.doctor
                )
                yield Vertical(
                    CatConfigStatic(LabelStr.not_set, classes=Tcss.surface),
                    CmGitConfig(),
                    id=store.config_ids.container.cat_config,
                )
                yield ScrollableContainer(
                    DumpConfigStatic(LabelStr.not_set, classes=Tcss.surface),
                    id=store.config_ids.container.dump_config,
                )
                yield ScrollableContainer(
                    IgnoredStatic(LabelStr.not_set, classes=Tcss.surface),
                    id=store.config_ids.container.ignored,
                )
                yield ScrollableContainer(
                    TemplateDataStatic(
                        LabelStr.not_set, markup=False, classes=Tcss.surface
                    ),
                    id=store.config_ids.container.template_data,
                )
                yield Vertical(
                    Static(FLOW_DIAGRAM, classes=Tcss.flow_diagram),
                    id=store.config_ids.container.diagram,
                )

    @on(Button.Pressed)
    def switch_content(self, event: Button.Pressed) -> None:
        event.stop()
        switcher = self.query_exactly_one(ContentSwitcher)
        main_label = self.query_one(Tcss.main_label.q, Static)
        if event.button.label == BtnLabel.doctor:
            switcher.current = store.config_ids.container.doctor
            main_label.update(BtnLabel.doctor.main_label)
        elif event.button.label == BtnLabel.cat_config:
            switcher.current = store.config_ids.container.cat_config
            main_label.update(BtnLabel.cat_config.main_label)
        elif event.button.label == BtnLabel.dump_config:
            switcher.current = store.config_ids.container.dump_config
            main_label.update(BtnLabel.dump_config.main_label)
        elif event.button.label == BtnLabel.ignored:
            switcher.current = store.config_ids.container.ignored
            main_label.update(BtnLabel.ignored.main_label)
        elif event.button.label == BtnLabel.template_data:
            switcher.current = store.config_ids.container.template_data
            main_label.update(BtnLabel.template_data.main_label)
        elif event.button.label == BtnLabel.diagram:
            switcher.current = store.config_ids.container.diagram
            main_label.update(BtnLabel.diagram.main_label)

    @work(description="update config tab sections")
    async def _update_widget(self, cmd_result: CommandResult) -> None:
        if cmd_result.cmd_enum == ReadCmd.doctor:
            widget = self.query_exactly_one(DoctorTable)
            await widget.populate_dr_table(cmd_result.out_list)
        elif cmd_result.cmd_enum == ReadCmd.cat_config:
            widget = self.query_exactly_one(CatConfigStatic)
            widget.update(cmd_result.std_out)
        elif cmd_result.cmd_enum == ReadCmd.dump_config:
            widget = self.query_exactly_one(DumpConfigStatic)
            widget.update(highlight(cmd_result.std_out, language="json"))
        elif cmd_result.cmd_enum == ReadCmd.ignored:
            widget = self.query_exactly_one(IgnoredStatic)
            widget.update(cmd_result.std_out)
        elif cmd_result.cmd_enum == ReadCmd.template_data:
            widget = self.query_exactly_one(TemplateDataStatic)
            widget.update(highlight(cmd_result.std_out, language="json"))
        else:
            self.notify(f"Unhandled cmd result for {cmd_result.cmd_enum}")

    def watch_cmd_result(self, cmd_result: CommandResult | None) -> None:
        if cmd_result is None:
            return
        self._update_widget(cmd_result)
