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
