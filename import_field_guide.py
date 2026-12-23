#!/usr/bin/env python3
"""Import the "Free Data Sources - Field Guide" export into the databytes catalog.

Usage:
    python3 tools/import_field_guide.py path/to/Field_Guide.md

Safe to run again and again (every time a fresh Field Guide export is saved):
  * Never deletes an entry. Sources that the Field Guide marks unavailable stay,
    flagged "shut_down".
  * Matches entries by URL (then by name), so nothing is added twice.
  * Never overwrites Mike's own words. Text fields are refreshed from the Field
    Guide only on entries that came from it and that Mike hasn't reviewed yet
    (verdict still "unreviewed").
  * Adds the section tags (data / music / finance / civic) that decide which
    door an entry shows behind.

Writes public/data/databytes/sources.json and categories.json in place and
prints a short summary of what changed.
"""
import json, re, sys, datetime, pathlib, unicodedata
from urllib.parse import urlparse

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "public" / "data" / "databytes"
TODAY = datetime.date.today().isoformat()

# ---------------------------------------------------------------- categories
# Field Guide domain -> databytes category id. Categories new in this import
# are defined in NEW_CATEGORIES and appended to categories.json if missing.
DOMAIN_TO_CAT = {
    "Economy, markets & company finance": "economy",
    "Government spending, regulation & law": "federal-data",
    "Health, safety & drugs": "health",
    "Earth observation, weather & geospatial": "weather-geo",
    "Movement & activity trackers": "transport",
    "Conflict, disaster & humanitarian": "disasters",
    "Research corpora & web-scale": "research",
    "Reference, knowledge & attention": "reference",
    "OSINT & internet infrastructure": "internet",
    "Novelty & practice datasets": "novelty",
    "U.S. congressional finances": "congress-money",
    "Meta-catalogs (where to find more)": "meta-catalogs",
    "Music, film & entertainment": "entertainment",
}
NEW_CATEGORIES = [
    {"id": "markets", "label": "Markets, rates & company filings", "sensitive": False},
    {"id": "personal-finance", "label": "Personal finance & big purchases", "sensitive": False},
    {"id": "congress-money", "label": "Congressional wealth & stock trades", "sensitive": False},
    {"id": "disasters", "label": "Disasters, conflict & humanitarian", "sensitive": False},
    {"id": "transport", "label": "Transport & movement", "sensitive": False},
    {"id": "research", "label": "Research corpora & web-scale data", "sensitive": False},
    {"id": "reference", "label": "Reference & knowledge", "sensitive": False},
    {"id": "internet", "label": "Internet infrastructure & security", "sensitive": False},
    {"id": "novelty", "label": "Novelty & practice datasets", "sensitive": False},
]
RELABEL = {"federal-data": "Government, law & FOIA"}

# The same source listed under two URLs: Field Guide URL -> existing catalog id.
# Add a line here whenever a re-import shows a near-duplicate.
SAME_AS = {
    "littlesis.org/api": "littlesis",
    "opensecrets.org": "opensecrets-donor-lookup",
    "fec.gov/data": "fec-individual-contributions",
    "census.gov/data.html": "census-data",
    "cde.ucr.cjis.gov/latest/webapp": "fbi-crime-data-explorer",
    "archives.gov/research/catalog/help/api": "national-archives",
    "loc.gov/apis/additional-apis/chronicling-america-api": "library-of-congress",
}

# Named finance staples from the Field Guide that carry no focus tag.
FINANCE_NAMES = {"FRED", "ALFRED", "SEC EDGAR", "FDIC BankFind / FFIEC Call Reports",
                 "HMDA (mortgage data)", "CFTC Commitments of Traders", "OpenBB",
                 "Fannie Mae / Freddie Mac loan-level", "Bureau of Labor Statistics", "IMF Data"}


def focus_tags(desc):
    m = re.match(r"\[([^\]]+)\]\s*", desc)
    if not m:
        return [], desc
    tags = [t.strip().lower() for t in m.group(1).split("/") if t.strip()]
    return tags, desc[m.end():]


def pick_category(domain, tags, name):
    t = " ".join(tags)
    if re.search(r"campaign finance|political money|politics", t):
        return "political-donations"
    if "personal finance" in tags[:1]:
        return "personal-finance"
    if re.search(r"home buying|land|mortgage|construction", t) and domain in (
            "Economy, markets & company finance", "Earth observation, weather & geospatial",
            "Government spending, regulation & law"):
        return "property"
    if tags[:1] and tags[0].startswith("investing") and domain == "Economy, markets & company finance":
        return "markets"
    if "recent history" in t and domain in ("Research corpora & web-scale", "Reference, knowledge & attention"):
        return "archives"
    return DOMAIN_TO_CAT.get(domain, "meta-catalogs")


