import unittest

from henpaw.ranking import rank_runs

TIMER = 30 * 60 * 1000


def run(key, level, seconds_left, members, completed=0):
    return {
        "run_key": key, "level": level, "timed": True,
        "duration_ms": TIMER - seconds_left * 1000,
        "completed_ms": completed,
        "members": [{"id": m} for m in members],
    }


class RankingTest(unittest.TestCase):
    def test_kyles_example(self):
        # A times a +24 with 1:30 left, then 0:50, then 0:45.
        # B joined only the 0:45 run, so it is B's best and stays.
        runs = [
            run("r130", 24, 90, ["A", "c1", "c2", "c3", "c4"]),
            run("r050", 24, 50, ["A", "c1", "c2", "c3", "c4"]),
            run("r045", 24, 45, ["A", "B", "c2", "c3", "c4"]),
        ]
        ranked = {r["run_key"]: r for r in rank_runs(runs)}
        self.assertTrue(ranked["r130"]["kept"])
        self.assertFalse(ranked["r050"]["kept"])
        self.assertTrue(ranked["r045"]["kept"])
        self.assertEqual(ranked["r045"]["best_for"], ["B"])
        self.assertEqual(ranked["r130"]["dedup_rank"], 1)
        self.assertEqual(ranked["r045"]["dedup_rank"], 2)
        self.assertEqual(ranked["r045"]["overall_rank"], 3)

    def test_higher_level_beats_faster_lower_key(self):
        runs = [
            run("low", 24, 600, ["A", "B", "C", "D", "E"]),
            run("high", 25, 1, ["A", "B", "C", "D", "E"]),
        ]
        ranked = rank_runs(runs)
        self.assertEqual(ranked[0]["run_key"], "high")
        self.assertTrue(ranked[0]["kept"])
        self.assertFalse(ranked[1]["kept"])

    def test_untimed_runs_are_left_out(self):
        depleted = run("dep", 30, 0, ["A", "B", "C", "D", "E"])
        depleted["timed"] = False
        ranked = rank_runs([depleted, run("ok", 20, 10, ["A", "B", "C", "D", "E"])])
        self.assertEqual([r["run_key"] for r in ranked], ["ok"])


class ResilientTest(unittest.TestCase):
    def test_level_is_lowest_best_across_all_dungeons_before_the_run(self):
        from henpaw.resilient import resilient_level_at
        history = [(10, 1, 23), (20, 2, 24), (30, 2, 22), (40, 3, 23)]
        self.assertIsNone(resilient_level_at(history, [1, 2, 3], 40))  # dungeon 3 not yet timed
        self.assertEqual(resilient_level_at(history, [1, 2, 3], 41), 23)
        self.assertIsNone(resilient_level_at([(1, 1, 5), (2, 2, 5)], [1, 2], 9))  # below minimum


if __name__ == "__main__":
    unittest.main()


class StandingsTest(unittest.TestCase):
    def test_higher_and_faster_are_counted_separately_by_unique_character(self):
        from henpaw.ranking import character_standings
        runs = [
            run("a", 25, 10, ["P1", "P2", "P3", "P4", "P5"]),
            run("b", 24, 90, ["P1", "P6", "P7", "P8", "P9"]),   # P1 already counted above
            run("c", 24, 50, ["P6", "P10", "P11", "P12", "P13"]),
            run("d", 24, 45, ["ME", "P10", "P11", "P12", "P13"]),
        ]
        standings = character_standings(runs)
        _, level, _, higher, faster = standings["ME"]
        self.assertEqual(level, 24)
        self.assertEqual(higher, 5)   # P1..P5 timed a +25
        self.assertEqual(faster, 8)   # P6..P9 and P10..P13 timed a faster +24
        self.assertEqual(standings["P1"][3:], (0, 0))

    def test_same_run_members_are_not_faster_than_each_other(self):
        from henpaw.ranking import character_standings
        standings = character_standings([run("a", 20, 5, ["A", "B", "C", "D", "E"])])
        self.assertEqual({s[4] for s in standings.values()}, {0})


class IdentityTest(unittest.TestCase):
    def test_sequential_ids_with_the_same_name_merge_but_overlapping_ones_do_not(self):
        from henpaw.identity import merge_ids
        alias, label = merge_ids([
            ("1", "Hen", "wra", 10), ("1", "Hen", "wra", 20),
            ("2", "Hen", "wra", 30), ("2", "Henny", "wra", 40),
            ("7", "Bob", "x", 10), ("7", "Bob", "x", 30), ("8", "Bob", "x", 20),
        ])
        self.assertEqual(alias["1"], alias["2"])
        self.assertEqual(label[alias["1"]], ("Henny", "wra"))
        self.assertNotEqual(alias["7"], alias["8"])
