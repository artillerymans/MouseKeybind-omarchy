"""Two-stage targeting with optional recursive precision selection."""
from .model import HintSession


class Selection:
    def __init__(self, rect, columns=24, rows=14, alphabet='asdfghjklqwertyuiopzxcvbnm'):
        self.root = rect
        self.columns, self.rows, self.alphabet = columns, rows, alphabet
        self.fine = False
        self.precision = False
        self.history = []
        self.session = HintSession(rect, columns=columns, rows=rows, alphabet=alphabet)

    @property
    def center(self):
        return self.session.rect.center

    def type(self, char, refine=False):
        if self.precision and max(self.session.rect.width, self.session.rect.height) <= 1:
            return None
        match = self.session.feed(char)
        if match is None:
            return None
        if self.fine:
            if not self.precision and not refine:
                return match.center
            self.history.append(self.session)
            self.precision = True
            self.session = HintSession(match.rect, columns=3, rows=3, alphabet='123456789')
            return None
        self.fine = True
        self.session = HintSession(match.rect, columns=6, rows=6, alphabet=self.alphabet)
        return None

    def back(self):
        if self.session.prefix:
            self.session.backspace()
        elif self.precision:
            self.session = self.history.pop()
            self.precision = bool(self.history)
        elif self.fine:
            self.fine = False
            self.session = HintSession(self.root, columns=self.columns, rows=self.rows, alphabet=self.alphabet)
