import ast
from typing import TYPE_CHECKING

import pytest
from static_tests._ast_nodes import NodeData, NodeDb, format_issues

if TYPE_CHECKING:
    from static_tests._ast_nodes import NDSet

IGNORED_MODULE_VARS = {"__all__"}
DESCRIPTOR_FACTORIES = {"reactive", "var"}
TEXTUAL_REACTIVE_ATTRS = {"guide_depth", "show_root"}


def _find_enclosing_class(node: NodeData) -> str:
    current = node.parent
    while current:
        if current.node_type == "ClassDef":
            assert isinstance(current.ast_node, ast.ClassDef)
            return current.ast_node.name
        current = current.parent
    return ""


def _is_reactive_or_descriptor(assign_node: NodeData) -> bool:
    val = getattr(assign_node.ast_node, "value", None)
    if isinstance(val, ast.Call):
        if isinstance(val.func, ast.Name) and val.func.id in DESCRIPTOR_FACTORIES:
            return True
        if (
            isinstance(val.func, ast.Attribute)
            and val.func.attr in DESCRIPTOR_FACTORIES
        ):
            return True
    return False


def get_variable_issues(node_db: NodeDb) -> list[tuple[str, str, str]]:
    issue_list: list[tuple[str, str, str]] = []
    assign_nodes: NDSet = set()
    for type_name in (ast.Assign.__name__, ast.AnnAssign.__name__):
        assign_nodes.update(node_db.by_type.get(type_name, set()))

    attr_nodes: NDSet = node_db.by_type.get(ast.Attribute.__name__, set())
    name_nodes: NDSet = node_db.by_type.get(ast.Name.__name__, set())

    exported_names: set[str] = {
        name
        for assign in assign_nodes
        if assign.target_name == "__all__" and assign.export_names
        for name in assign.export_names
    }

    module_vars: dict[str, NodeData] = {}
    class_vars: dict[tuple[str, str], NodeData] = {}
    instance_vars: dict[tuple[str, str], NodeData] = {}

    for assign_node in assign_nodes:
        var_name = assign_node.target_name
        if not var_name or var_name.startswith("_"):
            continue

        if _is_reactive_or_descriptor(assign_node):
            continue

        ast_node = assign_node.ast_node
        assert isinstance(ast_node, (ast.Assign, ast.AnnAssign))

        if assign_node.is_top_level:
            is_plain_name = (
                isinstance(ast_node.target, ast.Name)
                if isinstance(ast_node, ast.AnnAssign)
                else len(ast_node.targets) == 1
                and isinstance(ast_node.targets[0], ast.Name)
            )
            if not is_plain_name:
                continue
            if var_name not in IGNORED_MODULE_VARS and var_name not in exported_names:
                module_vars[var_name] = assign_node
            continue

        enclosing = _find_enclosing_class(assign_node)
        if not enclosing:
            continue

        if assign_node.parent and assign_node.parent.node_type == "ClassDef":
            assert isinstance(assign_node.parent.ast_node, ast.ClassDef)
            if assign_node.parent.is_enum_class:
                continue
            if (
                "dataclass" in assign_node.parent.decorator_names
                and isinstance(ast_node, ast.AnnAssign)
                and isinstance(ast_node.target, ast.Name)
            ):
                continue
            if isinstance(ast_node, ast.AnnAssign) and ast_node.value is None:
                continue
            if not var_name.isupper():
                class_vars[(enclosing, var_name)] = assign_node
        else:
            if var_name in TEXTUAL_REACTIVE_ATTRS:
                continue
            target = (
                ast_node.target
                if isinstance(ast_node, ast.AnnAssign)
                else ast_node.targets[0]
                if len(ast_node.targets) == 1
                else None
            )
            if (
                isinstance(target, ast.Attribute)
                and isinstance(target.value, ast.Name)
                and target.value.id == "self"
            ):
                instance_vars[(enclosing, var_name)] = assign_node

    loaded_module_vars: set[str] = {
        name_node.target_name
        for name_node in name_nodes
        if name_node.is_load_context
        and name_node.target_name
        and not name_node.target_name.startswith("_")
    }
    loaded_attributes: set[str] = {
        attr_node.target_name
        for attr_node in attr_nodes
        if attr_node.is_load_context
        and attr_node.target_name
        and not attr_node.target_name.startswith("_")
    }

    for var_name, node in module_vars.items():
        if var_name not in loaded_module_vars and var_name not in loaded_attributes:
            issue_list.append(
                (
                    var_name,
                    f"{node.rel_path}:{node.lineno}",
                    "Module variable(s) never loaded",
                )
            )

    for (class_name, var_name), node in class_vars.items():
        if var_name not in loaded_attributes and var_name not in loaded_module_vars:
            issue_list.append(
                (
                    f"{class_name}.{var_name}",
                    f"{node.rel_path}:{node.lineno}",
                    "Class variable(s) never loaded",
                )
            )

    for (class_name, var_name), node in instance_vars.items():
        if var_name not in loaded_attributes:
            issue_list.append(
                (
                    f"{class_name}.{var_name}",
                    f"{node.rel_path}:{node.lineno}",
                    "Instance attribute(s) never loaded",
                )
            )

    return issue_list


def test_variables(node_db: NodeDb) -> None:
    issues = get_variable_issues(node_db)
    if issues:
        pytest.fail(format_issues(issues))
