"""Compute rankings from the database and write the site's JSON files.

Usage: python -m henpaw.build [--region us] [--db data/runs.sqlite] [--out site/data]
"""
import argparse
import json
import os

from . import store
from .identity import merge_ids
from .ranking import character_standings, name_shard, rank_runs
from .resilient import resilient_level_at
from .title import title_report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="us")
    ap.add_argument("--db", default="data/runs.sqlite")
    ap.add_argument("--out", default="site/data")
    ap.add_argument("--shards", type=int, default=1024,
                    help="number of character lookup files")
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
        "specs": store.get_meta(db, "specs", {}),
        "dungeons": [],
    }
    dungeons = db.execute(
        "SELECT dungeon_id, name, timer_ms FROM dungeons ORDER BY name"
    ).fetchall()
    dungeon_ids = [d[0] for d in dungeons]

    def sightings():
        for completed, members in db.execute(
            "SELECT completed_ms, members FROM runs WHERE region=? AND season=?",
            (args.region, season),
        ):
            for m in json.loads(members):
                yield m["id"], m["name"], m["realm"], completed

    alias, label = merge_ids(sightings())
    print(f"{len(alias)} character ids merged into {len(label)} characters")

    def load(dungeon_id):
        runs = store.load_runs(db, args.region, season, dungeon_id)
        for r in runs:
            for m in r["members"]:
                m["id"] = alias.get(m["id"], m["id"])
                m["name"], m["realm"] = label.get(m["id"], (m["name"], m["realm"]))
        return runs

    published = {}
    characters = {}  # id -> [name, realm, {dungeon_id: [level, ms, higher, faster]}]
    for dungeon_id, name, timer_ms in dungeons:
        runs = load(dungeon_id)
        for cid, (member, level, ms, higher, faster) in character_standings(runs).items():
            entry = characters.setdefault(cid, [member["name"], member["realm"], {}])
            entry[2][str(dungeon_id)] = [level, ms, higher, faster]
        ranked = rank_runs(runs)
        kept = [r for r in ranked if r["kept"]]
        published[dungeon_id] = kept[: args.top]
        index["dungeons"].append({
            "id": dungeon_id, "name": name, "timer_ms": timer_ms,
            "timed_runs": len(ranked), "kept_runs": len(kept),
        })
        print(f"{name}: {len(ranked)} timed runs, {len(kept)} after dedup")

    # Timed-run history of every player on a published row, for resilient levels.
    history = {
        m["id"]: [] for rows in published.values() for r in rows for m in r["members"]
    }
    for dungeon_id, level, completed, members in db.execute(
        "SELECT dungeon_id, level, completed_ms, members FROM runs"
        " WHERE region=? AND season=? AND timed=1", (args.region, season)
    ):
        for m in json.loads(members):
            runs = history.get(alias.get(m["id"], m["id"]))
            if runs is not None:
                runs.append((completed, dungeon_id, level))

    for dungeon_id, name, timer_ms in dungeons:
        rows = []
        for r in published[dungeon_id]:
            resilient = {}
            for m in r["members"]:
                level = resilient_level_at(history[m["id"]], dungeon_ids, r["completed_ms"])
                if level is not None and level >= r["level"]:
                    resilient[m["id"]] = level
            rows.append({
                "rank": r["dedup_rank"],
                "overall": r["overall_rank"],
                "level": r["level"],
                "ms": r["duration_ms"],
                "at": r["completed_ms"],
                "best": r["best_for"],
                "resil": resilient,
                "members": r["members"],
            })
        with open(os.path.join(args.out, f"dungeon-{dungeon_id}.json"), "w") as f:
            json.dump({"id": dungeon_id, "name": name, "timer_ms": timer_ms,
                       "runs": rows}, f, separators=(",", ":"))
    report = title_report(characters, dungeons, population=len(label))
    report["top_runs"] = {
        str(d): [rows[0]["level"], rows[0]["duration_ms"],
                 [m["name"] for m in rows[0]["members"]]]
        for d, rows in published.items() if rows
    }
    with open(os.path.join(args.out, "title.json"), "w") as f:
        json.dump(report, f, separators=(",", ":"), ensure_ascii=False)
    print(f"title: {report['spots']} spots, cutoff {report['cutoff_rating']}")

    # Character lookup files, split by a hash of the lowercased name.
    shards = [[] for _ in range(args.shards)]
    for entry in characters.values():
        if entry[0]:
            shards[name_shard(entry[0], args.shards)].append(entry)
    chars_dir = os.path.join(args.out, "chars")
    os.makedirs(chars_dir, exist_ok=True)
    for i, entries in enumerate(shards):
        with open(os.path.join(chars_dir, f"{i}.json"), "w") as f:
            json.dump(entries, f, separators=(",", ":"), ensure_ascii=False)
    index["character_shards"] = args.shards
    index["characters"] = len(characters)
    print(f"{len(characters)} characters in {args.shards} lookup files")

    with open(os.path.join(args.out, "index.json"), "w") as f:
        json.dump(index, f, separators=(",", ":"))


if __name__ == "__main__":
    main()
