from __future__ import annotations

from textual.message import Message

__all__ = ["ShowTreeQidMsg"]


class ShowTreeQidMsg(Message):
    def __init__(self, tree_id_q: str) -> None:
        self.tree_id_q = tree_id_q
        super().__init__()
