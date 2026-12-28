"""The dedup rule.

Within one dungeon, a run stays on the leaderboard only if it is the best run
in that dungeon for at least one of its characters. "Best" is the highest key
level, then the fastest time, then the earliest completion.
"""


def sort_key(run):
    return (-run["level"], run["duration_ms"], run["completed_ms"], run["run_key"])


def rank_runs(runs, timed_only=True):
    """Return runs sorted best first, each annotated with:

    overall_rank  rank among all (timed) runs
    kept          True if the run survives deduplication
    dedup_rank    rank among surviving runs (None if removed)
    best_for      ids of the characters for whom this is their best run
    """
    pool = [r for r in runs if r["timed"]] if timed_only else list(runs)
    pool.sort(key=sort_key)

    best_run_of = {}
    for run in pool:  # best first, so the first sighting is the best
        for member in run["members"]:
            best_run_of.setdefault(member["id"], run["run_key"])

    ranked = []
    dedup_rank = 0
    for overall_rank, run in enumerate(pool, start=1):
        best_for = [
            m["id"] for m in run["members"]
            if best_run_of[m["id"]] == run["run_key"]
        ]
        kept = bool(best_for)
        if kept:
            dedup_rank += 1
        ranked.append({
            **run,
            "overall_rank": overall_rank,
            "kept": kept,
            "dedup_rank": dedup_rank if kept else None,
            "best_for": best_for,
        })
    return ranked


def character_standings(runs, timed_only=True):
    """Each character's best run in one dungeon, and how many characters are ahead.

    Returns {character_id: (member, level, duration_ms, higher, faster)} where
    higher  = unique characters whose best run is a higher key level
    faster  = unique characters whose best run is the same level but quicker
    The two are separate counts and are never added together here.
    """
    pool = [r for r in runs if r["timed"]] if timed_only else list(runs)
    pool.sort(key=sort_key)

    standings = {}
    level = None
    seen_above_level = 0      # characters whose best is a higher level
    seen_in_level = 0         # characters at this level, strictly faster so far
    pending = 0               # characters at this level with the current duration
    duration = None
    for run in pool:
        if run["level"] != level:
            seen_above_level += seen_in_level + pending
            seen_in_level, pending = 0, 0
            level, duration = run["level"], run["duration_ms"]
        elif run["duration_ms"] != duration:
            seen_in_level += pending
            pending = 0
            duration = run["duration_ms"]
        for member in run["members"]:
            if member["id"] not in standings:
                standings[member["id"]] = (
                    member, level, duration, seen_above_level, seen_in_level
                )
                pending += 1
    return standings


def name_shard(name, shards):
    """FNV-1a hash of the lowercased name; the site computes the same value."""
    h = 0x811C9DC5
    for byte in name.lower().encode("utf-8"):
        h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    return h % shards
