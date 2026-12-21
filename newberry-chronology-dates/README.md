# Newberry chronology dates fix

Fix `start_date` / `end_date` on Newberry county chronology relations, using the dates of their members.
Issue: https://github.com/OpenHistoricalMap/issues/issues/1488

## 1. Generate files

```
python3 fix_dates.py
```

Downloads live data from Overpass and writes `out/<state>.osm`, `out/changes.csv`, `out/skipped.csv`, `out/report.md`.

## 2. Login (once)

Register an OAuth2 app at https://www.openhistoricalmap.org/oauth2/applications/new
(redirect URI `urn:ietf:wg:oauth:2.0:oob`, scopes "Read user preferences" and "Modify the map").

Put the credentials in `.env` (not committed):

```
OHM_CLIENT_ID=...
OHM_CLIENT_SECRET=...
OHM_TOKEN=...   # written by `upload.py login`
```

Then, if you have no `OHM_TOKEN`:

```
python3 upload.py login
```

You can also pass them as args: `python3 upload.py login --client-id <ID> --client-secret <SECRET>`.

## 3. Upload

```
python3 upload.py run                    # dry run
python3 upload.py run --only ct --apply  # one state
python3 upload.py run --all --apply      # all states
```

One changeset per state. Uploaded states are saved in `out/uploaded.csv` and skipped on rerun.
If an upload fails with 409, run `fix_dates.py` again and retry.
