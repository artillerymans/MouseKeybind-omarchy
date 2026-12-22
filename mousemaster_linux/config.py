"""Reloadable flat TOML settings for the click hint overlay."""
from dataclasses import dataclass, fields
from pathlib import Path
import tomllib

from .model import _alphabet, _number, _positive_int


@dataclass(frozen=True)
class Settings:
    columns: int = 24
    rows: int = 14
    alphabet: str = 'asdfghjklqwertyuiopzxcvbnm'
    font_size: float = 14.0
    idle_timeout: float = 120.0

    def __post_init__(self):
        for name in ('columns', 'rows'):
            value = getattr(self, name)
            _positive_int(value, name)
            if value > 256:
                raise ValueError(f'{name} must be at most 256')
        _alphabet(self.alphabet)
        if any(not 'a' <= char <= 'z' for char in self.alphabet):
            raise ValueError('alphabet must contain only lowercase ASCII letters a-z')
        for name, low, high in [('font_size', 4, 128), ('idle_timeout', 0, 86400)]:
            value = getattr(self, name)
            _number(value, name, minimum=low)
            if value > high:
                raise ValueError(f'{name} must be at most {high}')


def load_config(path: Path | None = None) -> Settings:
    """Read fresh on every call; a missing file uses defaults."""
    path = Path(path) if path is not None else Path.home() / '.config/mousekeybind-omarchy/config.toml'
    try:
        with path.open('rb') as stream:
            values = tomllib.load(stream)
    except FileNotFoundError:
        return Settings()
    unknown = set(values) - {field.name for field in fields(Settings)}
    if unknown:
        raise ValueError(f"unknown configuration keys: {', '.join(sorted(unknown))}")
    return Settings(**values)
