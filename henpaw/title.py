"""Estimate the 0.1% title cutoff and describe the keys behind it."""
import math
from collections import Counter


TITLE_SHARE = 0.001
WINDOW_SHARE = 0.05   # each percentile point looks at this share of title players


def title_report(rated, dungeons, population, official=None):
    """rated: [(rating, name, realm, {dungeon_id(str): [level, ms, ...]})], best first.
    dungeons: list of (dungeon_id, name, timer_ms). population: characters seen.
    """
    spots = max(1, math.ceil(population * TITLE_SHARE))
    if official:  # Raider.IO sees more characters than the leaderboards do
        spots = max(1, min(int(official["slots"]), len(rated)))
        population = official["population"]
    title = rated[:spots]
    window = max(5, round(spots * WINDOW_SHARE))

    def describe(label, note, centre):
        lo = max(0, min(centre - window // 2, spots - window))
        group = title[lo: lo + window]
        setups = Counter()
        per_dungeon = {str(d): Counter() for d, _, _ in dungeons}
        for _, _, _, best in group:
            # A setup is the resilient level (the lowest key across all
            # dungeons) plus each dungeon timed above that level.
            if len(best) < len(dungeons):
                base = 0
            else:
                base = min(v[0] for v in best.values())
            extra = tuple(sorted(
                (d, v[0]) for d, v in best.items() if v[0] > base
            ))
            setups[(base, extra)] += 1
            for d, v in best.items():
                per_dungeon[d][v[0]] += 1
        return {
            "label": label,
            "note": note,
            "rank": centre + 1,
            "rating": round(title[min(centre, spots - 1)][0], 1),
            "players": len(group),
            "setups": [
                {"resil": base, "extra": [[d, lvl] for d, lvl in extra], "players": count}
                for (base, extra), count in setups.most_common(3)
            ],
            "dungeons": {
                d: c.most_common(1)[0][0] for d, c in per_dungeon.items() if c
            },
        }

    points = [
        describe("Right at the cutoff", "the last players inside title range", spots - 1),
        describe("25th percentile", "a quarter of the way up from the cutoff", round(spots * 0.75)),
        describe("50th percentile", "the middle of title range", round(spots * 0.5)),
        describe("75th percentile", "three quarters of the way up from the cutoff", round(spots * 0.25)),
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
