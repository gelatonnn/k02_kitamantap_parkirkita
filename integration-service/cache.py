from collections import OrderedDict
from time import monotonic

from adapters import UpstreamNotFound, UpstreamUnavailable


class LastSuccessfulResponse:
    def __init__(self, max_age, max_entries=128):
        self.max_age = max_age
        self.max_entries = max_entries
        self.entries = OrderedDict()

    async def fetch(self, key, load, *args, **kwargs):
        try:
            result = await load(*args, **kwargs)
        except UpstreamNotFound:
            self.entries.pop(key, None)
            raise
        except UpstreamUnavailable:
            entry = self.entries.get(key)
            if entry is None or monotonic() - entry[0] > self.max_age:
                self.entries.pop(key, None)
                raise
            self.entries.move_to_end(key)
            return entry[1], True

        if self.max_age:
            self.entries[key] = (monotonic(), result)
            self.entries.move_to_end(key)
            if len(self.entries) > self.max_entries:
                self.entries.popitem(last=False)
        return result, False
