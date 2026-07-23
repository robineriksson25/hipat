class Fetcher:
    """Simple key-value store that falls back to defaults for missing keys."""
    def __init__(self, defaultVals, **kw):
        self.defaultVals = defaultVals
        self.kw = kw

    def fetch(self, var):
        """Return the value for `var` from kwargs, or the default if absent."""
        return self.kw.get(var, self.defaultVals[var])