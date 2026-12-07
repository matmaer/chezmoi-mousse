"""Module for testing the application by interfacing programmatically."""

from __future__ import annotations

import asyncio
import random
from collections import deque
from typing import TYPE_CHECKING

from textual.widgets import (
    Button,
    Collapsible,
    RadioButton,
    RadioSet,
    Switch,
    Tab,
    TabbedContent,
)
from textual.widgets.collapsible import CollapsibleTitle

from chezmoi_mousse.core.str_enums import Crash, Tcss
from chezmoi_mousse.debug.debug_tab import DebugTab
from chezmoi_mousse.debug.pilot_funcs import NoChill, WithChill
from chezmoi_mousse.gui.common.actionables import (
    NavBtnVertical,
    TreeBtnGrid,
    TreeSwitchGroup,
)
from chezmoi_mousse.gui.config_tab import ConfigTab
from chezmoi_mousse.gui.init_tab import InitTab
from chezmoi_mousse.gui.interactive_tab import InteractiveTab
from chezmoi_mousse.gui.logs_tab import LogsTab
from chezmoi_mousse.gui.operate_tab import OperateTab, RightSideVertical
from chezmoi_mousse.gui.splash_screen import SplashScreen
from chezmoi_mousse.str_enums import BtnLabel

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from textual.pilot import Pilot
    from textual.widgets import TabPane
    from textual.widgets.tree import TreeNode

    from chezmoi_mousse.core.models import NodeData
    from chezmoi_mousse.gui.textual_app import ChezmoiGui

type HoverClickTypes = Button | RadioButton | Switch | CollapsibleTitle | Tab

__all__ = ["run_with_pilot"]


def run_with_pilot(app: ChezmoiGui) -> None:
    app.run(auto_pilot=_run_pilot_mode)


async def _run_pilot_mode(pilot: Pilot[object]) -> None:
    while isinstance(pilot.app.screen, SplashScreen):
        await asyncio.sleep(0.1)
    await pilot.wait_for_scheduled_animations()

    tabbed_content = pilot.app.screen.query_exactly_one(TabbedContent)
    await tabbed_content.wait_for_refresh()

    operate_tab = tabbed_content.query_exactly_one(OperateTab)
    interactive_tab = tabbed_content.query_exactly_one(InteractiveTab)
    init_tab = tabbed_content.query_exactly_one(InitTab)
    logs_tab = tabbed_content.query_exactly_one(LogsTab)
    config_tab = tabbed_content.query_exactly_one(ConfigTab)
    debug_tab = tabbed_content.query_exactly_one(DebugTab)

    for tab_pane in (
        operate_tab,
        interactive_tab,
        init_tab,
        logs_tab,
        config_tab,
        debug_tab,
    ):
        tab = tabbed_content.get_tab(tab_pane)
        await WithChill.hover_and_click(pilot, tab)
        await _explore_tabs(pilot, tab_pane)

    cm_theme = pilot.app.theme
    themes = pilot.app.available_themes.items()
    dark_themes = {name for name, theme in themes if theme.dark}
    random_dark = random.choice(list(dark_themes - {cm_theme}))

    for theme_name in [cm_theme, random_dark, cm_theme]:
        pilot.app.theme = theme_name
        await pilot.wait_for_scheduled_animations()
        await _run_op_round(pilot, tabbed_content)

    pilot.app.notify("Pilot mode completed.")


async def _explore_tabs(pilot: Pilot[object], tab_pane: TabPane) -> None:
    await NoChill.toggle_bindings(pilot, tab_pane)
    if isinstance(tab_pane, OperateTab):
        await _explore_operate_tab(pilot, tab_pane)
    elif isinstance(tab_pane, LogsTab):
        await WithChill.toggle_random_collapsible_and_scroll(pilot, tab_pane)

    elif isinstance(tab_pane, InteractiveTab):
        collapsibles = tab_pane.query(Collapsible).results()
        for collapsible in collapsibles:
            await WithChill.hover_and_click(
                pilot, collapsible.query_exactly_one(CollapsibleTitle)
            )
        await WithChill.toggle_random_collapsible_and_scroll(pilot, tab_pane)
        all_buttons = tab_pane.query_children(Button).results()
        non_op_buttons = [b for b in all_buttons if not b.has_class(Tcss.operate_btn)]
        for button in non_op_buttons:
            await WithChill.hover_and_click(pilot, button)

    elif isinstance(tab_pane, InitTab):
        all_buttons = tab_pane.query_children(Button).results()
        non_op_buttons = [b for b in all_buttons if not b.has_class(Tcss.operate_btn)]
        for button in non_op_buttons:
            await WithChill.hover_and_click(pilot, button)

    elif isinstance(tab_pane, (ConfigTab, DebugTab)):
        flat_btn_group = tab_pane.query_exactly_one(NavBtnVertical)
        buttons = deque(flat_btn_group.query_children(Button).results())
        buttons.rotate(-1)
        for button in buttons:
            await WithChill.hover_and_click(pilot, button)
            await NoChill.scroll_relevant_widget(
                pilot, tab_pane, scroll_probability=0.1
            )


