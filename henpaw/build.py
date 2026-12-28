"""Compute rankings from the database and write the site's JSON files.

Usage: python -m henpaw.build [--region us] [--db data/runs.sqlite] [--out site/data]
"""
import argparse
import json
import os

from . import store
from .ranking import rank_runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="us")
    ap.add_argument("--db", default="data/runs.sqlite")
    ap.add_argument("--out", default="site/data")
    ap.add_argument("--top", type=int, default=1000,
                    help="deduplicated runs to publish per dungeon")
    args = ap.parse_args()

    db = store.connect(args.db)
    season = store.get_meta(db, f"{args.region}:season")
    os.makedirs(args.out, exist_ok=True)
    index = {
        "region": args.region,
        "season": season,
        "updated": store.get_meta(db, f"{args.region}:updated"),
        "dungeons": [],
    }
    for dungeon_id, name, timer_ms in db.execute(
        "SELECT dungeon_id, name, timer_ms FROM dungeons ORDER BY name"
    ).fetchall():
        ranked = rank_runs(store.load_runs(db, args.region, season, dungeon_id))
        kept = [r for r in ranked if r["kept"]]
        rows = [
            {
                "rank": r["dedup_rank"],
                "overall": r["overall_rank"],
                "level": r["level"],
                "ms": r["duration_ms"],
                "at": r["completed_ms"],
                "best": r["best_for"],
                "members": r["members"],
            }
            for r in kept[: args.top]
        ]
        with open(os.path.join(args.out, f"dungeon-{dungeon_id}.json"), "w") as f:
            json.dump({"id": dungeon_id, "name": name, "timer_ms": timer_ms,
                       "runs": rows}, f, separators=(",", ":"))
        index["dungeons"].append({
            "id": dungeon_id, "name": name, "timer_ms": timer_ms,
            "timed_runs": len(ranked), "kept_runs": len(kept),
        })
        print(f"{name}: {len(ranked)} timed runs, {len(kept)} after dedup")
    with open(os.path.join(args.out, "index.json"), "w") as f:
        json.dump(index, f, separators=(",", ":"))


if __name__ == "__main__":
    main()
