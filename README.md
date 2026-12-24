# AMIUGO AI

Local warehouse pilot for counting visible sacks between a warehouse and a truck.

The site computer owns the count. The dashboard, CSV export and Tamil/English assistant all read the same ledger. A detection is only an observation. A confirmed load or unload requires a stable zone crossing.

## What this pilot includes

- Illustrative dispatch `D-104`: 492 loaded, 2 returned, 490 net against 500 expected, 3 pending reviews
- Crossing engine with load, unload, turnback, stationary and tracking-gap rules
- Isolated recorded-footage replay for MP4/AVI/MOV files
- Visual setup on recorded footage: draw the object, set the counting gate, test, and save
- Crossing recovery for fast gate jumps and slow transits, with track continuity for larger frame-to-frame movement
- Role checks for viewer, operator, supervisor and admin
- Read-only assistant answers in English and Tamil for bag counts, motion deductions, and analytics
- Camera health, dispatch open/close, and lane overlap checks
- Admin RTSP registration that never returns the stream password

The fixture detector used for replay is only for the synthetic development clip. Reference matching from a drawn box is appearance matching for setup and test counts. Neither path is a site-validated bag model, a person detector, or a trained sack model. No accuracy result is claimed.

## Count a video, live cameras, and history

The dashboard also has three counting views. They stay separate from the dispatch ledger.

- **Count a video.** Upload MP4, AVI, or MOV, draw a counting line with two clicks, flip the arrow or count both directions, then start a job. A finished job shows the bag count, an annotated video, CSV and JSON reports, and a snapshot of each counted bag.
- **Live cameras.** Add an `rtsp://`, `rtsps://`, `http://`, or `https://` camera. The stream password is never returned. Draw the counting line on the live picture and save it. Each crossing is stored with time, confidence, and a snapshot.
- **History.** Reopen earlier video jobs.

When the checksum-verified bag detector is present, counting uses that model. The synthetic bay clip is not recognised by that model, so that clip is counted with the fixture detector and the job records which detector ran.

```bash
python scripts/fetch_bag_model.py
```

The detector weights are published under AGPL-3.0 and are stored in `data/`, which is not committed. This pilot does not claim the publisher's accuracy figures. A camera opens only when this computer's video libraries can read that stream.

## Run locally

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/make_fixture.py
python scripts/fetch_bag_model.py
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

Ask the assistant "Show the motion deductions for D-104" to see returned bags deducted from the load, pending movements held out of the count, and the crossing rule. Replay analytics also report observations, tracks, and turnbacks that were not counted.

## Counting setup

Operators can open a recording, draw a box around a sack, place the warehouse and truck lines, reverse direction if needed, test the count, and save the configuration. Test counts stay isolated from `D-104`. Saved settings are reused by later isolated replays. A drawn reference can start matching on similar footage. It does not replace site training or validation.
