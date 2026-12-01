from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path

from .charts import generate_charts
from .config import ConfigError, NetworkConfig
from .experiments import ExperimentSummary, run_experiments
from .network import ALGORITHMS, P2PNetwork
from .result import SearchResult

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCENARIOS = (
    PROJECT_ROOT / "cenarios" / "anel_12_atalhos.json",
    PROJECT_ROOT / "cenarios" / "malha_12.json",
    PROJECT_ROOT / "cenarios" / "hubs_12.json",
)
DEFAULT_RESULTS = PROJECT_ROOT / "resultados"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="busca-p2p",
        description="Simulador de algoritmos de busca em redes P2P não estruturadas.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validar", help="validar uma configuração")
    validate.add_argument("config", type=Path)

    search = subparsers.add_parser("buscar", help="executar uma busca")
    search.add_argument("config", type=Path)
    search.add_argument("--node-id", required=True)
    search.add_argument("--resource-id", required=True)
    search.add_argument("--ttl", required=True, type=int)
    search.add_argument("--algo", required=True, choices=ALGORITHMS)
    search.add_argument("--seed", type=int, default=None)
    search.add_argument("--sem-backtracking", action="store_true")
    search.add_argument("--json", action="store_true", help="imprimir resultado em JSON")

    interactive = subparsers.add_parser(
        "interativo", help="executar várias buscas preservando os caches"
    )
    interactive.add_argument("config", type=Path)

    compare = subparsers.add_parser(
        "comparar", help="comparar os quatro algoritmos em topologias informadas"
    )
    compare.add_argument("cenarios", nargs="+", type=Path)
    compare.add_argument("--ttl", type=int, default=6)
    compare.add_argument("--repeticoes", type=int, default=3)
    compare.add_argument("--saida", type=Path, default=DEFAULT_RESULTS)

    demonstrate = subparsers.add_parser(
        "demonstrar",
        help="executar os cenários anel, malha e hub e atualizar os resultados",
    )
    demonstrate.add_argument("--ttl", type=int, default=6)
    demonstrate.add_argument("--repeticoes", type=int, default=3)
    demonstrate.add_argument("--saida", type=Path, default=DEFAULT_RESULTS)
    visual = subparsers.add_parser("visualizar", help="abrir o servidor da interface visual")
    visual.add_argument("--porta", type=int, default=8000)
    visual.add_argument("--sem-reload", action="store_true", help="desativar a recarga automática do servidor")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "visualizar":
            if not args.sem_reload:
                from .devserver import serve_reloading

                return serve_reloading(args.porta)
            from .web import serve

            serve(args.porta)
            return 0

        if args.command == "validar":
            config = NetworkConfig.from_file(args.config)
            degrees = [len(items) for items in config.adjacency().values()]
            print("Configuração válida.")
            print(f"Nós: {config.num_nodes}")
            print(f"Arestas: {len(config.edges)}")
            print(f"Graus observados: mínimo={min(degrees)}, máximo={max(degrees)}")
            return 0

        if args.command == "buscar":
            network = P2PNetwork.from_file(str(args.config))
            result = network.search(
                args.node_id,
                args.resource_id,
                args.ttl,
                args.algo,
                seed=args.seed, backtracking=not args.sem_backtracking,
            )
            if args.json:
                print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
            else:
                print_result(result)
            return 0 if result.found else 1

        if args.command == "interativo":
            return interactive_shell(P2PNetwork.from_file(str(args.config)))

        scenarios = DEFAULT_SCENARIOS if args.command == "demonstrar" else args.cenarios
        summaries, _ = run_experiments(
            scenarios,
            ttl=args.ttl,
            repetitions=args.repeticoes,
            output_directory=args.saida,
        )
        chart_paths = generate_charts(summaries, args.saida / "graficos")
        print_summaries(summaries)
        print(f"\nResultados atualizados em: {args.saida.resolve()}")
        for chart_path in chart_paths:
            print(f"- {chart_path.name}")
        return 0
    except (ConfigError, ValueError, OSError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2


def print_result(result: SearchResult) -> None:
    print(f"Resultado: {'encontrado' if result.found else 'não encontrado'}")
    print(f"Algoritmo: {result.algorithm}")
    print(f"Origem: {result.origin}")
    print(f"Recurso: {result.resource}")
    print(f"Proprietário: {result.owner or '-'}")
    print(f"Cache hit: {'sim' if result.cache_hit else 'não'}")
    print(f"Mensagens trocadas: {result.messages}")
    print(f"Consultas: {result.query_messages} | Respostas: {result.response_messages} | Backtracking: {result.backtrack_messages}")
    print(f"Nós envolvidos: {result.nodes_involved}")
    print(f"Caminho: {' -> '.join(result.path) if result.path else '-'}")


def print_summaries(summaries: list[ExperimentSummary]) -> None:
    header = (
        f"{'cenário':<14} {'algoritmo':<20} {'buscas':>7} {'sucesso':>8} "
        f"{'mensagens':>10} {'nós':>8} {'cache':>7}"
    )
    print(header)
    print("-" * len(header))
    for item in summaries:
        print(
            f"{item.scenario:<14} {item.algorithm:<20} {item.searches:>7} "
            f"{item.success_rate:>7.1%} "
            f"{item.average_messages:>10.2f} {item.average_nodes:>8.2f} "
            f"{item.cache_hits:>7}"
        )


def interactive_shell(network: P2PNetwork) -> int:
    print("Rede carregada. Comandos:")
    print("  buscar NODE RESOURCE TTL ALGORITMO [SEED]")
    print("  cache NODE")
    print("  limpar-cache")
    print("  sair")
    while True:
        try:
            raw = input("p2p> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not raw:
            continue
        try:
            parts = shlex.split(raw)
            if parts[0] in {"sair", "exit", "quit"}:
                return 0
            if parts[0] == "limpar-cache" and len(parts) == 1:
                network.clear_learned_caches()
                print("Caches aprendidos foram removidos.")
                continue
            if parts[0] == "cache" and len(parts) == 2:
                print(json.dumps(network.cache_for(parts[1]), ensure_ascii=False, indent=2))
                continue
            if parts[0] == "buscar" and len(parts) in {5, 6}:
                seed = int(parts[5]) if len(parts) == 6 else None
                result = network.search(parts[1], parts[2], int(parts[3]), parts[4], seed=seed)
                print_result(result)
                continue
            print("Comando inválido. Digite uma das formas exibidas acima.")
        except (ValueError, ConfigError) as exc:
            print(f"Erro: {exc}")


if __name__ == "__main__":
    raise SystemExit(main())

