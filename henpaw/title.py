"""Estimate the 0.1% title cutoff (or another top share) and describe the keys behind it."""
import math
from collections import Counter


TITLE_SHARE = 0.001
WINDOW = 30   # each row looks at this many title players nearest its point


def title_report(rated, dungeons, population, official=None, share=TITLE_SHARE):
    """rated: [(rating, name, realm, {dungeon_id(str): [level, ms, ...]})], best first.
    dungeons: list of (dungeon_id, name, timer_ms). population: characters seen.
    """
    spots = max(1, min(math.ceil(population * share), len(rated)))
    if official:  # Raider.IO sees more characters than the leaderboards do
        spots = max(1, min(int(official["slots"]), len(rated)))
        population = official["population"]
    title = rated[:spots]
    window = min(WINDOW, spots)

    def describe(label, note, centre):
        lo = max(0, min(centre - window // 2, spots - window))
        group = title[lo: lo + window]
        setups = Counter()
        per_dungeon = {str(d): Counter() for d, _, _ in dungeons}
        for _, _, _, best in group:
            levels = Counter(v[0] for v in best.values())
            setups[tuple(sorted(levels.items(), reverse=True))] += 1
            for d, v in best.items():
                per_dungeon[d][v[0]] += 1
        return {
            "label": label,
            "note": note,
            "rank": centre + 1,
            "rating": round(title[min(centre, spots - 1)][0], 1),
            "players": len(group),
            # Lowest and highest rating among the players looked at for this row.
            "band": [round(group[-1][0], 1), round(group[0][0], 1)],
            "setups": [
                {"keys": [[lvl, n] for lvl, n in setup], "players": count}
                for setup, count in setups.most_common(3)
            ],
            # For each dungeon, how many of these players have each key level.
            "dungeons": {
                d: sorted(c.items(), reverse=True) for d, c in per_dungeon.items() if c
            },
        }

    points = [
        describe("100th percentile", "the top-rated players in the region", 0),
        describe("75th percentile", "three quarters of the way up from the cutoff", round(spots * 0.25)),
        describe("50th percentile", "the middle of title range", round(spots * 0.5)),
        describe("25th percentile", "a quarter of the way up from the cutoff", round(spots * 0.75)),
        describe("Cutoff", "the last players inside title range", spots - 1),
    ]
    top_rating, top_name, top_realm, top_best = rated[0]
    return {
        "population": population,
        "spots": spots,
        "cutoff_rating": round(title[-1][0], 1),
        "raiderio": official,
        "points": points,
        "top_player": {
            "name": top_name, "realm": top_realm, "rating": round(top_rating, 1),
            "dungeons": {d: [v[0], v[1]] for d, v in top_best.items()},
        },
    }
