# Henpaw Rankings

Mythic+ leaderboards with repeat runs removed. Within each dungeon, a run is
listed only if it is the best run (highest key, then fastest time) for at
least one of its five characters. Only timed runs count.

## How it works

1. `python -m henpaw.collect --periods all` reads every connected realm's
   Mythic+ leaderboard from the Blizzard API and stores each distinct run in
   `data/runs.sqlite`. Use `--periods current` for the weekly refresh.
2. `python -m henpaw.build` applies the dedup rule and writes `site/data/*.json`.
3. `site/` is a static site that reads those files.

Credentials come from `BLIZZARD_CLIENT_ID` and `BLIZZARD_CLIENT_SECRET`.

## Tests

    python -m unittest discover -s tests -t .
