#!/usr/bin/env python3
"""Build .osm files that fix start_date/end_date on Newberry chronology relations.

Issue: https://github.com/OpenHistoricalMap/issues/issues/1488

Downloads live data from Overpass, then for each Newberry chronology:
  - start_date = earliest member start_date
  - end_date   = latest member end_date (removed if any member has no end_date)
Skips a chronology when:
  - its dates are already right
  - it has start_date:edtf / end_date:edtf
  - its current dates do not match any member (someone set them by hand)
  - a member has no start_date, or members come from different states
Output: out/<state>.osm, out/changes.csv, out/skipped.csv, out/report.md
"""
import csv
import json
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from xml.sax.saxutils import quoteattr

OVERPASS = "https://overpass-api.openhistoricalmap.org/api/interpreter"
UA = "openhistory-chronology-dates-fix/1.0"
QUERY = """
[out:json][timeout:600];
rel["type"="chronology"]["source:name"="Newberry Library Atlas of Historical County Boundaries"];
out meta;
rel(r);
out tags;
"""

OUT = Path(__file__).parent / "out"


def download():
    data = urllib.parse.urlencode({"data": QUERY}).encode()
    req = urllib.request.Request(OVERPASS, data=data, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.load(r)
    if d.get("remark"):
        sys.exit(f"Overpass error: {d['remark']}")
    print(f"Overpass data as of {d['osm3s']['timestamp_osm_base']}", file=sys.stderr)
    return d["elements"]


def relation_xml(el, tags):
    lines = [f'  <relation id="{el["id"]}" action="modify" version="{el["version"]}" visible="true">']
    for m in el["members"]:
        lines.append(f'    <member type={quoteattr(m["type"])} ref="{m["ref"]}" role={quoteattr(m["role"])}/>')
    for k in sorted(tags):
        lines.append(f"    <tag k={quoteattr(k)} v={quoteattr(tags[k])}/>")
    lines.append("  </relation>")
    return "\n".join(lines)


def main():
    elements = download()
    chronos = [e for e in elements if "members" in e]
    tags_by_id = {e["id"]: e.get("tags", {}) for e in elements}
    print(f"Chronologies: {len(chronos)}", file=sys.stderr)

    by_state = defaultdict(list)
    changes, skipped = [], []
    correct = 0

    for el in sorted(chronos, key=lambda e: e["id"]):
        tags = el.get("tags", {})
        name = tags.get("name", "")

        def skip(reason):
            skipped.append({"relation": el["id"], "name": name, "reason": reason})

        mems = el["members"]
        if any(m["type"] != "relation" or m["ref"] not in tags_by_id for m in mems):
            skip("non-relation or missing member")
            continue
        mtags = [tags_by_id[m["ref"]] for m in mems]
        starts = [t.get("start_date", "") for t in mtags]
        ends = [t.get("end_date", "") for t in mtags]
        if "" in starts:
            skip("member without start_date")
            continue

        new_start = min(starts)
        new_end = "" if "" in ends else max(ends)
        cur_start = tags.get("start_date", "")
        cur_end = tags.get("end_date", "")
        if (cur_start, cur_end) == (new_start, new_end):
            correct += 1
            continue
        if "start_date:edtf" in tags or "end_date:edtf" in tags:
            skip("has start_date:edtf/end_date:edtf")
            continue
        if (cur_start, cur_end) not in set(zip(starts, ends)):
            skip(f"custom dates {cur_start!r}..{cur_end!r}, members {new_start!r}..{new_end!r}")
            continue

        prefixes = {t["nl_ahcb:id_text"][:2] for t in mtags if t.get("nl_ahcb:id_text")}
        if len(prefixes) != 1:
            skip(f"member state prefixes: {sorted(prefixes) or 'none'}")
            continue
        state = prefixes.pop()

        new_tags = dict(tags)
        new_tags["start_date"] = new_start
        if new_end:
            new_tags["end_date"] = new_end
        else:
            new_tags.pop("end_date", None)

        by_state[state].append(relation_xml(el, new_tags))
        changes.append({"state": state, "relation": el["id"], "name": name,
                        "old_start": cur_start, "old_end": cur_end,
                        "new_start": new_start, "new_end": new_end})

    OUT.mkdir(exist_ok=True)
    for f in OUT.glob("*.osm"):
        f.unlink()
    for state, rels in sorted(by_state.items()):
        (OUT / f"{state}.osm").write_text(
            "<?xml version='1.0' encoding='UTF-8'?>\n<osm version='0.6' generator='fix_dates.py'>\n"
            + "\n".join(rels) + "\n</osm>\n")

    fields = ["state", "relation", "name", "old_start", "old_end", "new_start", "new_end"]
    with open(OUT / "changes.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(changes)
    with open(OUT / "skipped.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["relation", "name", "reason"])
        w.writeheader()
        w.writerows(skipped)

    lines = ["# Report", "",
             f"- Chronologies: {len(chronos)}",
             f"- Already correct: {correct}",
             f"- To change: {len(changes)} in {len(by_state)} files",
             f"- Skipped: {len(skipped)} (see skipped.csv)", "",
             "| file | relations |", "|---|---|"]
    lines += [f"| {s}.osm | {len(r)} |" for s, r in sorted(by_state.items())]
    (OUT / "report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[2:6]), file=sys.stderr)


if __name__ == "__main__":
    main()
