from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence


class ConfigError(ValueError):
    """Indica que a configuração não descreve uma rede P2P válida."""

    def __init__(self, errors: Sequence[str] | str):
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("Configuração inválida:\n- " + "\n- ".join(self.errors))


@dataclass(frozen=True, slots=True)
class NetworkConfig:
    num_nodes: int
    min_neighbors: int
    max_neighbors: int
    resources: dict[str, frozenset[str]]
    edges: tuple[tuple[str, str], ...]

    @classmethod
    def from_file(cls, filename: str | Path) -> "NetworkConfig":
        path = Path(filename)
        if not path.is_file():
            raise ConfigError(f"arquivo não encontrado: {path}")

        try:
            with path.open("r", encoding="utf-8") as stream:
                if path.suffix.lower() == ".json":
                    raw = json.load(stream)
                elif path.suffix.lower() in {".yaml", ".yml"}:
                    try:
                        import yaml  # type: ignore[import-not-found]
                    except ImportError as exc:
                        raise ConfigError(
                            "para ler YAML, instale a opção 'yaml' do projeto; "
                            "arquivos JSON não exigem dependências externas"
                        ) from exc
                    try:
                        raw = yaml.safe_load(stream)
                    except yaml.YAMLError as exc:
                        raise ConfigError(f"YAML inválido em {path}: {exc}") from exc
                else:
                    raise ConfigError("o arquivo deve ter extensão .json, .yaml ou .yml")
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(f"não foi possível ler {path}: {exc}") from exc

        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: Any) -> "NetworkConfig":
        if not isinstance(raw, Mapping):
            raise ConfigError("a raiz da configuração deve ser um objeto")

        errors: list[str] = []
        num_nodes = _read_int(raw, "num_nodes", errors)
        min_neighbors = _read_int(raw, "min_neighbors", errors)
        max_neighbors = _read_int(raw, "max_neighbors", errors)

        raw_resources = raw.get("resources")
        resources: dict[str, frozenset[str]] = {}
        if not isinstance(raw_resources, Mapping):
            errors.append("'resources' deve ser um objeto que associa nós a recursos")
        else:
            for raw_node, raw_items in raw_resources.items():
                node = str(raw_node).strip()
                if not node:
                    errors.append("identificadores de nós não podem ser vazios")
                    continue
                items = _parse_resources(raw_items, node, errors)
                resources[node] = frozenset(items)

        raw_edges = raw.get("edges")
        edges: list[tuple[str, str]] = []
        if not isinstance(raw_edges, list):
            errors.append("'edges' deve ser uma lista de pares de nós")
        else:
            for index, edge in enumerate(raw_edges, start=1):
                if not isinstance(edge, (list, tuple)) or len(edge) != 2:
                    errors.append(f"aresta {index} deve conter exatamente dois nós")
                    continue
                left, right = str(edge[0]).strip(), str(edge[1]).strip()
                if not left or not right:
                    errors.append(f"aresta {index} contém identificador vazio")
                    continue
                edges.append((left, right))

        if errors:
            raise ConfigError(errors)

        assert num_nodes is not None
        assert min_neighbors is not None
        assert max_neighbors is not None
        _validate(num_nodes, min_neighbors, max_neighbors, resources, edges)
        return cls(num_nodes, min_neighbors, max_neighbors, resources, tuple(edges))

    def adjacency(self) -> dict[str, tuple[str, ...]]:
        graph: dict[str, set[str]] = {node: set() for node in self.resources}
        for left, right in self.edges:
            graph[left].add(right)
            graph[right].add(left)
        return {node: tuple(sorted(neighbors)) for node, neighbors in graph.items()}


def _read_int(raw: Mapping[str, Any], key: str, errors: list[str]) -> int | None:
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        errors.append(f"'{key}' deve ser um número inteiro")
        return None
    return value


def _parse_resources(raw: Any, node: str, errors: list[str]) -> list[str]:
    if isinstance(raw, str):
        values = [item.strip() for item in raw.split(",")]
    elif isinstance(raw, list):
        values = [str(item).strip() for item in raw]
    else:
        errors.append(f"recursos de '{node}' devem ser uma lista ou texto separado por vírgulas")
        return []

    if not values or any(not item for item in values):
        errors.append(f"o nó '{node}' deve possuir ao menos um recurso válido")
        return []
    if len(values) != len(set(values)):
        errors.append(f"o nó '{node}' possui recursos duplicados")
    return values


def _validate(
    num_nodes: int,
    min_neighbors: int,
    max_neighbors: int,
    resources: Mapping[str, frozenset[str]],
    edges: Sequence[tuple[str, str]],
) -> None:
    errors: list[str] = []
    if num_nodes <= 0:
        errors.append("'num_nodes' deve ser maior que zero")
    if min_neighbors < 0:
        errors.append("'min_neighbors' não pode ser negativo")
    if max_neighbors < min_neighbors:
        errors.append("'max_neighbors' deve ser maior ou igual a 'min_neighbors'")
    if num_nodes > 0 and max_neighbors > num_nodes - 1:
        errors.append("'max_neighbors' não pode exceder num_nodes - 1")
    if len(resources) != num_nodes:
        errors.append(
            f"'num_nodes' informa {num_nodes}, mas 'resources' declara {len(resources)} nós"
        )
    for node, items in resources.items():
        if not items:
            errors.append(f"o nó '{node}' não possui recursos")

    nodes = set(resources)
    graph: dict[str, set[str]] = {node: set() for node in nodes}
    normalized_edges: set[tuple[str, str]] = set()
    for left, right in edges:
        if left not in nodes or right not in nodes:
            unknown = sorted({left, right} - nodes)
            errors.append(f"aresta ({left}, {right}) referencia nó inexistente: {', '.join(unknown)}")
            continue
        if left == right:
            errors.append(f"aresta ({left}, {right}) liga um nó a ele mesmo")
            continue
        normalized = tuple(sorted((left, right)))
        if normalized in normalized_edges:
            errors.append(f"aresta duplicada: ({left}, {right})")
            continue
        normalized_edges.add(normalized)
        graph[left].add(right)
        graph[right].add(left)

    for node in sorted(nodes):
        degree = len(graph[node])
        if not min_neighbors <= degree <= max_neighbors:
            errors.append(
                f"o nó '{node}' possui {degree} vizinho(s); esperado entre "
                f"{min_neighbors} e {max_neighbors}"
            )

    if nodes:
        start = min(nodes)
        reached = {start}
        pending = [start]
        while pending:
            current = pending.pop()
            for neighbor in graph[current] - reached:
                reached.add(neighbor)
                pending.append(neighbor)
        if reached != nodes:
            missing = ", ".join(sorted(nodes - reached))
            errors.append(f"a rede está particionada; nós não alcançados: {missing}")

    if errors:
        raise ConfigError(errors)

