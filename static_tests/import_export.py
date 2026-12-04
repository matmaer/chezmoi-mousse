import ast
from typing import TYPE_CHECKING

import pytest
from static_tests._ast_nodes import NodeData, NodeDb, format_issues

if TYPE_CHECKING:
    from static_tests._ast_nodes import NDSet

type ExportDict = dict[str, set[str]]
type ExportNodeDict = dict[str, NodeData]


def _get_defined_exports(node_db: NodeDb) -> tuple[ExportDict, ExportNodeDict]:
    defined_exports: ExportDict = {}
    export_nodes: ExportNodeDict = {}

    for assign_node in node_db.by_type.get(ast.Assign.__name__, set()):
        if assign_node.target_name == "__all__":
            mod_name = assign_node.module_qualname
            defined_exports[mod_name] = assign_node.export_names
            export_nodes[mod_name] = assign_node

    return defined_exports, export_nodes


def get_issues(node_db: NodeDb) -> list[tuple[str, str, str]]:
    issue_list: list[tuple[str, str, str]] = []
    defined_exports, export_nodes = _get_defined_exports(node_db)

    known_modules = {
        next(iter(nodes)).module_qualname for nodes in node_db.by_path.values() if nodes
    }

    import_tracker: dict[tuple[str, str], set[str]] = {}

    import_from_nodes: NDSet = node_db.by_type.get(ast.ImportFrom.__name__, set())
    for imp_node in import_from_nodes:
        assert isinstance(imp_node.ast_node, ast.ImportFrom)
        module = imp_node.ast_node.module
        if not module or not module.startswith("chezmoi_mousse"):
            continue

        for alias in imp_node.ast_node.names:
            if f"{module}.{alias.name}" in known_modules:
                continue
            import_tracker.setdefault((module, alias.name), set()).add(
                imp_node.module_qualname
            )

    # 1. Modules imported from externally without __all__
    for src_module in {src for src, _ in import_tracker}:
        if src_module not in defined_exports and any(
            consumer != src_module
            for (s, _), consumers in import_tracker.items()
            if s == src_module
            for consumer in consumers
        ):
            issue_list.append(
                (
                    src_module,
                    "not available",
                    "Module(s) without '__all__' var, but other modules import from it",
                )
            )

    # 2. Symbols imported externally but missing from __all__
    for (src_module, symbol), consumers in import_tracker.items():
        if (
            consumers - {src_module}
            and src_module in defined_exports
            and symbol not in defined_exports[src_module]
        ):
            issue_list.append(
                (
                    f"{src_module}.{symbol}",
                    "not available",
                    "Symbol(s) imported but not exported in __all__",
                )
            )

    # 3. Unused __all__ entries
    for src_module, exports in defined_exports.items():
        node = export_nodes[src_module]
        loc_str = f"{node.rel_path}:{node.lineno}"

        for symbol in exports:
            if not (import_tracker.get((src_module, symbol), set()) - {src_module}):
                issue_list.append(
                    (
                        f"{src_module}.{symbol}",
                        loc_str,
                        "Symbol(s) exported in __all__ but never imported",
                    )
                )

    return issue_list


def test_import_export(node_db: NodeDb) -> None:
    issues = get_issues(node_db)
    if issues:
        pytest.fail(format_issues(issues))
