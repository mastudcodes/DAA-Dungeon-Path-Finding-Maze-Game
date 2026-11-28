"""Known results, edge cases, and independent exhaustive-path comparisons."""
import random
import unittest
from math import inf
from algorithms import (CycleError, Route, dijkstra, reconstruct_path,
                        reward_constrained_dp, topological_sort)
from dungeon_data import DungeonGraph, DungeonLevel, default_level


class AlgorithmTests(unittest.TestCase):
    def setUp(self):
        self.graph = default_level().graph

    def test_default_graph(self):
        self.assertEqual(self.graph.room_count, 8)
        self.assertEqual(len(self.graph.edges), 10)
        self.assertEqual(self.graph.adjacency[0], ((1, 2), (2, 3)))
        self.assertEqual(self.graph.adjacency[7], ())
        self.assertEqual(self.graph.rewards, (0, 5, 15, 5, 20, 25, 5, 0))

    def test_expected_dijkstra_and_reconstruction(self):
        result = dijkstra(self.graph, 0, 7)
        self.assertEqual(result.route, Route((0, 1, 3, 6, 7), 8, 15))
        self.assertEqual(result.distances[7], 8)
        self.assertEqual(reconstruct_path(result.predecessors, 0, 7), result.route.path)

    def test_unreachable(self):
        graph = DungeonGraph((0, 5), ())
        result = dijkstra(graph, 0, 1)
        self.assertIsNone(result.route)
        self.assertEqual(result.distances[1], inf)
        self.assertIsNone(reward_constrained_dp(graph, 0, 1, 10, 0).route)

    def test_topological_order(self):
        order = topological_sort(self.graph)
        positions = {v: i for i, v in enumerate(order)}
        self.assertEqual(set(order), set(range(8)))
        for source, destination, _ in self.graph.edges:
            self.assertLess(positions[source], positions[destination])

    def test_cycles_rejected_even_if_disconnected(self):
        for edges in (((0, 0, 0),), ((0, 1, 1), (1, 0, 1)),
                      ((1, 2, 0), (2, 1, 0))):
            graph = DungeonGraph((0, 1, 2), edges)
            with self.subTest(edges=edges):
                with self.assertRaises(CycleError):
                    topological_sort(graph)
                with self.assertRaises(CycleError):
                    reward_constrained_dp(graph, 0, 0, 2, 0)

    def test_expected_dp_and_predecessor(self):
        result = reward_constrained_dp(self.graph, 0, 7, 12, 35)
        self.assertEqual(result.route, Route((0, 2, 4, 6, 7), 10, 40))
        self.assertEqual(result.treasure_table[7][10], 40)
        self.assertEqual(result.predecessors[7][10], (6, 8))

    def test_budget_and_reward_boundaries(self):
        for budget, reward in ((9, 35), (12, 51), (0, 0)):
            self.assertIsNone(reward_constrained_dp(self.graph, 0, 7, budget, reward).route)
        self.assertEqual(reward_constrained_dp(self.graph, 0, 7, 10, 40).route.cost, 10)
        self.assertEqual(reward_constrained_dp(self.graph, 0, 7, 12, 0).route.cost, 8)

    def test_minimize_cost_instead_of_maximize_global_reward(self):
        result = reward_constrained_dp(self.graph, 0, 7, 12, 35)
        self.assertEqual(result.treasure_table[7][12], 45)
        self.assertEqual(result.route.cost, 10)

    def test_zero_cost_and_start_reward(self):
        graph = DungeonGraph((7, 3, 2), ((0, 1, 0), (1, 2, 0)))
        self.assertEqual(reward_constrained_dp(graph, 0, 2, 0, 12).route,
                         Route((0, 1, 2), 0, 12))
        self.assertEqual(reward_constrained_dp(graph, 1, 1, 0, 3).route,
                         Route((1,), 0, 3))
        self.assertIsNone(reward_constrained_dp(graph, 1, 1, 0, 4).route)

    def test_dijkstra_with_zero_cost_cycle(self):
        graph = DungeonGraph((2, 3, 4), ((0, 1, 0), (1, 0, 0), (1, 2, 1)))
        self.assertEqual(dijkstra(graph, 0, 2).route, Route((0, 1, 2), 1, 9))

    def test_deterministic_ties(self):
        edges = ((0, 1, 1), (0, 2, 1), (1, 3, 1), (2, 3, 1))
        for ordered in (edges, tuple(reversed(edges))):
            graph = DungeonGraph((0, 5, 5, 0), ordered)
            self.assertEqual(dijkstra(graph, 0, 3).route.path, (0, 1, 3))
            self.assertEqual(reward_constrained_dp(graph, 0, 3, 2, 5).route.path, (0, 1, 3))

    def test_invalid_graph_data(self):
        for rewards, edges in (((), ()), ((-1,), ()), ((True,), ()), ((1.5,), ()),
                               ((0,), ((0, 1, 1),)), ((0,), ((-1, 0, 1),)),
                               ((0,), ((0, 0, -1),)), ((0,), ((0, 0, 1.5),)),
                               ((0,), ((0, 0),)), ((0,), ((0, 0, 1), (0, 0, 2)))):
            with self.subTest(rewards=rewards, edges=edges):
                with self.assertRaises(ValueError):
                    DungeonGraph(rewards, edges)

    def test_invalid_algorithm_and_level_arguments(self):
        for room in (-1, 8, True, 1.5):
            with self.assertRaises(ValueError):
                dijkstra(self.graph, room, 7)
            with self.assertRaises(ValueError):
                reward_constrained_dp(self.graph, 0, room, 12, 35)
            with self.assertRaises(ValueError):
                DungeonLevel(self.graph, room, 7, 12, 35)
        for budget, reward in ((-1, 0), (1.5, 0), (12, -1), (12, True)):
            with self.assertRaises(ValueError):
                reward_constrained_dp(self.graph, 0, 7, budget, reward)
            with self.assertRaises(ValueError):
                DungeonLevel(self.graph, 0, 7, budget, reward)

    def test_reconstruction_validation(self):
        self.assertIsNone(reconstruct_path([None, None], 0, 1))
        self.assertEqual(reconstruct_path([None], 0, 0), (0,))
        for parents, start, end in (([None, 2, 1], 0, 2), ([None, 7], 0, 1),
                                     ([None], -1, 0)):
            with self.assertRaises(ValueError):
                reconstruct_path(parents, start, end)

    def test_against_exhaustive_paths_on_80_small_dags(self):
        rng = random.Random(42)
        for case in range(80):
            n = rng.randint(2, 7)
            ids = list(range(n))
            rng.shuffle(ids)  # Room IDs need not be topological order.
            graph = DungeonGraph(tuple(rng.randint(0, 9) for _ in ids),
                tuple((ids[i], ids[j], rng.randint(0, 4))
                      for i in range(n) for j in range(i + 1, n) if rng.random() < 0.45))
            budget, target = rng.randint(0, 12), rng.randint(0, 25)
            routes = []

            def enumerate_paths(room, path, cost, treasure):
                if room == ids[-1]:
                    routes.append(Route(path, cost, treasure))
                    return
                for neighbor, weight in graph.adjacency[room]:
                    enumerate_paths(neighbor, path + (neighbor,), cost + weight,
                                    treasure + graph.rewards[neighbor])

            enumerate_paths(ids[0], (ids[0],), 0, graph.rewards[ids[0]])
            feasible = [r for r in routes if r.cost <= budget and r.treasure >= target]
            actual = reward_constrained_dp(graph, ids[0], ids[-1], budget, target).route
            with self.subTest(case=case):
                if not feasible:
                    self.assertIsNone(actual)
                else:
                    cost = min(r.cost for r in feasible)
                    treasure = max(r.treasure for r in feasible if r.cost == cost)
                    self.assertEqual((actual.cost, actual.treasure), (cost, treasure))
                    self.assertIn(actual, feasible)
                shortest = dijkstra(graph, ids[0], ids[-1]).route
                if routes:
                    self.assertEqual(shortest.cost, min(r.cost for r in routes))
                else:
                    self.assertIsNone(shortest)


if __name__ == "__main__":
    unittest.main()
