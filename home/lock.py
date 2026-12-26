"""One job at a time may change the agent or its journal: command line, owner page or daily check."""

import contextlib
import fcntl

from .journal import Journal


class Busy(RuntimeError):
    pass


@contextlib.contextmanager
def alone(journal: Journal):
    journal.folder.mkdir(parents=True, exist_ok=True)
    with (journal.folder / "lock").open("w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Busy("something else is working on the agent's memory. Try again in a minute") from None
        yield
