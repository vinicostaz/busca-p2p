import unittest

from p2p_search import ConfigError, NetworkConfig


def base_config():
    return {
        "num_nodes": 3,
        "min_neighbors": 1,
        "max_neighbors": 2,
        "resources": {"n1": ["r1"], "n2": ["r2"], "n3": ["r3"]},
        "edges": [["n1", "n2"], ["n2", "n3"]],
    }


class ConfigTests(unittest.TestCase):
    def test_accepts_connected_valid_network(self):
        config = NetworkConfig.from_dict(base_config())
        self.assertEqual(config.num_nodes, 3)
        self.assertEqual(config.adjacency()["n2"], ("n1", "n3"))

    def test_rejects_partitioned_network(self):
        raw = base_config()
        raw["min_neighbors"] = 0
        raw["edges"] = [["n1", "n2"]]
        with self.assertRaisesRegex(ConfigError, "particionada"):
            NetworkConfig.from_dict(raw)

    def test_rejects_node_without_resources(self):
        raw = base_config()
        raw["resources"]["n2"] = []
        with self.assertRaisesRegex(ConfigError, "ao menos um recurso|não possui recursos"):
            NetworkConfig.from_dict(raw)

    def test_rejects_self_loop(self):
        raw = base_config()
        raw["edges"].append(["n1", "n1"])
        with self.assertRaisesRegex(ConfigError, "ele mesmo"):
            NetworkConfig.from_dict(raw)

    def test_rejects_degree_outside_limits(self):
        raw = base_config()
        raw["min_neighbors"] = 2
        with self.assertRaisesRegex(ConfigError, "possui 1 vizinho"):
            NetworkConfig.from_dict(raw)


if __name__ == "__main__":
    unittest.main()

