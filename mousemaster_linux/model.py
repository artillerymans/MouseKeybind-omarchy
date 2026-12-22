"""Dependency-free navigation primitives in logical screen coordinates."""
from dataclasses import dataclass
import math


def _number(value, name, *, minimum=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")


def _positive_int(value, name):
    if type(value) is not int or value < 1:
        raise ValueError(f"{name} must be a positive integer")


def _alphabet(value):
    if (not isinstance(value, str) or len(value) < 2 or len(set(value)) != len(value)
            or any(not char.isprintable() or char.isspace() for char in value)):
        raise ValueError('alphabet must contain at least two distinct printable nonspace characters')


@dataclass(frozen=True)
class Hint:
    label: str
    rect: 'Rect'

    @property
    def center(self) -> tuple[float, float]:
        return self.rect.center


def make_hints(rect: 'Rect', columns: int = 16, rows: int = 9,
               alphabet: str = 'asdfghjkl') -> list[Hint]:
    """Produce deterministic, equal-length labels (at least one character)."""
    _positive_int(columns, 'columns')
    _positive_int(rows, 'rows')
    _alphabet(alphabet)
    count, base = columns * rows, len(alphabet)
    length, capacity = 1, base
    while capacity < count:
        length += 1
        capacity *= base
    hints = []
    for index in range(count):
        value, chars = index, [alphabet[0]] * length
        for position in range(length - 1, -1, -1):
            value, digit = divmod(value, base)
            chars[position] = alphabet[digit]
        hints.append(Hint(''.join(chars), rect.subdivide(index, columns, rows)))
    return hints


class HintSession:
    """Prefix matching; invalid input leaves the current prefix untouched."""

    def __init__(self, rect: 'Rect', columns: int = 16, rows: int = 9,
                 alphabet: str = 'asdfghjkl', recursive: bool = False):
        self._original = rect
        self.rect = rect
        self.columns, self.rows, self.alphabet = columns, rows, alphabet
        self.recursive = recursive
        self.hints = make_hints(rect, columns, rows, alphabet)
        self.prefix = ''

    @property
    def matches(self) -> list[Hint]:
        return [hint for hint in self.hints if hint.label.startswith(self.prefix)]

    def feed(self, char: str) -> Hint | None:
        if not isinstance(char, str) or len(char) != 1 or char not in self.alphabet:
            return None
        candidate = self.prefix + char
        matches = [hint for hint in self.hints if hint.label.startswith(candidate)]
        if not matches:
            return None
        if matches[0].label == candidate:
            selected = matches[0]
            self.prefix = ''
            # Stop refining below one logical pixel; selection still succeeds.
            if self.recursive and min(selected.rect.width, selected.rect.height) >= 1:
                self.rect = selected.rect
                self.hints = make_hints(self.rect, self.columns, self.rows, self.alphabet)
            return selected
        self.prefix = candidate
        return None

    def backspace(self) -> None:
        self.prefix = self.prefix[:-1]

    def reset(self) -> None:
        self.rect = self._original
        self.hints = make_hints(self.rect, self.columns, self.rows, self.alphabet)
        self.prefix = ''


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    width: float
    height: float

    def __post_init__(self):
        for name in ('x', 'y', 'width', 'height'):
            _number(getattr(self, name), name)
        if self.width <= 0 or self.height <= 0:
            raise ValueError('rectangle dimensions must be positive')

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.width / 2, self.y + self.height / 2

    def subdivide(self, index: int, columns: int = 3, rows: int = 3) -> 'Rect':
        _positive_int(columns, 'columns')
        _positive_int(rows, 'rows')
        if type(index) is not int or not 0 <= index < columns * rows:
            raise ValueError('index must be a zero-based cell index')
        width, height = self.width / columns, self.height / rows
        return Rect(self.x + (index % columns) * width,
                    self.y + (index // columns) * height, width, height)

    def pixel_point(self, point):
        """Use the same integer, in-bounds coordinate for marker and pointer."""
        return (min(max(round(point[0]), math.ceil(self.x)), math.ceil(self.x + self.width) - 1),
                min(max(round(point[1]), math.ceil(self.y)), math.ceil(self.y + self.height) - 1))
