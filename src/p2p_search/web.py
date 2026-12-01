"""Servidor local da interface visual, usando somente a biblioteca padrão."""

from __future__ import annotations

import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .config import NetworkConfig
from .devserver import source_stamp
from .network import P2PNetwork

API_VERSION = 2
ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = {
    "anel_12_atalhos": ("Anel com atalhos", "12 peers, 15 conexões e três atalhos entre regiões do anel.", "ring"),
    "malha_12": ("Malha em grade", "12 peers em uma grade 3 × 4, com quatro diagonais e 21 conexões.", "grid"),
    "hubs_12": ("Hub duplo", "12 peers, dois hubs e 16 conexões, incluindo rotas entre os grupos.", "clusters"),
}
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


class VisualServer(HTTPServer):
    def __init__(self, port: int):
        self.source_stamp = source_stamp()
        self.configs = {
            key: NetworkConfig.from_file(ROOT / "cenarios" / f"{key}.json")
            for key in SCENARIOS
        }
        self.sessions: dict[str, dict[str, P2PNetwork]] = {}
        super().__init__(("127.0.0.1", port), VisualHandler)


class VisualHandler(BaseHTTPRequestHandler):
    server: VisualServer

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/api/cenarios":
            self.send_json({"api_version": API_VERSION, "scenarios": [
                {"id": key, "name": label, "description": description, "layout": layout}
                for key, (label, description, layout) in SCENARIOS.items()
            ]})
            return
        if path in STATIC_FILES:
            filename, content_type = STATIC_FILES[path]
            try:
                content = (ROOT / "interface" / filename).read_bytes()
            except OSError:
                self.send_json({"error": "Arquivo da interface não encontrado."}, 404)
                return
            self.send_bytes(content, content_type)
            return
        self.send_json({"error": "Página não encontrada."}, 404)

    def do_POST(self) -> None:
        if source_stamp() != self.server.source_stamp:
            self.send_json({"error": "O código Python mudou. Aguarde a recarga automática e atualize a página. Se necessário, reinicie com make visual."}, 503)
            return
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{self.headers.get('Host')}":
            self.send_json({"error": "Origem da requisição não permitida."}, 403)
            return
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            self.send_json({"error": "Envie os dados em JSON."}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16384:
                raise ValueError("Tamanho da requisição inválido.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("A requisição deve ser um objeto JSON.")
            session = self.headers.get("X-P2P-Session", "")
            if not re.fullmatch(r"[a-f0-9]{32}", session):
                raise ValueError("Recarregue a página para iniciar uma sessão.")
            scenario = data.get("scenario")
            if not isinstance(scenario, str) or scenario not in self.server.configs:
                raise ValueError("Selecione um cenário válido.")
            if session not in self.server.sessions:
                if len(self.server.sessions) >= 64:
                    del self.server.sessions[next(iter(self.server.sessions))]
                self.server.sessions[session] = {}
            networks = self.server.sessions[session]
            if scenario not in networks:
                networks[scenario] = P2PNetwork(self.server.configs[scenario])
            network = networks[scenario]
            path = urlsplit(self.path).path
            if path == "/api/rede":
                self.send_json(self.network_data(network))
            elif path == "/api/limpar":
                network.clear_learned_caches()
                self.send_json(self.network_data(network))
            elif path == "/api/buscar":
                if not all(isinstance(data.get(key), str) for key in ("node", "resource", "algorithm")):
                    raise ValueError("Informe nó, recurso e algoritmo.")
                result = network.search(
                    data["node"], data["resource"], data.get("ttl"),
                    data["algorithm"], trace=True, seed=data.get("seed"),
                    backtracking=data.get("backtracking", True),
                )
                self.send_json({"api_version": API_VERSION, "result": result.to_dict(), "network": self.network_data(network)})
            else:
                self.send_json({"error": "Operação não encontrada."}, 404)
        except (ValueError, TypeError, UnicodeDecodeError) as exc:
            self.send_json({"error": str(exc)}, 400)

    @staticmethod
    def network_data(network: P2PNetwork) -> dict[str, object]:
        return {
            "nodes": [
                {"id": node, "resources": sorted(resources), "cache": network.cache_for(node)}
                for node, resources in network.resources.items()
            ],
            "edges": network.config.edges,
        }

    def send_json(self, data: dict[str, object], status: int = 200) -> None:
        self.send_bytes(json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def send_bytes(self, content: bytes, content_type: str, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)


def serve(port: int = 8000) -> None:
    if not 1 <= port <= 65535:
        raise ValueError("A porta deve estar entre 1 e 65535.")
    with VisualServer(port) as server:
        print(f"Interface visual: http://127.0.0.1:{server.server_port}", flush=True)
        print("Abra esse endereço no navegador. Use Ctrl+C para encerrar.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nInterface encerrada.")
