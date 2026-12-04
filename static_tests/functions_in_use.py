import ast
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from static_tests._ast_nodes import NodeData, NodeDb, format_issues

if TYPE_CHECKING:
    from static_tests._ast_nodes import NDSet

EXCLUDE_CLASSES = {"DebugLog", "CustomScrollBarRender"}
EXCLUDE_MODULES = {Path("debug", "utils.py")}

TEXTUAL_EXCLUSIONS = {
    "compose",
    "render",
    "render_line",
    "render_lines",
    "filter_paths",
    "check_action",
    "action_",
    "watch_",
    "on_",
    "validate_",
    "compute_",
}


def _find_enclosing_class(node: NodeData) -> str:
    curr = node.parent
    while curr:
        if curr.node_type == "ClassDef":
            assert isinstance(curr.ast_node, ast.ClassDef)
            return curr.ast_node.name
        curr = curr.parent
    return "module"


def get_function_issues(node_db: NodeDb) -> list[tuple[str, str, str]]:
    issue_list: list[tuple[str, str, str]] = []

    func_type_names = (ast.FunctionDef.__name__, ast.AsyncFunctionDef.__name__)
    func_nodes: NDSet = set()
    for name in func_type_names:
        func_nodes.update(node_db.by_type.get(name, set()))

    attr_nodes: NDSet = node_db.by_type.get(ast.Attribute.__name__, set())
    name_nodes: NDSet = node_db.by_type.get(ast.Name.__name__, set())

    module_functions: dict[str, NodeData] = {}
    for node in func_nodes:
        if node.is_top_level and not node.is_dunder:
            module_functions[node.function_name] = node

    class_methods: dict[tuple[str, str], NodeData] = {}
    for node in func_nodes:
        if node.is_dunder or node.file_path in EXCLUDE_MODULES:
            continue

        parent = node.parent
        if parent and parent.node_type == "ClassDef":
            assert isinstance(parent.ast_node, ast.ClassDef)
            class_name = parent.ast_node.name
            if class_name in EXCLUDE_CLASSES:
                continue

            method_name = node.function_name
            if (
                "on" in node.decorator_names
                or method_name in TEXTUAL_EXCLUSIONS
                or any(method_name.startswith(entry) for entry in TEXTUAL_EXCLUSIONS)
            ):
                continue

            class_methods[(class_name, method_name)] = node

    module_func_file_usages: dict[str, set[str]] = {}
    method_class_usages: dict[str, set[str]] = {}

    for attr_node in attr_nodes:
        if not attr_node.is_load_context:
            continue
        assert isinstance(attr_node.ast_node, ast.Attribute)
        attr_name = attr_node.ast_node.attr
        enclosing_class = _find_enclosing_class(attr_node)

        method_class_usages.setdefault(attr_name, set()).add(enclosing_class)
        module_func_file_usages.setdefault(attr_name, set()).add(attr_node.rel_path)

    for name_node in name_nodes:
        if not name_node.is_load_context:
            continue
        assert isinstance(name_node.ast_node, ast.Name)
        identifier = name_node.ast_node.id
        enclosing_class = _find_enclosing_class(name_node)

        module_func_file_usages.setdefault(identifier, set()).add(name_node.rel_path)
        method_class_usages.setdefault(identifier, set()).add(enclosing_class)

    for func_name, node in module_functions.items():
        file_usages = module_func_file_usages.get(func_name, set())
        is_private = func_name.startswith("_")
        loc_str = f"{node.rel_path}:{node.lineno}"

        if not file_usages:
            issue_list.append((func_name, loc_str, "Function(s) not in use"))
        elif file_usages == {node.rel_path} and not is_private:
            issue_list.append((func_name, loc_str, "Function(s) can be private"))

    for (class_name, method_name), node in class_methods.items():
        class_usages = method_class_usages.get(method_name, set())
        is_private = method_name.startswith("_")
        loc_str = f"{node.rel_path}:{node.lineno}"

        if not class_usages:
            issue_list.append(
                (f"{class_name}.{method_name}", loc_str, "Function(s) not in use")
            )
        elif class_usages == {class_name} and not is_private:
            issue_list.append(
                (f"{class_name}.{method_name}", loc_str, "Function(s) can be private")
            )

    return issue_list


def test_functions(node_db: NodeDb) -> None:
    issues = get_function_issues(node_db)
    if issues:
        pytest.fail(format_issues(issues))
