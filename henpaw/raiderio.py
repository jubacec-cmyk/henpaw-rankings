"""Title cutoff figures from Raider.IO's public API.

Blizzard's leaderboards miss characters who only ran low keys on busy realms,
so the true number of rated characters (and so the number of 0.1% title
slots) is taken from Raider.IO when it is reachable.
"""
import json
import urllib.parse
import urllib.request

API = "https://raider.io/api/v1/mythic-plus"


def _get(path, **params):
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "mplus-rankings-site"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def title_cutoff(region, blizzard_season_id):
    """Return {slots, population, rating, updated} or None if unavailable."""
    try:
        slug = None
        for expansion_id in range(14, 8, -1):
            try:
                data = _get("static-data", expansion_id=expansion_id)
            except Exception:
                continue
            for season in data.get("seasons", []):
                if season.get("blizzard_season_id") == blizzard_season_id and season.get("is_main_season"):
                    slug = season["slug"]
                    break
            if slug:
                break
        if not slug:
            return None
        cutoffs = _get("season-cutoffs", season=slug, region=region)["cutoffs"]
        def figures(key):
            top = cutoffs[key]["all"]
            return {
                "slots": top["quantilePopulationCount"],
                "population": top["totalPopulationCount"],
                "rating": top["quantileMinValue"],
                "updated": cutoffs.get("updatedAt"),
            }
        result = figures("p999")
        try:  # the top 1% bracket, shown as a second breakdown
            result["top1"] = figures("p990")
        except Exception:
            pass
        return result
    except Exception as err:  # never let this break the collection
        print(f"Raider.IO cutoff unavailable: {err}")
        return None