def sections_for(cat, tags, name, origin):
    s = {"data"}
    t = " ".join(tags)
    money = t.replace("campaign finance", "").replace("political money", "")
    if re.search(r"invest|finance|mortgage|home buying|land|construction", money) or cat in (
            "markets", "personal-finance", "property") or name in FINANCE_NAMES or (
            origin != "field-guide" and cat == "economy"):
        s.add("finance")
    if re.search(r"music|tv|film|entertainment", t) or cat == "entertainment":
        s.add("music")
    if re.search(r"campaign finance|political money|politics", t) or cat in ("political-donations", "congress-money", "voter"):
        s.add("civic")
    return [x for x in ("data", "music", "finance", "civic") if x in s]


# ---------------------------------------------------------------- parsing
UNESC = re.compile(r"\\([~\[\]*_<>#`])")


def clean(s):
    return UNESC.sub(r"\1", s).strip()


ENTRY = re.compile(r"^\[(?P<name>.+?)\]\((?P<url>[^)\s]+)\)(?:\s+(?P<flag>New|Unavailable|Check failed))?\s*$")
ACCESS = re.compile(r"^(?P<api>API\\?\*?|—)\s+(?P<files>Files\\?\*?|—)\s*(?P<note>.*)$")


def parse(md):
    lines = md.splitlines()
    out, domain, i = [], None, 0
    log_start = None
    while i < len(lines):
        ln = lines[i].strip()
        if ln.startswith("## "):
            title = re.sub(r"\s+\d+$", "", ln[3:].strip())
            if title.lower().startswith("update log"):
                log_start = i
                break
            domain = title
        else:
            m = ENTRY.match(ln)
            if m and domain:
                e = {"name": clean(m.group("name")), "url": m.group("url"), "flag": m.group("flag") or "",
                     "domain": domain, "desc": "", "unavail_note": "", "api": "no", "files": "no", "note": ""}
                j, body = i + 1, []
                while j < len(lines) and not ENTRY.match(lines[j].strip()) and not lines[j].startswith("## "):
                    if lines[j].strip():
                        body.append(lines[j].strip())
                    j += 1
                for b in body:
                    a = ACCESS.match(b)
                    if a and b is body[-1]:
                        e["api"] = {"API": "yes", "—": "no"}.get(a.group("api"), "partial")
                        e["files"] = {"Files": "yes", "—": "no"}.get(a.group("files"), "partial")
                        e["note"] = clean(a.group("note"))
                    elif b.startswith("Marked unavailable"):
                        e["unavail_note"] = clean(b)
                    elif not e["desc"]:
                        e["desc"] = clean(b)
                out.append(e)
                i = j
                continue
        i += 1
    log = []
    if log_start is not None:
        for ln in lines[log_start + 1:]:
            m = re.match(r"^-\s+([A-Z][a-z]+ \d{1,2}, \d{4})\s+(.*)$", ln.strip())
            if m:
                d = datetime.datetime.strptime(m.group(1), "%B %d, %Y").date().isoformat()
                log.append((d, clean(m.group(2))))
    return out, log


def first_seen(name, log):
    cands = {name, re.split(r"\s*\(", name)[0], re.split(r"\s*[:—]\s", name)[0]}
    p = re.search(r"\(([^)]+)\)", name)
    if p:
        cands.add(p.group(1))
    for c in list(cands):
        cands.add(re.sub(r"\s+(API|APIs|web service|Web Services)(\s+v\d+)?$", "", c))
    cands = {c.strip() for c in cands if len(c.strip()) >= 5}
    hits = [d for d, text in log for c in cands
            if re.search(r"(?<![\w-])" + re.escape(c) + r"(?![\w-])", text, re.I)]
    return min(hits) if hits else None


# ---------------------------------------------------------------- merge
def norm_url(u):
    p = urlparse(u.strip())
    host = p.netloc.lower().removeprefix("www.")
    return host + p.path.rstrip("/").lower()


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48].strip("-")


def fg_fields(e, log):
    tags, desc = focus_tags(e["desc"])
    cat = pick_category(e["domain"], tags, e["name"])
    api_bits = []
    if e["api"] == "yes": api_bits.append("api")
    caveats = []
    if e["flag"] == "Unavailable":
        caveats.append("shut_down")
    if re.search(r"non-?commercial", e["note"], re.I):
        caveats.append("noncommercial")
    if re.search(r"\b(key|account|token|registration|sign-?up|log ?in)\b", e["note"], re.I) and not re.search(r"keyless|no key|without (a )?key|no account|no sign-?up|no registration", e["note"], re.I):
        caveats.append("account_required")
    return {
        "name": e["name"], "url": e["url"], "category": cat, "focus": tags,
        "summary": desc, "access_note": e["note"],
        "api_level": e["api"], "files_level": e["files"],
        "access": {"web": True, "api": e["api"] != "no", "bulk": e["files"] != "no",
                   "account": "account_required" in caveats},
        "caveats": caveats,
        "fg_status": {"New": "active", "": "active", "Unavailable": "unavailable",
                      "Check failed": "check_failed"}[e["flag"]],
        "fg_status_note": e["unavail_note"],
        "fg_domain": e["domain"],
        "first_seen": first_seen(e["name"], log),
    }


