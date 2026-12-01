"""Simulador de buscas em redes P2P não estruturadas."""

from .config import ConfigError, NetworkConfig
from .network import ALGORITHMS, P2PNetwork
from .result import SearchResult

__all__ = ["ALGORITHMS", "ConfigError", "NetworkConfig", "P2PNetwork", "SearchResult"]

