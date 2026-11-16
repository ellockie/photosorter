"""The run journal: every applied change, written so it can be replayed backwards (T3).
"""

import datetime
import json

from .base import (
    canonicalise, extended_path,
)

# --------------------------------------------------------------------------
# Journal
# --------------------------------------------------------------------------


class Journal:
    """An append-only record of what an applied run did.

    Opened and closed around each write rather than held open: it lives in the
    target's own __LOGS (J1), inside the tree step 3 walks, and a file this
    tool still had a handle on could not be renamed. The walk skips __LOGS by
    name, but an explicit --journal can put it anywhere (J3).
    """

    def __init__(self, path):
        self.path = path

    def write(self, event, **fields):
        if self.path is None:
            return
        record = {
            "at": canonicalise.stamps.format_stamp(datetime.datetime.now()),
            "event": event,
        }
        record.update(fields)
        try:
            with open(extended_path(self.path), "a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError:
            # A journal that cannot be written must not end a run that is
            # otherwise fine; the console output is the primary record.
            self.path = None
