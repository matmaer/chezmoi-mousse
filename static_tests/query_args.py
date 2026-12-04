import ast
import re

import pytest
from static_tests._ast_nodes import NodeDb, format_issues

QUERY_ONE = "query_one"
QUERY_EXACTLY_ONE = "query_exactly_one"


def check_valid_select_type(arg: ast.expr) -> str | None:
    valid = False
    if isinstance(arg, ast.Name):
        valid = bool(re.fullmatch(r"[_A-Z][A-Za-z]*[a-z]", arg.id))
    elif isinstance(arg, ast.Attribute):
        valid = bool(re.fullmatch(r"[_A-Z][A-Za-z]*[a-z]", arg.attr))
    if not valid:
        return "unexpected select type"
    return None


def check_query_call(call_node: ast.Call, func_name: str) -> str | None:
    if func_name == QUERY_EXACTLY_ONE:
        if len(call_node.args) != 1:
            return f"expected 1 arg, got {len(call_node.args)}"
        return check_valid_select_type(call_node.args[0])

    if func_name == QUERY_ONE:
        if len(call_node.args) != 2:
            return "expected id and select type"
        selector_arg, select_type = call_node.args[0], call_node.args[1]
        if not isinstance(
            selector_arg, ast.Attribute
        ) or not selector_arg.attr.endswith("q"):
            return "id is not a dotted lookup ending in 'q'"
        return check_valid_select_type(select_type)

    return None


def get_issues(node_db: NodeDb) -> list[tuple[str, str, str]]:
    q_one_nodes = node_db.by_name.get(QUERY_ONE, set())
    q_exactly_one_nodes = node_db.by_name.get(QUERY_EXACTLY_ONE, set())
    issue_list: list[tuple[str, str, str]] = []

    for data in q_one_nodes | q_exactly_one_nodes:
        if not isinstance(data.ast_node, ast.Call) or not isinstance(data.str_rep, str):
            continue

        reason = check_query_call(data.ast_node, data.str_rep)
        if reason is not None:
            issue_list.append(
                (ast.unparse(data.ast_node), f"{data.rel_path}:{data.lineno}", reason)
            )
    return issue_list


def test_query_args(node_db: NodeDb) -> None:
    issues = get_issues(node_db)
    if issues:
        pytest.fail(format_issues(issues))
