import ast
from typing import TYPE_CHECKING

import pytest
from static_tests._ast_nodes import NodeData, NodeDb, format_issues

if TYPE_CHECKING:
    from static_tests._ast_nodes import NDSet

type EnumMembersDict = dict[NodeData, set[NodeData]]


def _extract_enum_members(node_db: NodeDb) -> EnumMembersDict:
    enum_members: EnumMembersDict = {}

    class_nodes = node_db.by_type.get(ast.ClassDef.__name__, set())
    for class_node in class_nodes:
        if not class_node.is_enum_class:
            continue

        members = {
            child
            for child in class_node.children
            if child.node_type == "Assign"
            and isinstance(child.ast_node, ast.Assign)
            and len(child.ast_node.targets) == 1
            and isinstance(child.ast_node.targets[0], ast.Name)
        }
        if members:
            enum_members[class_node] = members

    return enum_members


def _get_class_aliases(node_db: NodeDb, class_name: str) -> set[str]:
    aliases: set[str] = set()
    for imp_node in node_db.by_type.get(ast.ImportFrom.__name__, set()):
        assert isinstance(imp_node.ast_node, ast.ImportFrom)
        for alias in imp_node.ast_node.names:
            if alias.name == class_name and alias.asname:
                aliases.add(alias.asname)
    return aliases


def _check_alternative_usage(
    node_db: NodeDb, class_names: set[str], member_names: set[str]
) -> set[str]:
    for loop_type in (ast.For.__name__, ast.comprehension.__name__):
        for loop_node in node_db.by_type.get(loop_type, set()):
            ast_node = loop_node.ast_node
            assert isinstance(ast_node, (ast.For, ast.comprehension))
            if isinstance(ast_node.iter, ast.Name) and ast_node.iter.id in class_names:
                return set(member_names)

    for call_node in node_db.by_type.get(ast.Call.__name__, set()):
        assert isinstance(call_node.ast_node, ast.Call)
        func = call_node.ast_node.func
        if isinstance(func, ast.Name) and func.id in class_names:
            return set(member_names)

    used_members: set[str] = set()
    for sub_node in node_db.by_type.get(ast.Subscript.__name__, set()):
        assert isinstance(sub_node.ast_node, ast.Subscript)
        value = sub_node.ast_node.value
        slice_node = sub_node.ast_node.slice

        if (
            isinstance(value, ast.Name)
            and value.id in class_names
            and isinstance(slice_node, ast.Constant)
            and isinstance(slice_node.value, str)
            and slice_node.value in member_names
        ):
            used_members.add(slice_node.value)

    return used_members


def get_unused(node_db: NodeDb) -> list[tuple[str, str, str]]:
    enum_members = _extract_enum_members(node_db)
    attr_nodes: NDSet = node_db.by_type.get(ast.Attribute.__name__, set())
    name_nodes: NDSet = node_db.by_type.get(ast.Name.__name__, set())
    issue_list: list[tuple[str, str, str]] = []

    for class_node, members in enum_members.items():
        assert isinstance(class_node.ast_node, ast.ClassDef)
        class_name = class_node.ast_node.name
        class_names = {class_name} | _get_class_aliases(node_db, class_name)
        member_names = {m.enum_member_name for m in members}

        classmethod_nodes = [
            child
            for child in class_node.children
            if child.node_type == ast.FunctionDef.__name__
            and isinstance(child.ast_node, ast.FunctionDef)
            and "classmethod" in child.decorator_names
        ]

        used_externally = _check_alternative_usage(node_db, class_names, member_names)
        used_internally: set[str] = set()

        for attr in attr_nodes:
            if (
                isinstance(attr.ast_node, ast.Attribute)
                and attr.str_rep in member_names
                and isinstance(attr.ast_node.value, ast.Name)
                and (
                    attr.ast_node.value.id in class_names
                    or (
                        attr.ast_node.value.id == "cls"
                        and any(attr.is_inside(m) for m in classmethod_nodes)
                    )
                )
            ):
                used_externally.add(attr.str_rep)

        for name in name_nodes:
            if (
                isinstance(name.ast_node, ast.Name)
                and name.str_rep in member_names
                and isinstance(name.ast_node.ctx, ast.Load)
                and name.is_inside(class_node)
            ):
                used_internally.add(name.str_rep)

        for member_node in members:
            member_name = member_node.enum_member_name
            loc_str = f"{member_node.rel_path}:{member_node.lineno}"

            if member_name.startswith("_"):
                if member_name not in used_internally:
                    issue_list.append(
                        (
                            f"{class_name}.{member_name}",
                            loc_str,
                            "Private member(s) internally not in use",
                        )
                    )
                continue

            if member_name in used_externally:
                continue

            if member_name in used_internally:
                issue_list.append(
                    (f"{class_name}.{member_name}", loc_str, "Member(s) can be private")
                )
            else:
                issue_list.append(
                    (f"{class_name}.{member_name}", loc_str, "Member(s) not accessed")
                )

    return sorted(issue_list)


def test_enum_members(node_db: NodeDb) -> None:
    issues = get_unused(node_db)
    if issues:
        pytest.fail(format_issues(issues))
