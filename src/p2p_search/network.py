from __future__ import annotations

import random
from typing import Any

from .config import NetworkConfig
from .result import SearchResult

ALGORITHMS = ("flooding", "informed_flooding", "random_walk", "informed_random_walk")


class SearchTrace:
    """Agrupa eventos simultâneos e contabiliza cada envio entre vizinhos."""

    def __init__(self, enabled: bool):
        self.enabled = enabled
        self.events: list[dict[str, Any]] = []
        self.counts = {"query": 0, "response": 0, "backtrack": 0}
        self.round = 0

    def batch(self, events: list[dict[str, Any]]) -> None:
        if not events:
            return
        for event in events:
            kind = event["type"]
            if kind in self.counts:
                self.counts[kind] += 1
            if self.enabled:
                self.events.append({**event, "round": self.round})
        self.round += 1


class P2PNetwork:
    """Rede P2P em memória; caches aprendidos persistem entre as buscas."""

    def __init__(self, config: NetworkConfig):
        self.config = config
        self.adjacency = config.adjacency()
        self.resources = {node: set(items) for node, items in config.resources.items()}
        self.clear_learned_caches()

    @classmethod
    def from_file(cls, filename: str) -> "P2PNetwork":
        return cls(NetworkConfig.from_file(filename))

    def clear_learned_caches(self) -> None:
        self.caches = {
            node: {resource: node for resource in items}
            for node, items in self.resources.items()
        }

    def cache_for(self, node_id: str) -> dict[str, str]:
        if node_id not in self.caches:
            raise ValueError(f"nó inexistente: {node_id}")
        return dict(sorted(self.caches[node_id].items()))

    def search(
        self, node_id: str, resource_id: str, ttl: int, algorithm: str,
        *, trace: bool = False, seed: int | None = None, backtracking: bool = True,
    ) -> SearchResult:
        if node_id not in self.adjacency:
            raise ValueError(f"nó inicial inexistente: {node_id}")
        if not resource_id:
            raise ValueError("o identificador do recurso não pode ser vazio")
        if isinstance(ttl, bool) or not isinstance(ttl, int) or ttl < 0:
            raise ValueError("TTL deve ser um número inteiro maior ou igual a zero")
        if algorithm not in ALGORITHMS:
            raise ValueError(f"algoritmo inválido: {algorithm}; opções: {', '.join(ALGORITHMS)}")
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
            raise ValueError("a semente deve ser um inteiro ou vazia")
        if not isinstance(backtracking, bool):
            raise ValueError("backtracking deve ser verdadeiro ou falso")
        recorder = SearchTrace(trace)
        informed = algorithm.startswith("informed_")
        if "random_walk" in algorithm:
            if backtracking:
                return self._walk_with_backtracking(
                    node_id, resource_id, ttl, algorithm, recorder, informed, seed,
                )
            return self._walk(node_id, resource_id, ttl, algorithm, recorder,
                              informed, seed)
        return self._flood(node_id, resource_id, ttl, algorithm, recorder,
                           informed, backtracking)

    def _known(self, node: str, resource: str, informed: bool) -> tuple[str, bool] | None:
        if resource in self.resources[node]:
            return node, False
        if informed and resource in self.caches[node]:
            return self.caches[node][resource], True
        return None

    def _result(
        self, origin: str, resource: str, ttl: int, algorithm: str,
        recorder: SearchTrace, visited: list[str], path: list[str],
        known: tuple[str, bool] | None, backtracking: bool, seed: int | None = None,
    ) -> SearchResult:
        if known is not None:
            owner, cache_hit = known
            recorder.batch([{"type": "found", "node": path[-1], "owner": owner,
                             "cache_hit": cache_hit}])
            for index in range(len(path) - 1, 0, -1):
                recorder.batch([{"type": "response", "source": path[index],
                                 "target": path[index - 1], "owner": owner}])
            for node in path:
                self.caches[node][resource] = owner
        counts = recorder.counts
        return SearchResult(
            algorithm=algorithm, origin=origin, resource=resource, ttl=ttl,
            found=known is not None, owner=known[0] if known else None,
            cache_hit=known[1] if known else False, messages=sum(counts.values()),
            nodes_involved=len(set(visited)), path=tuple(path) if known else (),
            visited=tuple(visited), events=tuple(recorder.events),
            query_messages=counts["query"], response_messages=counts["response"],
            backtrack_messages=counts["backtrack"], backtracking=backtracking, seed=seed,
        )

    def _flood(
        self, origin: str, resource: str, ttl: int, algorithm: str,
        recorder: SearchTrace, informed: bool, backtracking: bool,
    ) -> SearchResult:
        parents: dict[str, str | None] = {origin: None}
        distances = {origin: 0}
        frontier = [origin]
        visited = [origin]
        depth = 0
        while frontier:
            frontier = sorted(frontier)
            recorder.batch([{"type": "visit", "node": node, "depth": depth} for node in frontier])
            for node in frontier:
                known = self._known(node, resource, informed)
                if known is not None:
                    path = self._parent_path(node, parents)
                    return self._result(origin, resource, ttl, algorithm, recorder,
                                        visited, path, known, backtracking)
            if depth >= ttl:
                break
            next_frontier = []
            queries = []
            for node in frontier:
                for neighbor in self.adjacency[node]:
                    if neighbor == parents[node]:
                        continue
                    duplicate = neighbor in parents
                    queries.append({"type": "query", "source": node, "target": neighbor,
                                    "ttl": ttl - depth - 1, "duplicate": duplicate})
                    if not duplicate:
                        parents[neighbor] = node
                        distances[neighbor] = depth + 1
                        next_frontier.append(neighbor)
                        visited.append(neighbor)
            recorder.batch(queries)
            frontier = next_frontier
            depth += 1

        if backtracking:
            # Cada nó agrega as falhas de seus descendentes e responde uma vez
            # ao pai da árvore de descoberta. Consultas duplicadas são descartadas.
            for distance in range(max(distances.values()), 0, -1):
                recorder.batch([
                    {"type": "backtrack", "source": node, "target": parents[node],
                     "reason": "ramo esgotado ou limite de TTL"}
                    for node in sorted(parents) if distances[node] == distance
                ])
        return self._result(origin, resource, ttl, algorithm, recorder,
                            visited, [], None, backtracking)

    def _walk(
        self, origin: str, resource: str, ttl: int, algorithm: str,
        recorder: SearchTrace, informed: bool, seed: int | None,
    ) -> SearchResult:
        """Passeio clássico: um caminho, com no máximo TTL envios de consulta."""
        rng = random.Random(seed)
        stack = [origin]
        visited = [origin]
        seen = {origin}
        used = 0
        while stack:
            node = stack[-1]
            recorder.batch([{"type": "visit", "node": node, "depth": len(stack) - 1}])
            known = self._known(node, resource, informed)
            if known is not None:
                return self._result(origin, resource, ttl, algorithm, recorder,
                                    visited, stack, known, False, seed)
            if used >= ttl:
                break
            candidates = list(self.adjacency[node])
            if candidates:
                neighbor = rng.choice(candidates)
                used += 1
                recorder.batch([{"type": "query", "source": node, "target": neighbor,
                                 "ttl": ttl - used, "duplicate": neighbor in seen}])
                stack.append(neighbor)
                visited.append(neighbor)
                seen.add(neighbor)
            else:
                break

        return self._result(origin, resource, ttl, algorithm, recorder,
                            visited, [], None, False, seed)

    def _walk_with_backtracking(
        self, origin: str, resource: str, ttl: int, algorithm: str,
        recorder: SearchTrace, informed: bool, seed: int | None,
    ) -> SearchResult:
        """Busca em profundidade, com escolhas aleatórias e TTL por caminho.

        Cada quadro guarda os vizinhos ainda não tentados. Voltar retoma esse
        quadro, sem consumir o alcance dos outros ramos. Um nó pode ser
        reexplorado se for alcançado por um caminho mais curto, com mais TTL.
        """
        rng = random.Random(seed)
        stack = [origin]
        pending = [list(self.adjacency[origin])]
        best_depth = {origin: 0}
        visited = [origin]
        recorder.batch([{"type": "visit", "node": origin, "depth": 0}])

        while stack:
            node = stack[-1]
            depth = len(stack) - 1
            known = self._known(node, resource, informed)
            if known is not None:
                return self._result(origin, resource, ttl, algorithm, recorder,
                                    visited, stack, known, True, seed)

            # Poda somente rotas já exploradas com alcance igual ou maior.
            # Um simples conjunto global de visitados perderia rotas válidas
            # quando um nó é descoberto primeiro perto do limite de TTL.
            candidates = [
                neighbor for neighbor in pending[-1]
                if neighbor not in stack and depth + 1 < best_depth.get(neighbor, ttl + 1)
            ] if depth < ttl else []

            if candidates:
                neighbor = rng.choice(candidates)
                pending[-1].remove(neighbor)
                duplicate = neighbor in best_depth
                best_depth[neighbor] = depth + 1
                recorder.batch([{"type": "query", "source": node, "target": neighbor,
                                 "ttl": ttl - depth - 1, "duplicate": duplicate,
                                 "shorter_path": duplicate}])
                stack.append(neighbor)
                pending.append(list(self.adjacency[neighbor]))
                visited.append(neighbor)
                recorder.batch([{"type": "visit", "node": neighbor, "depth": depth + 1}])
                continue

            if len(stack) == 1:
                break  # A origem não tem mais nenhum ramo admissível.
            source = stack.pop()
            pending.pop()
            reason = "limite deste caminho; voltar e tentar outro ramo" if depth >= ttl else "ramo esgotado; voltar e tentar outro vizinho"
            recorder.batch([{"type": "backtrack", "source": source, "target": stack[-1],
                             "ttl": ttl - (len(stack) - 1), "reason": reason}])

        return self._result(origin, resource, ttl, algorithm, recorder,
                            visited, [], None, True, seed)

    @staticmethod
    def _parent_path(node: str, parents: dict[str, str | None]) -> list[str]:
        path = []
        current: str | None = node
        while current is not None:
            path.append(current)
            current = parents[current]
        return list(reversed(path))