async def _explore_operate_tab(pilot: Pilot[object], op_tab: OperateTab) -> None:
    radio_set = op_tab.query_exactly_one(RadioSet)
    buttons: Iterator[RadioButton] = radio_set.query_children(RadioButton).results()
    items = deque(buttons)
    items.rotate(-1)
    await WithChill.select_random_tree_node(pilot, op_tab.current_displayed_tree)
    for button in items:
        op_tab.current_displayed_tree.focus()
        radio_set.focus()
        await WithChill.hover_and_click(pilot, button)
    switch_group = pilot.app.query_exactly_one(TreeSwitchGroup)
    switch_buttons = list(switch_group.query_children(Switch).results())
    for btn in switch_buttons:
        await WithChill.hover_and_click(pilot, btn)
    for btn in reversed(switch_buttons):
        await WithChill.hover_and_click(pilot, btn)

    tree_btn_grid = op_tab.query_exactly_one(TreeBtnGrid)

    def any_expanded(node_map: dict[Path, TreeNode[NodeData]]) -> bool:
        return any(
            n
            for n in node_map.values()
            if not n.is_root and n.allow_expand and n.is_expanded
        )

    def any_collapsed(node_map: dict[Path, TreeNode[NodeData]]) -> bool:
        return any(
            n
            for n in node_map.values()
            if not n.is_root and n.allow_expand and n.is_collapsed
        )

    while any_collapsed(op_tab.current_displayed_tree.node_map):
        await NoChill.click_tree_btn(pilot, tree_btn_grid.expand_btn)

    while any_expanded(op_tab.current_displayed_tree.node_map):
        await NoChill.click_tree_btn(pilot, tree_btn_grid.collapse_btn)


async def _test_path_operations(pilot: Pilot[object], debug_tab: DebugTab) -> None:
    buttons = {button.label: button for button in debug_tab.query(Button)}
    await WithChill.hover_and_click(pilot, buttons[BtnLabel.list_paths])
    await WithChill.hover_and_click(pilot, buttons[BtnLabel.create_diffs])
    await WithChill.hover_and_click(pilot, buttons[BtnLabel.list_paths])


async def _run_op_round(pilot: Pilot[object], tabbed_content: TabbedContent) -> None:
    op_tab = tabbed_content.query_exactly_one(OperateTab)
    op_tab_btn = tabbed_content.get_tab(op_tab)
    debug_tab = tabbed_content.query_exactly_one(DebugTab)
    debug_tab_btn = tabbed_content.get_tab(debug_tab)
    tree_btn_grid = op_tab.query_exactly_one(TreeBtnGrid)
    tree_buttons = tree_btn_grid.query_children(Button).results()
    refresh_btn = next(btn for btn in tree_buttons if btn.label == BtnLabel.refresh)

    await WithChill.hover_and_click(pilot, debug_tab_btn)
    await _test_path_operations(pilot, debug_tab)

    await WithChill.hover_and_click(pilot, op_tab_btn)

    await WithChill.hover_and_click(pilot, refresh_btn)

    switches = await NoChill.get_switches(pilot)
    await WithChill.hover_and_click(pilot, random.choice(switches))
    random_tree_node = await WithChill.select_random_tree_node(
        pilot, op_tab.current_displayed_tree
    )
    assert random_tree_node.data is not None, Crash.unexpected_none

    right_side = op_tab.query_exactly_one(RightSideVertical)
    await WithChill.hover_and_click(pilot, right_side.path_info_btn)
    if random_tree_node.data.file_path:
        await WithChill.hover_and_click(pilot, right_side.contents_btn)
    if random_tree_node.data.status is not None:
        await WithChill.hover_and_click(pilot, right_side.diff_btn)
        await WithChill.hover_and_click(pilot, right_side.diff_reverse_btn)
        await WithChill.hover_and_click(pilot, right_side.diff_btn)
        await WithChill.hover_and_click(pilot, right_side.git_view_btn)

    interactive_tab = pilot.app.query_exactly_one(InteractiveTab)

    await WithChill.toggle_random_collapsible_and_scroll(pilot, interactive_tab)
