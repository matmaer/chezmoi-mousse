"""ChezmoiGUI calls these methods. It contains no parallel execution as ChezmoiGui
delegates worker management to textul.

This module, chezmoi.py is receiving what to call, plus an optional callback.

It makes sure process.py receives the correct args, calls parser functions if needed and
stores outputs in store.py if needed.

When all is said and done, send "pizza time" so any callbacks can run.
"""

from typing import TYPE_CHECKING

from chezmoi_mousse.core.models import CommandResult

if TYPE_CHECKING:
    from collections.abc import Callable

type UiWorkCallback = Callable[[CommandResult], object]
