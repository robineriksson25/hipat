class Fetcher:
    def __init__(self, defaultVals, **kw):
        self.defaultVals = defaultVals
        self.kw = kw

    def fetch(self, var):
        return self.kw.get(var, self.defaultVals[var])