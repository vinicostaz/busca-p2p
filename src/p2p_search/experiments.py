from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean
from typing import Iterable

from .config import NetworkConfig
from .network import ALGORITHMS, P2PNetwork


@dataclass(frozen=True, slots=True)
class ExperimentSummary:
    scenario: str
    algorithm: str
    searches: int
    success_rate: float
    average_messages: float
    average_nodes: float
    cache_hits: int

    def to_row(self) -> dict[str, object]:
        return asdict(self)


DETAIL_FIELDS = (
    "scenario",
    "algorithm",
    "repetition",
    "search",
    "origin",
    "resource",
    "ttl",
    "found",
    "owner",
    "cache_hit",
    "messages",
    "query_messages",
    "response_messages",
    "backtrack_messages",
    "backtracking",
    "seed",
    "nodes_involved",
    "path",
)

SUMMARY_FIELDS = (
    "scenario",
    "algorithm",
    "searches",
    "success_rate",
    "average_messages",
    "average_nodes",
    "cache_hits",
)


def run_experiments(
    scenario_paths: Iterable[str | Path],
    *,
    ttl: int,
    repetitions: int,
    output_directory: str | Path,
) -> tuple[list[ExperimentSummary], list[dict[str, object]]]:
    """Executa a mesma carga nos quatro algoritmos, com sementes reproduzíveis."""

    if ttl < 0:
        raise ValueError("TTL deve ser maior ou igual a zero")
    if repetitions <= 0:
        raise ValueError("a quantidade de repetições deve ser maior que zero")

    detail_rows: list[dict[str, object]] = []
    summaries: list[ExperimentSummary] = []

    for raw_path in scenario_paths:
        path = Path(raw_path)
        config = NetworkConfig.from_file(path)
        origins = sorted(config.resources)
        resources = sorted({item for items in config.resources.values() for item in items})
        workload = [
            (repetition, origin, resource)
            for repetition in range(1, repetitions + 1)
            for origin in origins
            for resource in resources
        ]

        for algorithm in ALGORITHMS:
            # Cada algoritmo recebe uma rede nova. O cache permanece somente
            # entre as buscas de cada versão informada no mesmo cenário.
            network = P2PNetwork(config)
            algorithm_rows: list[dict[str, object]] = []
            for index, (repetition, origin, resource) in enumerate(workload, start=1):
                result = network.search(origin, resource, ttl, algorithm, seed=index)
                row: dict[str, object] = {
                    "scenario": path.stem,
                    "algorithm": algorithm,
                    "repetition": repetition,
                    "search": index,
                    "origin": origin,
                    "resource": resource,
                    "ttl": ttl,
                    "found": result.found,
                    "owner": result.owner or "",
                    "cache_hit": result.cache_hit,
                    "messages": result.messages,
                    "query_messages": result.query_messages,
                    "response_messages": result.response_messages,
                    "backtrack_messages": result.backtrack_messages,
                    "backtracking": result.backtracking,
                    "seed": result.seed,
                    "nodes_involved": result.nodes_involved,
                    "path": " -> ".join(result.path),
                }
                algorithm_rows.append(row)
                detail_rows.append(row)

            summaries.append(
                ExperimentSummary(
                    scenario=path.stem,
                    algorithm=algorithm,
                    searches=len(workload),
                    success_rate=mean(bool(row["found"]) for row in algorithm_rows),
                    average_messages=mean(int(row["messages"]) for row in algorithm_rows),
                    average_nodes=mean(int(row["nodes_involved"]) for row in algorithm_rows),
                    cache_hits=sum(bool(row["cache_hit"]) for row in algorithm_rows),
                )
            )

    output_path = Path(output_directory)
    output_path.mkdir(parents=True, exist_ok=True)
    _write_csv(output_path / "resultados_detalhados.csv", DETAIL_FIELDS, detail_rows)
    _write_csv(
        output_path / "resumo.csv",
        SUMMARY_FIELDS,
        [summary.to_row() for summary in summaries],
    )
    return summaries, detail_rows


def _write_csv(
    path: Path,
    fields: tuple[str, ...],
    rows: Iterable[dict[str, object]],
) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
