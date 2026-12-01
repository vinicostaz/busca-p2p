from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Callable

from .experiments import ExperimentSummary

COLORS = {
    "flooding": "#233B50", "informed_flooding": "#336B87",
    "random_walk": "#9C7956", "informed_random_walk": "#548978",
}
LABELS = {
    "flooding": "Flooding", "informed_flooding": "Flooding informado",
    "random_walk": "Random walk", "informed_random_walk": "Random walk informado",
}


def generate_charts(
    summaries: list[ExperimentSummary], output_directory: str | Path
) -> list[Path]:
    output_path = Path(output_directory)
    output_path.mkdir(parents=True, exist_ok=True)
    specifications: list[tuple[str, str, str, Callable[[ExperimentSummary], float]]] = [
        (
            "mensagens_medias.svg",
            "Média de mensagens por busca",
            "Mensagens",
            lambda item: item.average_messages,
        ),
        (
            "nos_medios.svg",
            "Média de nós envolvidos por busca",
            "Nós envolvidos",
            lambda item: item.average_nodes,
        ),
        (
            "taxa_cache.svg",
            "Taxa de respostas obtidas pelo cache",
            "Buscas com cache hit (%)",
            lambda item: 100.0 * item.cache_hits / item.searches,
        ),
    ]

    generated: list[Path] = []
    for filename, title, y_label, value_getter in specifications:
        destination = output_path / filename
        destination.write_text(
            _grouped_bar_chart(summaries, title, y_label, value_getter),
            encoding="utf-8",
        )
        generated.append(destination)
    return generated


def _grouped_bar_chart(
    summaries: list[ExperimentSummary],
    title: str,
    y_label: str,
    value_getter: Callable[[ExperimentSummary], float],
) -> str:
    width, height = 960, 540
    left, right, top, bottom = 92, 36, 76, 118
    plot_width = width - left - right
    plot_height = height - top - bottom
    scenarios = list(dict.fromkeys(item.scenario for item in summaries))
    lookup = {(item.scenario, item.algorithm): item for item in summaries}
    values = [value_getter(item) for item in summaries]
    maximum = max(values, default=1.0)
    axis_maximum = maximum * 1.15 if maximum > 0 else 1.0

    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">',
        "<style>",
        "text{font-family:Arial,Helvetica,sans-serif;fill:#1F2933}",
        ".title{font-size:24px;font-weight:700}",
        ".axis{font-size:13px}",
        ".label{font-size:14px;font-weight:600}",
        ".value{font-size:13px;font-weight:700}",
        ".legend{font-size:14px}",
        "</style>",
        '<rect width="100%" height="100%" fill="#FFFFFF"/>',
        f'<text x="{width / 2}" y="36" text-anchor="middle" class="title">{escape(title)}</text>',
    ]

    for tick in range(6):
        value = axis_maximum * tick / 5
        y = top + plot_height - plot_height * tick / 5
        elements.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" '
            'stroke="#E5E7EB" stroke-width="1"/>'
        )
        elements.append(
            f'<text x="{left - 12}" y="{y + 4:.1f}" text-anchor="end" class="axis">'
            f"{_format_tick(value)}</text>"
        )

    elements.extend(
        [
            f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_height}" '
            'stroke="#66788A" stroke-width="1"/>',
            f'<line x1="{left}" y1="{top + plot_height}" x2="{width - right}" '
            f'y2="{top + plot_height}" stroke="#66788A" stroke-width="1"/>',
            f'<text transform="translate(24 {top + plot_height / 2}) rotate(-90)" '
            f'text-anchor="middle" class="axis">{escape(y_label)}</text>',
        ]
    )

    group_width = plot_width / max(len(scenarios), 1)
    algorithms = list(dict.fromkeys(item.algorithm for item in summaries))
    bar_width = min(92.0, group_width * 0.8 / max(len(algorithms), 1))
    for scenario_index, scenario in enumerate(scenarios):
        center = left + group_width * (scenario_index + 0.5)
        for algorithm_index, algorithm in enumerate(algorithms):
            item = lookup[(scenario, algorithm)]
            value = value_getter(item)
            bar_height = plot_height * value / axis_maximum
            x = center + (algorithm_index - len(algorithms) / 2) * bar_width
            y = top + plot_height - bar_height
            elements.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width - 8:.1f}" '
                f'height="{bar_height:.1f}" rx="3" fill="{COLORS[algorithm]}"/>'
            )
            elements.append(
                f'<text x="{x + (bar_width - 8) / 2:.1f}" y="{max(y - 8, top + 12):.1f}" '
                f'text-anchor="middle" class="value">{_format_value(value)}</text>'
            )
        elements.append(
            f'<text x="{center:.1f}" y="{top + plot_height + 28}" text-anchor="middle" '
            f'class="label">{escape(_scenario_label(scenario))}</text>'
        )

    legend_start = width / 2 - 270
    for index, algorithm in enumerate(algorithms):
        legend_y = height - 48 + (index // 2) * 26
        x = legend_start + (index % 2) * 320
        elements.append(
            f'<rect x="{x:.1f}" y="{legend_y - 13}" width="18" height="18" '
            f'rx="2" fill="{COLORS[algorithm]}"/>'
        )
        elements.append(
            f'<text x="{x + 26:.1f}" y="{legend_y + 1}" class="legend">'
            f"{escape(LABELS[algorithm])}</text>"
        )

    elements.append("</svg>")
    return "\n".join(elements) + "\n"


def _scenario_label(value: str) -> str:
    labels = {
        "anel_8": "Anel", "malha_8": "Malha", "hub_8": "Hub",
        "anel_12_atalhos": "Anel com atalhos", "malha_12": "Malha em grade", "hubs_12": "Hub duplo",
    }
    return labels.get(value, value.replace("_", " ").title())


def _format_tick(value: float) -> str:
    return f"{value:.0f}" if value >= 10 else f"{value:.1f}"


def _format_value(value: float) -> str:
    return f"{value:.1f}"
