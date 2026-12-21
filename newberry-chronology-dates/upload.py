#!/usr/bin/env python3
"""Upload out/<state>.osm files to OHM, one changeset per file.

Issue: https://github.com/OpenHistoricalMap/issues/issues/1488

Credentials come from .env (or real env vars, or CLI args):
  OHM_CLIENT_ID=...
  OHM_CLIENT_SECRET=...
  OHM_TOKEN=...        # written by login

Login once (saves OHM_TOKEN to .env):
  python3 upload.py login [--client-id ID] [--client-secret SECRET]

Dry run (default, no writes):
  python3 upload.py run
  python3 upload.py run --only ct de

Upload:
  python3 upload.py run --only ct --apply
  python3 upload.py run --all --apply

Already uploaded files are recorded in out/uploaded.csv and skipped on rerun.
"""
import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

SITE = "https://www.openhistoricalmap.org"
API = f"{SITE}/api/0.6"
UA = "openhistory-chronology-dates-fix/1.0"
ISSUE = "https://github.com/OpenHistoricalMap/issues/issues/1488"
REDIRECT = "urn:ietf:wg:oauth:2.0:oob"

HERE = Path(__file__).parent
OUT = HERE / "out"
ENV_FILE = HERE / ".env"


def load_env():
    """Read KEY=VALUE lines from .env. Real env vars win."""
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def save_env(key, value):
    """Set KEY=value in .env, replacing an existing line."""
    lines = ENV_FILE.read_text().splitlines() if ENV_FILE.exists() else []
    lines = [l for l in lines if not l.strip().startswith(f"{key}=")]
    lines.append(f"{key}={value}")
    ENV_FILE.write_text("\n".join(lines) + "\n")
    os.chmod(ENV_FILE, 0o600)
LOG = OUT / "uploaded.csv"

STATES = {
    "ak": "Alaska", "al": "Alabama", "ar": "Arkansas", "az": "Arizona", "co": "Colorado",
    "ct": "Connecticut", "dc": "District of Columbia", "de": "Delaware", "nw": "Northwest Territory", "dk": "Dakota Territory", "fl": "Florida",
    "ga": "Georgia", "hi": "Hawaii", "ia": "Iowa", "id": "Idaho", "il": "Illinois",
    "in": "Indiana", "ks": "Kansas", "ky": "Kentucky", "la": "Louisiana", "ma": "Massachusetts",
    "md": "Maryland", "me": "Maine", "mi": "Michigan", "mn": "Minnesota", "mo": "Missouri",
    "ms": "Mississippi", "mt": "Montana", "nc": "North Carolina", "nd": "North Dakota",
    "ne": "Nebraska", "nh": "New Hampshire", "nj": "New Jersey", "nm": "New Mexico",
    "nv": "Nevada", "ny": "New York", "ok": "Oklahoma", "ol": "Orleans Territory",
    "or": "Oregon", "pa": "Pennsylvania", "ri": "Rhode Island", "sc": "South Carolina",
    "sd": "South Dakota", "tn": "Tennessee", "tx": "Texas", "ut": "Utah", "va": "Virginia",
    "vt": "Vermont", "wa": "Washington", "wi": "Wisconsin", "wv": "West Virginia", "wy": "Wyoming",
}


def request(method, url, data=None, token=None, ctype="text/xml"):
    headers = {"User-Agent": UA}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = ctype
        if isinstance(data, str):
            data = data.encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def cmd_login(args):
    args.client_id = args.client_id or os.environ.get("OHM_CLIENT_ID")
    args.client_secret = args.client_secret or os.environ.get("OHM_CLIENT_SECRET")
    if not args.client_id:
        sys.exit("Missing client id: use --client-id or OHM_CLIENT_ID in .env")
    params = {
        "client_id": args.client_id,
        "redirect_uri": REDIRECT,
        "response_type": "code",
        "scope": "read_prefs write_api",
    }
    print("Open this URL, approve, and paste the code:\n")
    print(f"{SITE}/oauth2/authorize?{urllib.parse.urlencode(params)}\n")
    code = input("code: ").strip()
    body = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": REDIRECT,
        "client_id": args.client_id,
    }
    if args.client_secret:
        body["client_secret"] = args.client_secret
    status, text = request("POST", f"{SITE}/oauth2/token", urllib.parse.urlencode(body),
                           ctype="application/x-www-form-urlencoded")
    if status != 200:
        sys.exit(f"token error {status}: {text}")
    token = json.loads(text)["access_token"]
    save_env("OHM_TOKEN", token)
    status, text = request("GET", f"{API}/user/details.json", token=token)
    user = json.loads(text)["user"]["display_name"] if status == 200 else "?"
    print(f"Saved OHM_TOKEN to {ENV_FILE} (user: {user})")


