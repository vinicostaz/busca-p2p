import unittest

from p2p_search import ALGORITHMS, NetworkConfig, P2PNetwork


def line_network(size=3):
    raw = {
        "num_nodes": size,
        "min_neighbors": 1 if size > 1 else 0,
        "max_neighbors": 2 if size > 2 else max(0, size - 1),
        "resources": {f"n{i}": [f"r{i}"] for i in range(1, size + 1)},
        "edges": [[f"n{i}", f"n{i + 1}"] for i in range(1, size)],
    }
    return P2PNetwork(NetworkConfig.from_dict(raw))


class SearchTests(unittest.TestCase):
    def test_project_exposes_four_algorithms(self):
        self.assertEqual(ALGORITHMS, ("flooding", "informed_flooding", "random_walk", "informed_random_walk"))

    def test_flooding_finds_resource_and_counts_query_and_reply(self):
        result = line_network().search("n1", "r3", 2, "flooding")
        self.assertTrue(result.found)
        self.assertEqual(result.owner, "n3")
        self.assertEqual(result.path, ("n1", "n2", "n3"))
        self.assertEqual(result.messages, 4)
        self.assertEqual(result.nodes_involved, 3)

    def test_ttl_stops_search(self):
        result = line_network().search("n1", "r3", 1, "flooding")
        self.assertFalse(result.found)
        self.assertEqual(result.messages, 2)
        self.assertEqual(result.backtrack_messages, 1)
        self.assertEqual(result.nodes_involved, 2)

    def test_local_resource_costs_no_messages(self):
        result = line_network().search("n1", "r1", 0, "flooding")
        self.assertTrue(result.found)
        self.assertEqual(result.messages, 0)
        self.assertEqual(result.nodes_involved, 1)

    def test_informed_search_reuses_learned_location(self):
        network = line_network(4)
        first = network.search("n1", "r4", 3, "informed_flooding")
        second = network.search("n1", "r4", 3, "informed_flooding")
        self.assertEqual(first.messages, 6)
        self.assertTrue(second.found)
        self.assertTrue(second.cache_hit)
        self.assertEqual(second.owner, "n4")
        self.assertEqual(second.messages, 0)
        self.assertEqual(second.nodes_involved, 1)

    def test_uninformed_search_ignores_learned_cache(self):
        network = line_network(4)
        network.search("n1", "r4", 3, "informed_flooding")
        result = network.search("n1", "r4", 3, "flooding")
        self.assertFalse(result.cache_hit)
        self.assertEqual(result.messages, 6)

    def test_zero_ttl_can_use_origin_cache(self):
        network = line_network(3)
        network.search("n1", "r3", 2, "informed_flooding")
        result = network.search("n1", "r3", 0, "informed_flooding")
        self.assertTrue(result.found)
        self.assertTrue(result.cache_hit)
        self.assertEqual(result.messages, 0)

    def test_failed_flooding_returns_each_tree_edge_once(self):
        result = line_network(4).search("n1", "missing", 2, "flooding", trace=True)
        self.assertEqual(result.query_messages, 2)
        self.assertEqual(result.backtrack_messages, 2)
        returns = [(event["source"], event["target"]) for event in result.events if event["type"] == "backtrack"]
        self.assertEqual(returns, [("n3", "n2"), ("n2", "n1")])

    def test_walk_backtracks_from_dead_end_and_tries_another_branch(self):
        config = NetworkConfig.from_dict({
            "num_nodes": 3, "min_neighbors": 1, "max_neighbors": 2,
            "resources": {"n1": ["r1"], "n2": ["target"], "n3": ["r3"]},
            "edges": [["n1", "n2"], ["n1", "n3"]],
        })
        result = P2PNetwork(config).search("n1", "target", 2, "random_walk", seed=0, trace=True)
        self.assertTrue(result.found)
        self.assertEqual(result.query_messages, 2)
        self.assertEqual(result.backtrack_messages, 1)
        self.assertEqual(result.response_messages, 1)
        self.assertEqual(result.messages, 4)

    def test_walk_respects_depth_limit_on_a_single_branch(self):
        result = line_network(4).search("n1", "r4", 2, "random_walk", seed=0)
        self.assertFalse(result.found)
        self.assertEqual(result.query_messages, 2)
        self.assertEqual(result.backtrack_messages, 2)

    def test_backtracking_tries_next_branch_even_after_ttl_forward_queries(self):
        config = NetworkConfig.from_dict({
            "num_nodes": 3, "min_neighbors": 1, "max_neighbors": 2,
            "resources": {"n1": ["r1"], "n2": ["target"], "n3": ["r3"]},
            "edges": [["n1", "n2"], ["n1", "n3"]],
        })
        for algorithm in ("random_walk", "informed_random_walk"):
            with self.subTest(algorithm=algorithm):
                result = P2PNetwork(config).search("n1", "target", 1, algorithm, seed=0, trace=True)
                self.assertTrue(result.found)
                self.assertEqual(result.query_messages, 2)
                self.assertEqual(result.backtrack_messages, 1)
                self.assertEqual(result.path, ("n1", "n2"))
                self.assertEqual(result.messages, 4)

    def test_failed_backtracking_exhausts_all_branches_within_depth_limit(self):
        config = NetworkConfig.from_dict({
            "num_nodes": 3, "min_neighbors": 1, "max_neighbors": 2,
            "resources": {"n1": ["r1"], "n2": ["r2"], "n3": ["r3"]},
            "edges": [["n1", "n2"], ["n1", "n3"]],
        })
        result = P2PNetwork(config).search("n1", "missing", 1, "random_walk", seed=0)
        self.assertFalse(result.found)
        self.assertEqual(set(result.visited), {"n1", "n2", "n3"})
        self.assertEqual(result.query_messages, 2)
        self.assertEqual(result.backtrack_messages, 2)

    def test_backtracking_reexplores_a_node_reached_on_a_shorter_path(self):
        config = NetworkConfig.from_dict({
            "num_nodes": 5, "min_neighbors": 1, "max_neighbors": 3,
            "resources": {f"n{i}": [f"r{i}"] for i in range(1, 6)},
            "edges": [["n1", "n2"], ["n2", "n3"], ["n3", "n4"],
                      ["n1", "n4"], ["n4", "n5"]],
        })
        result = P2PNetwork(config).search("n1", "r5", 3, "random_walk", seed=1, trace=True)
        self.assertTrue(result.found)
        self.assertEqual(result.path, ("n1", "n4", "n5"))
        self.assertGreater(result.query_messages, result.ttl)
        self.assertTrue(any(event.get("shorter_path") for event in result.events))

    def test_classic_walk_still_limits_total_forward_queries(self):
        result = line_network(4).search("n1", "r4", 2, "random_walk", seed=0, backtracking=False)
        self.assertFalse(result.found)
        self.assertEqual(result.query_messages, 2)
        self.assertEqual(result.backtrack_messages, 0)

    def test_trace_message_count_equals_result_for_all_algorithms(self):
        for algorithm in ALGORITHMS:
            with self.subTest(algorithm=algorithm):
                result = line_network().search("n1", "missing", 5, algorithm, seed=5, trace=True)
                count = sum(event["type"] in {"query", "response", "backtrack"} for event in result.events)
                self.assertEqual(result.messages, count)

    def test_backtracking_can_be_disabled(self):
        result = line_network().search("n1", "r3", 1, "flooding", backtracking=False)
        self.assertEqual(result.messages, 1)
        self.assertEqual(result.backtrack_messages, 0)


if __name__ == "__main__":
    unittest.main()

