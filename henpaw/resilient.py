"""Resilient keystone levels.

A player's resilient level is the highest key level they have timed (at that
level or above) in every dungeon of the season. It starts at MIN_LEVEL. We
compute it as of a moment in time, so a run only counts as a resilient key
for a player if they had already earned that level before the run.
"""
MIN_LEVEL = 12


def resilient_level_at(history, dungeon_ids, when_ms):
    """history: list of (completed_ms, dungeon_id, level) timed runs for one player."""
    best = {}
    for completed, dungeon_id, level in history:
        if completed < when_ms and level > best.get(dungeon_id, 0):
            best[dungeon_id] = level
    if any(d not in best for d in dungeon_ids):
        return None
    level = min(best[d] for d in dungeon_ids)
    return level if level >= MIN_LEVEL else None