def changeset_xml(state):
    name = STATES.get(state, state.upper())
    tags = {
        "comment": f"Fix start_date/end_date of {name} county chronologies from their members (Newberry import)",
        "source": ISSUE,
        "created_by": "fix_dates.py",
    }
    inner = "".join(
        f'<tag k="{k}" v="{v.replace("&", "&amp;").replace(chr(34), "&quot;")}"/>'
        for k, v in tags.items()
    )
    return f"<osm><changeset>{inner}</changeset></osm>", tags["comment"]


def osmchange_xml(osm_file, cs_id):
    root = ET.parse(osm_file).getroot()
    change = ET.Element("osmChange", version="0.6", generator="upload.py")
    modify = ET.SubElement(change, "modify")
    for rel in root.findall("relation"):
        rel.attrib.pop("action", None)
        rel.attrib.pop("visible", None)
        rel.set("changeset", str(cs_id))
        modify.append(rel)
    return ET.tostring(change, encoding="unicode"), len(modify)


def uploaded_states():
    if not LOG.exists():
        return set()
    return {r["state"] for r in csv.DictReader(open(LOG)) if r["status"] == "ok"}


def log(state, count, cs_id, status, detail=""):
    new = not LOG.exists()
    with open(LOG, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "state", "relations", "changeset", "status", "detail"])
        w.writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    state, count, cs_id, status, detail[:300]])


def cmd_run(args):
    if args.apply and not (args.only or args.all):
        sys.exit("--apply needs --only <states> or --all")
    files = sorted(OUT.glob("*.osm"))
    if args.only:
        unknown = set(args.only) - {f.stem for f in files}
        if unknown:
            sys.exit(f"No file for: {' '.join(sorted(unknown))}")
        files = [f for f in files if f.stem in args.only]
    done = uploaded_states()
    files = [f for f in files if f.stem not in done]
    if not files:
        print("Nothing to upload.")
        return

    token = None
    if args.apply:
        token = os.environ.get("OHM_TOKEN", "")
        if not token:
            sys.exit("No token. Set OHM_TOKEN in .env or run: python3 upload.py login")
        status, text = request("GET", f"{API}/user/details.json", token=token)
        if status != 200:
            sys.exit(f"Token check failed {status}: {text}")
        user = json.loads(text)["user"]["display_name"]
        states = " ".join(f.stem for f in files)
        answer = input(f"Upload {len(files)} file(s) as {user}: {states}\nType 'yes' to continue: ")
        if answer.strip().lower() != "yes":
            sys.exit("Cancelled.")

    total = 0
    for f in files:
        state = f.stem
        cs_body, comment = changeset_xml(state)
        _, count = osmchange_xml(f, 0)
        total += count
        print(f"[{state}] {count} relations | {comment}")
        if not args.apply:
            continue

        status, text = request("PUT", f"{API}/changeset/create", cs_body, token)
        if status != 200:
            log(state, count, "", "error", f"create {status}: {text}")
            sys.exit(f"  create changeset failed {status}: {text}")
        cs_id = int(text.strip())

        diff, _ = osmchange_xml(f, cs_id)
        status, text = request("POST", f"{API}/changeset/{cs_id}/upload", diff, token)
        request("PUT", f"{API}/changeset/{cs_id}/close", "", token)
        if status != 200:
            # Diff upload is atomic: nothing was applied. 409 = someone edited a relation.
            log(state, count, cs_id, "error", f"upload {status}: {text}")
            print(f"  FAILED {status}: {text}")
            print("  Nothing applied. Rerun fix_dates.py to refresh, then retry.")
            if not args.keep_going:
                sys.exit(1)
            continue
        log(state, count, cs_id, "ok")
        print(f"  ok: {SITE}/changeset/{cs_id}")
        time.sleep(args.sleep)

    mode = "uploaded" if args.apply else "dry run, nothing uploaded"
    print(f"\n{len(files)} files, {total} relations ({mode})")


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("login")
    pl.add_argument("--client-id")
    pl.add_argument("--client-secret")
    pr = sub.add_parser("run")
    pr.add_argument("--only", nargs="+", help="state codes, e.g. ct de")
    pr.add_argument("--all", action="store_true", help="all states (needed with --apply if no --only)")
    pr.add_argument("--apply", action="store_true", help="really upload")
    pr.add_argument("--keep-going", action="store_true", help="continue after a failed file")
    pr.add_argument("--sleep", type=float, default=5, help="seconds between changesets")
    args = p.parse_args()
    load_env()
    {"login": cmd_login, "run": cmd_run}[args.cmd](args)


if __name__ == "__main__":
    main()
