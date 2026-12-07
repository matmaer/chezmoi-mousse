from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from static_tests._ast_nodes import format_issues

from chezmoi_mousse.core.str_enums import Tcss

if TYPE_CHECKING:
    from static_tests._ast_nodes import NodeData, NodeDb


EXCLUDE_TCSS_CLASSES = {"-visible"}
ADDITIONAL_TYPE_SELECTORS = {"Contents", "Toast", "ToggleButton"}


class GuiTcss:
    def __init__(self) -> None:
        self.path = Path("src", "chezmoi_mousse", "gui", "gui.tcss")
        self.lines: list[str] = self._get_relevant_tcss_lines(self.path)
        self.class_selectors: set[str] = self._extract_tcss_classes(self.lines)
        self.type_selectors: set[str] = self._extract_type_selectors(self.lines)

    def _get_relevant_tcss_lines(self, tcss_path: Path) -> list[str]:
        raw_lines = tcss_path.read_text(encoding="utf-8").splitlines()
        return [
            line
            for line in raw_lines
            if line.strip()
            and not line.strip().startswith(("/", "*", "#"))
            and ";" not in line
            and "}" not in line
            and "--" not in line
        ]

    def _extract_tcss_classes(self, lines: list[str]) -> set[str]:
        text = " ".join(lines)
        # Extracts all class selectors (e.g. `.flat_button`)
        pattern = r"\.([a-zA-Z0-9_-]+)\b"
        matches = re.findall(pattern, text)
        return {m for m in matches if m not in EXCLUDE_TCSS_CLASSES}

    def _extract_type_selectors(self, lines: list[str]) -> set[str]:
        # Extracts PascalCase type selectors (e.g. `ManagedTree`)
        pattern = r"\b([A-Z][A-Za-z]+)\b"
        matches: set[str] = set()
        for line in lines:
            matches.update(re.findall(pattern, line))
        return matches


gui_tcss = GuiTcss()


def check_tcss_classes_in_enum() -> list[tuple[str, str, str]]:
    # check TCSS classes used in gui.tcss exist in the Tcss StrEnum

    tcss_enum_members = {member.value for member in Tcss}

    issues: list[tuple[str, str, str]] = []
    for cls_name in gui_tcss.class_selectors:
        if cls_name not in tcss_enum_members:
            issues.append(
                (f".{cls_name}", "gui.tcss", "TCSS class not defined in Tcss StrEnum")
            )

    return issues


def check_tcss_type_selectors(node_db: NodeDb) -> list[tuple[str, str, str]]:
    valid_python_classes = {
        data.ast_node.name
        for data in node_db.by_type.get(ast.ClassDef.__name__, set())
        if isinstance(data.ast_node, ast.ClassDef)
    }
    valid_type_selectors = (
        valid_python_classes | node_db.textual_imports | ADDITIONAL_TYPE_SELECTORS
    )

    issues: list[tuple[str, str, str]] = []
    for selector in sorted(gui_tcss.type_selectors):
        if selector not in valid_type_selectors:
            issues.append(
                (
                    selector,
                    "gui.tcss",
                    "TCSS type selector does not match any known Python class",
                )
            )

    return issues


def _validate_tcss_expr(
    *, expr: ast.expr, node_data: NodeData, issues: list[tuple[str, str, str]]
) -> None:
    loc = f"{node_data.rel_path}:{node_data.lineno or 0}"
    if (
        isinstance(expr, ast.Constant)
        and isinstance(expr.value, str)
        and expr.value not in EXCLUDE_TCSS_CLASSES
    ):
        issues.append(
            (
                ast.unparse(expr),
                loc,
                "Hardcoded string literal used instead of Tcss enum",
            )
        )


def check_hardcoded_tcss_strings(node_db: NodeDb) -> list[tuple[str, str, str]]:
    issues: list[tuple[str, str, str]] = []

    for node_data in node_db.by_type.get(ast.Call.__name__, set()):
        assert isinstance(node_data.ast_node, ast.Call)
        call = node_data.ast_node

        exprs: list[ast.expr] = [
            kw.value for kw in call.keywords if kw.arg == "classes"
        ]
        if (
            isinstance(call.func, ast.Attribute)
            and call.func.attr == "add_class"
            and call.args
        ):
            exprs.append(call.args[0])

        for expr in exprs:
            _validate_tcss_expr(expr=expr, node_data=node_data, issues=issues)

    return issues


def get_tcss_issues(node_db: NodeDb) -> list[tuple[str, str, str]]:
    issues: list[tuple[str, str, str]] = []
    issues.extend(check_tcss_classes_in_enum())
    issues.extend(check_tcss_type_selectors(node_db))
    issues.extend(check_hardcoded_tcss_strings(node_db))
    return issues


def test_tcss(node_db: NodeDb) -> None:

    issues = get_tcss_issues(node_db)
    if issues:
        pytest.fail(format_issues(issues))
