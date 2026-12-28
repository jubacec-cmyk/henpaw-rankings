"""Treat one character as one identity even when Blizzard's id for it changes.

Blizzard's character id sometimes changes mid-season (about 1% of characters)
while the name and realm stay the same. Ids that share a name and realm, and
whose runs do not overlap in time, are merged into one identity.
"""


def merge_ids(sightings):
    """sightings: iterable of (id, name, realm, completed_ms).

    Returns (alias, label): alias maps every id to its canonical id, and label
    maps a canonical id to its most recent (name, realm).
    """
    spans = {}     # (name, realm) -> {id: [first, last]}
    latest = {}    # id -> (completed, name, realm)
    for cid, name, realm, when in sightings:
        ids = spans.setdefault((name, realm), {})
        span = ids.get(cid)
        if span is None:
            ids[cid] = [when, when]
        else:
            if when < span[0]:
                span[0] = when
            if when > span[1]:
                span[1] = when
        if cid not in latest or when > latest[cid][0]:
            latest[cid] = (when, name, realm)

    parent = {}

    def find(x):
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x])
            x = parent[x]
        return x

    for ids in spans.values():
        if len(ids) < 2:
            continue
        ordered = sorted(ids.items(), key=lambda kv: kv[1][0])
        for (a, span_a), (b, span_b) in zip(ordered, ordered[1:]):
            if span_a[1] < span_b[0]:  # one stops before the next starts
                parent[find(b)] = find(a)

    alias = {cid: find(cid) for cid in latest}
    label = {}
    for cid, (when, name, realm) in latest.items():
        root = alias[cid]
        if root not in label or when > label[root][0]:
            label[root] = (when, name, realm)
    return alias, {root: (n, r) for root, (_, n, r) in label.items()}
