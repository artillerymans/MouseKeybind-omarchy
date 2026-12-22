"""Three-stage targeting with optional recursive precision selection."""
import math

from .model import HintSession


def _single_letter_dimensions(columns, rows, alphabet):
    """Choose a grid shape that fits one label character in every cell.

    Existing configuration files may request more cells than the alphabet can
    name.  Keep those files usable by preserving their approximate aspect ratio
    while reducing the effective grid to the largest practical one-character
    layout.
    """
    capacity = len(alphabet)
    if columns * rows <= capacity:
        return columns, rows
    ratio = max(columns / rows, 1 / capacity)
    candidates = [
        (candidate_columns, candidate_rows)
        for candidate_columns in range(1, capacity + 1)
        for candidate_rows in range(1, capacity + 1)
        if candidate_columns * candidate_rows <= capacity
    ]
    return min(
        candidates,
        key=lambda shape: (
            abs(math.log((shape[0] / shape[1]) / ratio))
            + 0.4 * (capacity - shape[0] * shape[1]) / capacity,
        ),
    )


class Selection:
    def __init__(self, rect, columns=24, rows=14, alphabet='asdfghjklqwertyuiopzxcvbnm'):
        self.root = rect
        self.columns, self.rows, self.alphabet = columns, rows, alphabet
        self.coarse_columns, self.coarse_rows = _single_letter_dimensions(
            columns, rows, alphabet
        )
        self.fine_columns, self.fine_rows = _single_letter_dimensions(6, 6, alphabet)
        self.level = 1
        self.fine = False
        self.precision = False
        self.history = []
        self.level_history = []
        self.session = HintSession(
            rect,
            columns=self.coarse_columns,
            rows=self.coarse_rows,
            alphabet=alphabet,
        )

    @property
    def center(self):
        return self.session.rect.center

    def type(self, char, refine=False):
        if self.precision and max(self.session.rect.width, self.session.rect.height) <= 1:
            return None
        match = self.session.feed(char)
        if match is None:
            return None
        if self.precision:
            self.history.append(self.session)
            self.session = HintSession(match.rect, columns=3, rows=3, alphabet='123456789')
            return None
        if refine and self.level >= 2:
            self.history.append(self.session)
            self.precision = True
            self.session = HintSession(match.rect, columns=3, rows=3, alphabet='123456789')
            return None
        if self.level < 3:
            self.level_history.append(self.session)
            self.level += 1
            self.fine = True
            self.session = HintSession(
                match.rect,
                columns=self.fine_columns,
                rows=self.fine_rows,
                alphabet=self.alphabet,
            )
            return None
        return match.center

    def _restore_level(self):
        self.session = self.level_history.pop()
        self.level -= 1
        self.fine = self.level >= 2

    def back(self):
        if self.session.prefix:
            self.session.backspace()
        elif self.precision:
            self.session = self.history.pop()
            self.precision = bool(self.history)
        elif self.level > 1:
            self._restore_level()
        elif self.fine:
            self.fine = False
            self.level = 1
            self.session = HintSession(
                self.root,
                columns=self.coarse_columns,
                rows=self.coarse_rows,
                alphabet=self.alphabet,
            )
