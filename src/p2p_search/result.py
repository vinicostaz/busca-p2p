from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class SearchResult:
    algorithm: str
    origin: str
    resource: str
    ttl: int
    found: bool
    owner: str | None
    cache_hit: bool
    messages: int
    nodes_involved: int
    path: tuple[str, ...]
    visited: tuple[str, ...]
    events: tuple[dict[str, Any], ...] = ()
    query_messages: int = 0
    response_messages: int = 0
    backtrack_messages: int = 0
    backtracking: bool = True
    seed: int | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["path"] = list(self.path)
        data["visited"] = list(self.visited)
        data["events"] = list(self.events)
        return data

