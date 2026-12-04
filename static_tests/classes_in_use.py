import ast
from typing import TYPE_CHECKING

import pytest
from static_tests._ast_nodes import NodeDb, format_issues

if TYPE_CHECKING:
    from static_tests._ast_nodes import NDSet, NodeData

EXCLUDE_CLASSES = {"ClassInstanceTracker", "DebugLog"}


def get_class_issues(node_db: NodeDb) -> list[tuple[str, str, str]]:
    class_nodes: NDSet = node_db.by_type.get(ast.ClassDef.__name__, set())
    name_nodes: NDSet = node_db.by_type.get(ast.Name.__name__, set())
    attr_nodes: NDSet = node_db.by_type.get(ast.Attribute.__name__, set())
    identifier_nodes = name_nodes | attr_nodes

    issue_list: list[tuple[str, str, str]] = []

    defined_classes: dict[str, NodeData] = {}
    for node in class_nodes:
        assert isinstance(node.ast_node, ast.ClassDef)
        class_name = node.ast_node.name
        if class_name not in EXCLUDE_CLASSES:
            defined_classes[class_name] = node

    class_file_usages: dict[str, set[str]] = {}

    for identifier_node in identifier_nodes:
        if not identifier_node.is_load_context:
            continue
        class_name = identifier_node.str_rep
        if not class_name or class_name not in defined_classes:
            continue

        class_node = defined_classes[class_name]
        if identifier_node.is_inside(class_node):
            continue

        class_file_usages.setdefault(class_name, set()).add(identifier_node.rel_path)

    for class_name, class_node in defined_classes.items():
        file_usages = class_file_usages.get(class_name, set())
        is_private = class_name.startswith("_")
        loc_str = f"{class_node.rel_path}:{class_node.lineno}"

        if not file_usages:
            issue_list.append((class_name, loc_str, "Unused class(es)"))
        elif class_name in node_db.textual_subclass_names:
            continue
        elif file_usages == {class_node.rel_path} and not is_private:
            issue_list.append((class_name, loc_str, "Class(es) can be private"))

    return issue_list


def test_classes_in_use(node_db: NodeDb) -> None:
    issues = get_class_issues(node_db)
    if issues:
        pytest.fail(format_issues(issues))
