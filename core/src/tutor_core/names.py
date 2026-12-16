"""Character names in stories. Names are not vocabulary."""

from collections.abc import Iterable


def name_parts(names: Iterable[str]) -> set[str]:
    """Split names into single words: `Dona Maria` gives `Dona` and `Maria`."""
    return {part for name in names for part in name.split()}
