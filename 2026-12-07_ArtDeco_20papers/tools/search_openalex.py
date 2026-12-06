#!/usr/bin/env python3
"""Reproducible OpenAlex search for OA Art Deco design-history papers."""
import json, urllib.request, urllib.parse, time
UA = {"User-Agent": "WorkBuddyResearch/1.0 (mailto:jingwen706904@gmail.com)"}

def q(params):
    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return json.load(r)

SEARCHES = [
    ("zh_design_history", "装饰艺术运动 设计史", "language:zh,is_oa:true"),
    ("zh_artdeco", "装饰艺术运动", "language:zh,is_oa:true"),
    ("en_designhistory", "Art Deco design history", "is_oa:true"),
    ("en_artdeco_arch", "Art Deco architecture design history", "is_oa:true"),
    ("en_artdeco_graphic", "Art Deco graphic design", "is_oa:true"),
    ("en_artdeco_interior", "Art Deco interior design", "is_oa:true"),
]
seen = {}
for label, search, filt in SEARCHES:
    try:
        d = q({"search": search, "filter": filt, "per-page": 40, "sort": "relevance_score:desc"})
        for w in d["results"]:
            seen.setdefault(w["id"], w)
        print(f"{label}: {len(d['results'])} hits, cumulative {len(seen)}")
    except Exception as e:
        print(label, "ERR", repr(e))
    time.sleep(0.5)

def score(w):
    inv = w.get("abstract_inverted_index")
    abstract = ""
    if inv:
        mx = max((max(v) for v in inv.values()), default=0)
        arr = [""] * (mx + 1)
        for word, poss in inv.items():
            for p in poss: arr[p] = word
        abstract = " ".join(arr).lower()
    text = ((w.get("title") or "") + " " + abstract).lower()
    s = 0
    for kw, wt in [("装饰艺术", 6), ("art deco", 6), ("déco", 5), ("设计史", 5),
                   ("design history", 5), ("设计", 2), ("design", 2), ("heritage", 3),
                   ("graphic", 2), ("interior", 2), ("china", 3)]:
        if kw in text: s += wt
    if w.get("language") == "zh": s += 8
    if (w.get("best_oa_location") or {}).get("pdf_url"): s += 3
    return s

ranked = sorted(seen.values(), key=score, reverse=True)
cands = [w for w in ranked if any(k in (w.get("title") or "").lower()
         for k in ["装饰艺术", "art deco", "déco", "deco"])]
out = []
for w in cands[:20]:
    loc = w.get("best_oa_location") or {}
    out.append({"id": w["id"], "doi": w.get("doi"), "title": w.get("title"),
                "publication_year": w.get("publication_year"), "language": w.get("language"),
                "journal": ((w.get("primary_location") or {}).get("source") or {}).get("display_name"),
                "authors": [a["author"]["display_name"] for a in w.get("authorships", [])][:8],
                "cited_by": w.get("cited_by_count"), "is_oa": (w.get("open_access") or {}).get("is_oa"),
                "pdf_url": loc.get("pdf_url"), "oa_url": loc.get("landing_page_url") or loc.get("pdf_url")})
json.dump(out, open("data/candidates.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"Wrote {len(out)} candidates to data/candidates.json")
