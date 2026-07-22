"""Team name canonicalization.

Match data pulled from different sources spells the same team differently
("USA" vs "United States", "Utah Jazz" vs "UTA"). Left unnormalized, a
name mismatch silently seeds a fresh 1500 rating for what the engine thinks
is a brand-new team, quietly corrupting every rating that team should have
carried forward. This module exists so that bug can only happen once, in
one place, and fails loudly instead of silently when it does.
"""
import json
from pathlib import Path


class UnknownTeamError(KeyError):
    def __init__(self, name, registry_path=None):
        self.name = name
        msg = f"no canonical mapping for team {name!r}"
        if registry_path:
            msg += f" (registry: {registry_path})"
        msg += ". Add it to the alias file before ingesting this data."
        super().__init__(msg)


class TeamRegistry:
    """Resolves alternate spellings of a team name to one canonical form.

    Backed by a JSON file shaped as `{canonical_name: [alias, alias, ...]}`.
    The canonical name always resolves to itself; it does not need to be
    repeated in its own alias list.
    """

    def __init__(self, aliases=None, source=None):
        self._source = source
        self._to_canonical = {}
        for canonical, alias_list in (aliases or {}).items():
            self._to_canonical[canonical] = canonical
            for alias in alias_list:
                self._to_canonical[alias] = canonical

    @classmethod
    def from_file(cls, path):
        path = Path(path)
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        return cls(raw, source=path)

    @classmethod
    def empty(cls):
        return cls({})

    def canonicalize(self, name):
        """Return the canonical form of `name`, or raise UnknownTeamError."""
        try:
            return self._to_canonical[name]
        except KeyError:
            raise UnknownTeamError(name, self._source) from None

    def known_names(self):
        return set(self._to_canonical)

    def canonical_names(self):
        return set(self._to_canonical.values())

    def unmapped(self, names):
        """Return the subset of `names` this registry cannot resolve."""
        return {n for n in names if n not in self._to_canonical}

    def validate_all(self, names):
        """Raise UnknownTeamError on the first unmapped name in `names`."""
        missing = self.unmapped(names)
        if missing:
            raise UnknownTeamError(sorted(missing)[0], self._source)
