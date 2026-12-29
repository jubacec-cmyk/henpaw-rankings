"""Collect Mythic+ leaderboards for one region into SQLite.

Usage: python -m henpaw.collect [--region us] [--db data/runs.sqlite]
                                [--periods all|current|N]
"""
import argparse
import re
import time
from concurrent.futures import ThreadPoolExecutor

from . import raiderio, store
from .blizzard import BlizzardClient


def id_from_href(href):
    return int(re.search(r"/(\d+)(?:\?|$)", href).group(1))


def parse_leaderboard(board, region, season, period, dungeon_id, timer_ms):
    """Turn one leaderboard response into run records."""
    runs = []
    for group in board.get("leading_groups", []):
        members = []
        for m in group.get("members", []):
            profile = m.get("profile", {})
            realm = profile.get("realm", {})
            members.append({
                # Character ids are only unique within a realm.
                "id": f"{realm.get('id')}-{profile.get('id')}",
                "name": profile.get("name"),
                "realm": realm.get("slug"),
                "spec": (m.get("specialization") or {}).get("id"),
            })
        if not members:
            continue
        duration = group["duration"]
        completed = group["completed_timestamp"]
        roster = ",".join(sorted(m["id"] for m in members))
        runs.append({
            # The same run shows up on each member's realm; this key merges them.
            "run_key": f"{region}:{dungeon_id}:{completed}:{duration}:{roster}",
            "region": region,
            "season": season,
            "period": period,
            "dungeon_id": dungeon_id,
            "level": group["keystone_level"],
            "duration_ms": duration,
            "completed_ms": completed,
            "timed": timer_ms is None or duration <= timer_ms,
            "members": members,
        })
    return runs


def fetch_specs(api):
    """Role, name, class and icon for every playable specialization."""
    specs = {}
    index = api.get("/data/wow/playable-specialization/index", namespace="static")
    for entry in index["character_specializations"]:
        spec_id = entry["id"]
        detail = api.get(f"/data/wow/playable-specialization/{spec_id}", namespace="static")
        if not detail:
            continue
        media = api.get(f"/data/wow/media/playable-specialization/{spec_id}",
                        namespace="static") or {}
        icon = next((a["value"] for a in media.get("assets", [])
                     if a.get("key") == "icon"), None)
        specs[str(spec_id)] = {
            "name": detail["name"],
            "class": detail["playable_class"]["name"],
            "role": detail["role"]["type"],  # TANK, HEALER or DAMAGE
            "icon": icon,
        }
    return specs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="us")
    ap.add_argument("--db", default="data/runs.sqlite")
    ap.add_argument("--periods", default="current",
                    help="'current', 'all' (whole season) or a number of recent weeks")
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args()

    api = BlizzardClient(args.region)
    db = store.connect(args.db)

    season_index = api.get("/data/wow/mythic-keystone/season/index")
    season = season_index["current_season"]["id"]
    season_detail = api.get(f"/data/wow/mythic-keystone/season/{season}")
    season_periods = [p["id"] for p in season_detail["periods"]]
    current_period = api.get("/data/wow/mythic-keystone/period/index")["current_period"]["id"]
    season_periods = [p for p in season_periods if p <= current_period]
    if args.periods == "current":
        periods = [current_period]
    elif args.periods == "all":
        periods = season_periods
    else:
        periods = season_periods[-int(args.periods):]

    store.set_meta(db, "specs", fetch_specs(api))
    realm_names = api.get("/data/wow/realm/index") or {}
    store.set_meta(db, "realms", {r["slug"]: r["name"] for r in realm_names.get("realms", [])})

    realm_index = api.get("/data/wow/connected-realm/index")
    realms = [id_from_href(r["href"]) for r in realm_index["connected_realms"]]

    # The dungeons in rotation, taken from one realm's current leaderboards.
    dungeons = {}
    for realm in realms:
        index = api.get(f"/data/wow/connected-realm/{realm}/mythic-leaderboard/index")
        if index and index.get("current_leaderboards"):
            for lb in index["current_leaderboards"]:
                dungeons[lb["id"]] = lb["name"]
            break
    timers = {}
    art = {}
    for dungeon_id, name in dungeons.items():
        detail = api.get(f"/data/wow/mythic-keystone/dungeon/{dungeon_id}") or {}
        upgrades = detail.get("keystone_upgrades") or []
        timer = max((u["qualifying_duration"] for u in upgrades), default=None)
        timers[dungeon_id] = timer
        # Official artwork for the dungeon, used as a faint backdrop on the site.
        instance = (detail.get("dungeon") or {}).get("id")
        try:  # artwork is decoration: never let it stop the collection
            media = (api.get(f"/data/wow/media/journal-instance/{instance}", namespace="static")
                     if instance else None) or {}
        except Exception as err:
            print(f"No artwork for {name}: {err}")
            media = {}
        art[str(dungeon_id)] = next(
            (x["value"] for x in media.get("assets", []) if x.get("key") == "tile"), None)
        db.execute("INSERT OR REPLACE INTO dungeons VALUES (?,?,?)",
                   (dungeon_id, name, timer))
    store.set_meta(db, "dungeon_art", art)
    db.commit()

    jobs = [(r, d, p) for p in periods for d in dungeons for r in realms]
    print(f"season {season}, periods {periods[0]}..{periods[-1]}, "
          f"{len(realms)} realms, {len(dungeons)} dungeons, {len(jobs)} requests")

    def fetch(job):
        realm, dungeon_id, period = job
        board = api.get(
            f"/data/wow/connected-realm/{realm}/mythic-leaderboard/{dungeon_id}/period/{period}"
        )
        if not board:
            return []
        return parse_leaderboard(board, args.region, season, period,
                                 dungeon_id, timers[dungeon_id])

    api.token()  # fetch once before fanning out
    seen = 0
    with ThreadPoolExecutor(args.workers) as pool:
        for i, runs in enumerate(pool.map(fetch, jobs), start=1):
            store.save_runs(db, runs)
            seen += len(runs)
            if i % 200 == 0:
                print(f"  {i}/{len(jobs)} leaderboards, {seen} run entries")

    total = db.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
    store.set_meta(db, f"{args.region}:season", season)
    store.set_meta(db, f"{args.region}:raiderio_cutoff",
                   raiderio.title_cutoff(args.region, season))
    store.set_meta(db, f"{args.region}:updated", int(time.time()))
    print(f"done: {seen} entries read, {total} distinct runs stored")


if __name__ == "__main__":
    main()