def main(path):
    md = pathlib.Path(path).read_text(encoding="utf-8")
    entries, log = parse(md)
    if len(entries) < 50:
        sys.exit(f"Only {len(entries)} entries parsed - is this the Field Guide export? Nothing written.")
    sources = json.loads((DATA / "sources.json").read_text())
    cats = json.loads((DATA / "categories.json").read_text())

    have = {c["id"] for c in cats}
    for c in cats:
        if c["id"] in RELABEL:
            c["label"] = RELABEL[c["id"]]
    for c in NEW_CATEGORIES:
        if c["id"] not in have:
            cats.append(c)

    by_url = {}
    for s in sources:
        by_url.setdefault(norm_url(s["url"]), s)
    by_name = {s["name"].lower(): s for s in sources}
    ids = {s["id"] for s in sources}
    by_id = {s["id"]: s for s in sources}
    added, refreshed, linked, shutdown = [], 0, [], []
    claimed = set()  # each catalog entry takes at most one Field Guide entry per run

    for e in entries:
        f = fg_fields(e, log)
        key = norm_url(e["url"])
        # Exact name first (two Field Guide entries can share one URL), then known
        # duplicates, then URL (catches entries the Field Guide has renamed).
        s = None
        for cand in (by_name.get(e["name"].lower()), by_id.get(SAME_AS.get(key, "")), by_url.get(key)):
            if cand is not None and cand["id"] not in claimed:
                s = cand
                break
        if s is None:
            sid = slug(e["name"]) or "source"
            n = 2
            while sid in ids:
                sid = f"{slug(e['name'])}-{n}"; n += 1
            ids.add(sid)
            s = {"id": sid, "name": f["name"], "url": f["url"], "category": f["category"],
                 "tags": [], "coverage": "", "summary": f["summary"], "good_for": "",
                 "cost": "free", "cost_notes": "", "access": f["access"],
                 "verdict": "unreviewed", "mikes_take": "", "caveats": f["caveats"],
                 "added": TODAY, "reviewed": None, "origin": "field-guide"}
            sources.append(s); by_url.setdefault(key, s); by_name[s["name"].lower()] = s
            by_id[sid] = s; added.append(s["name"])
        elif s.get("origin", "bookmark") != "field-guide":
            linked.append(s["name"])
        claimed.add(s["id"])
        if norm_url(s["url"]) != key:
            s["fg_url"] = e["url"]  # e.g. the API docs page for a site Mike bookmarked
        # Field Guide-owned facts: always refreshed.
        s["focus"] = f["focus"]
        s["api_level"] = f["api_level"]
        s["files_level"] = f["files_level"]
        s["access_note"] = f["access_note"]
        s["fg_status"] = f["fg_status"]
        s["fg_status_note"] = f["fg_status_note"]
        s["fg_domain"] = f["fg_domain"]
        s["in_field_guide"] = True
        if f["first_seen"] and not s.get("first_seen"):
            s["first_seen"] = f["first_seen"]
        if f["fg_status"] == "unavailable":
            shutdown.append(s["name"])
            if "shut_down" not in s["caveats"]:
                s["caveats"].append("shut_down")
        # Text and category: only while the entry is still Field Guide-owned and unreviewed.
        if s.get("origin") == "field-guide" and s.get("verdict") == "unreviewed":
            for k in ("name", "url", "summary", "category"):
                if s[k] != f[k]:
                    s[k] = f[k]; refreshed += 1
            s["access"] = f["access"]
            s["caveats"] = sorted(set(f["caveats"]) | ({"shut_down"} & set(s["caveats"])))
        s["sections"] = sections_for(s["category"], s.get("focus", []), s["name"], s.get("origin", "bookmark"))

    for s in sources:  # entries not in the Field Guide still need sections/origin
        s.setdefault("origin", "bookmark")
        s.setdefault("in_field_guide", False)
        if "sections" not in s:
            s["sections"] = sections_for(s["category"], s.get("focus", []), s["name"], s["origin"])

    used = {s["category"] for s in sources}
    cats = [c for c in cats if c["id"] in used]
    (DATA / "sources.json").write_text(json.dumps(sources, indent=1, ensure_ascii=False) + "\n")
    (DATA / "categories.json").write_text(json.dumps(cats, indent=1, ensure_ascii=False) + "\n")

    door = {d: sum(d in s["sections"] for s in sources) for d in ("data", "music", "finance", "civic")}
    print(f"Field Guide entries parsed: {len(entries)}")
    print(f"New entries added: {len(added)}  |  already in catalog (linked, Mike's text kept): {len(linked)}")
    print(f"Field Guide text refreshed on unreviewed entries: {refreshed} fields  |  marked unavailable in the Field Guide: {len(shutdown)}")
    print(f"Catalog now: {len(sources)} entries, {len(cats)} categories")
    print("Per door: " + ", ".join(f"{k} {v}" for k, v in door.items()))
    if linked:
        print("Linked to existing entries: " + "; ".join(linked))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
