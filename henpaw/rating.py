"""Mythic+ rating for a timed run, fitted to Blizzard's own per-run ratings.

score = 185 + 15 * key level + up to 15 for speed, where the speed bonus grows
linearly until the run is 40% faster than the timer. A character's rating is
the sum of their best score in each dungeon. Untimed runs are not scored here.
"""
BASE = 185.0
PER_LEVEL = 15.0
MAX_TIME_BONUS = 15.0
MAX_FASTER = 0.4


def run_score(level, duration_ms, timer_ms):
    faster = (timer_ms - duration_ms) / timer_ms
    bonus = MAX_TIME_BONUS * min(max(faster, 0.0), MAX_FASTER) / MAX_FASTER
    return BASE + PER_LEVEL * level + bonus
