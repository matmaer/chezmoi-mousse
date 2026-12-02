from __future__ import annotations

from typing import TYPE_CHECKING

from chezmoi_mousse.str_enums import ContainerName, LabelStr, RichLogName, TreeName

if TYPE_CHECKING:
    from chezmoi_mousse.str_enums import BtnLabel

__all__ = ["AppIds"]


class AppIds:
    def __init__(self, tab_label: BtnLabel) -> None:
        self.tab_label = tab_label
        self.container = _ContainerIds(self)
        self.richlog = _RichLogIds(self)
        self.switch = _SwitchIds(self)
        self.tree = _TreeIds(self)

    def container_id(self, qid: str = "", *, name: ContainerName) -> str:
        return f"{qid}{self.tab_label.name}_{name.name}_id"

    def switch_id(self, qid: str = "", *, switch_label: LabelStr) -> str:
        return f"{qid}{self.tab_label.name}_{switch_label.name}_switch_id"

    def richlog_id(self, qid: str = "", *, richlog: RichLogName) -> str:
        return f"{qid}{self.tab_label.name}_{richlog.name}_id"

    def tree_id(self, qid: str = "", *, tree_name: TreeName) -> str:
        return f"{qid}{self.tab_label.name}_{tree_name.name}_tree_id"


class _ContainerIds:
    def __init__(self, ids: AppIds) -> None:
        self.cat_config: str = ids.container_id(name=ContainerName.cat_config)
        self.color_vars: str = ids.container_id(name=ContainerName.color_vars)
        self.debug_log: str = ids.container_id(name=ContainerName.debug_log)
        self.dev_container: str = ids.container_id(name=ContainerName.dev_container)
        self.diagram: str = ids.container_id(name=ContainerName.diagram)
        self.doctor: str = ids.container_id(name=ContainerName.doctor)
        self.dom_nodes: str = ids.container_id(name=ContainerName.dom_nodes)
        self.dump_config: str = ids.container_id(name=ContainerName.dump_config)
        self.ignored: str = ids.container_id(name=ContainerName.git_ignored)
        self.env_vars: str = ids.container_id(name=ContainerName.env_vars)
        self.template_data: str = ids.container_id(name=ContainerName.template_data)
        self.test_paths: str = ids.container_id(name=ContainerName.test_paths)
        self.test_paths_q: str = f"#{self.test_paths}"
        # interactive tab containers
        self.run_command: str = ids.container_id(name=ContainerName.run_command)
        self.run_command_q: str = f"#{self.run_command}"
        self.history: str = ids.container_id(name=ContainerName.history)
        self.history_q: str = f"#{self.history}"


class _RichLogIds:
    def __init__(self, ids: AppIds) -> None:
        self.debug: str = ids.richlog_id(richlog=RichLogName.debug_logger)
        self.dom_nodes: str = ids.richlog_id(richlog=RichLogName.dom_node_logger)
        self.dom_nodes_q: str = f"#{self.dom_nodes}"
        self.env_vars: str = ids.richlog_id(richlog=RichLogName.env_var_logger)
        self.env_vars_q: str = f"#{self.env_vars}"
        self.memory: str = ids.richlog_id(richlog=RichLogName.memory_usage_logger)


class _SwitchIds:
    def __init__(self, ids: AppIds) -> None:

        self.show_unchanged: str = ids.switch_id(switch_label=LabelStr.show_unchanged)
        self.show_unchanged_q: str = f"#{self.show_unchanged}"

        self.show_unmanaged: str = ids.switch_id(switch_label=LabelStr.show_unmanaged)
        self.show_unmanaged_q: str = f"#{self.show_unmanaged}"

        self.extended_view: str = ids.switch_id(switch_label=LabelStr.extended_view)
        self.extended_view_q: str = f"#{self.extended_view}"

        self.enable_guess: str = ids.switch_id(switch_label=LabelStr.enable_guess)
        self.enable_guess_q: str = f"#{self.enable_guess}"


class _TreeIds:
    def __init__(self, ids: AppIds) -> None:

        # MANAGED TREES

        # status trees never include managed without status
        self.managed_sp: str = ids.tree_id(tree_name=TreeName.managed_sp)
        self.managed_sp_q: str = f"#{self.managed_sp}"
        # managed trees always with unchanged
        self.managed_amp: str = ids.tree_id(tree_name=TreeName.managed_amp)
        self.managed_amp_q: str = f"#{self.managed_amp}"

        # MANAGED PLUS UN_MANAGED TREES

        # filtered plus tree status paths
        self.filtered_unman_sp: str = ids.tree_id(tree_name=TreeName.filtered_unman_sp)
        self.filtered_unman_sp_q: str = f"#{self.filtered_unman_sp}"
        # filtered plus all managed paths
        self.filtered_unman_amp: str = ids.tree_id(
            tree_name=TreeName.filtered_unman_amp
        )
        self.filtered_unman_amp_q: str = f"#{self.filtered_unman_amp}"

        # EXTENDED TREE
        self.extended: str = ids.tree_id(tree_name=TreeName.extended)
        self.extended_q: str = f"#{self.extended}"
