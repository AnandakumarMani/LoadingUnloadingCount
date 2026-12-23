# AMIUGO AI

Local warehouse pilot for counting visible sacks between a warehouse and a truck.

The site computer owns the count. The dashboard, CSV export and Tamil/English assistant all read the same ledger. A detection is only an observation. A confirmed load or unload requires a stable zone crossing.

## What this pilot includes

- Illustrative dispatch `D-104`: 492 loaded, 2 returned, 490 net against 500 expected, 3 pending reviews
- Crossing engine with load, unload, turnback, stationary and tracking-gap rules
- Isolated recorded-footage replay for MP4/AVI/MOV files
- Role checks for viewer, operator, supervisor and admin
- Read-only assistant answers in English and Tamil
- Camera health, dispatch open/close, and lane overlap checks
- Admin RTSP registration that never returns the stream password
- Event filters, evidence status, coverage history, direction correction, and manual replay comparison
- Supervisor audit trail for reviews, exports, and camera changes
- Cursor pagination, reason/camera/shift filters, operator flags, and keep-unresolved review
- Close decisions, documented variance, supervisor sign-off, and agent Open report links
- Clip expiry that keeps metadata and marks evidence unavailable
- Isolated reanalysis, supervisor promotion, and report snapshots
- Zone versions, processing stop/resume, session revoke, and separate manual tallies

The fixture detector used for replay is only for the synthetic development clip. It is not a site-validated bag model. No accuracy result is claimed.

## Run locally

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/make_fixture.py
uvicorn amiugo.app:app --reload --host 127.0.0.1 --port 8080
```

A ready synthetic clip is also stored at `fixtures/synthetic-bay.mp4`. Replaying it should produce 5 loads, 1 unload and 0 pending events. The turnback in that clip must not count.

Open [http://127.0.0.1:8080](http://127.0.0.1:8080).

Development sign-in accounts use the same password as the username:

- `viewer`
- `operator`
- `supervisor`
- `admin`

## Tests

```bash
pytest
```

## Handbook example

A truck with an order for 500 bags receives 492 bags and returns two. Confirmed net is 490. The provisional difference is 10. Three disputed movements remain outside the total.
