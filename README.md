# Know your plane

See the inside of the Delta plane you'll be on, seat by seat. Type a flight that's in the air, or pick your plane type if you're about to leave Charleston.

![The live view, showing a 737-900ER parked at Charleston](docs/live.jpg)

## Run it

    python3 live.py

Then open http://127.0.0.1:8790. It needs Python 3 and nothing else: no packages, accounts or keys.

## The hard part: three planes with the same name

Delta flies three layouts of the Boeing 737-900ER. Two of them have 180 seats, so a seat count can't tell them apart, and Delta doesn't publish which plane has which.

130 of the 163 were bought new and share the main layout. The other 33 were bought used, with one of two older layouts, and are being rebuilt to match. Delta said the ones still waiting [would stay on short flights from Atlanta](https://eyeoftheflyer.com/2022/09/27/new-delta-737-900er-seatmaps-features/). So a rebuild leaves a mark in the public flight records: a plane flies only from Atlanta, disappears for weeks, then comes back flying all over the country.

[`pipeline/versions.py`](pipeline/versions.py) reads ten months of flights and applies that rule. Through October 31, 2026:

| Planes | Layout |
|---|---|
| 130 bought new | Main |
| 17 bought used | Main, rebuilt |
| 1 bought used | Probably rebuilt, but only back three days |
| 15 bought used | Older layout |

The yearly government inventories can check this for 21 of the 33, because those went from 173 seats to 180. They agree on all 21. It's still an inference: no public record says "rebuilt."

## Before takeoff

A parked plane sends no signal, so `live.py` checks the area around Charleston every four minutes and remembers which Delta planes landed and haven't left. [`pipeline/backtest.py`](pipeline/backtest.py) replays 1,147 real departures from August to October 2026, given the plane type on the booking:

| Before departure | Only one possible plane | It was the right one | Longest-waiting plane was right (all flights) |
|---|---|---|---|
| 2 hours | 39% | 94% | 50% |
| 1 hour | 68% | 99.7% | 77% |
| 30 minutes | 72% | 99.9% | 80% |

This assumes the plane type doesn't change and every arrival was seen. It also uses scheduled landing times for planes still in the air, so live results could be a little different.

## What it doesn't do

- It has to keep running to know what's parked. After a gap of more than 15 minutes it starts over.
- Delta's own flights only, not regional partners. Seven layouts are drawn: the 737-900ER (three), 737-800, A220-300, A320 and 717.
- Only Charleston is watched before takeoff. Flights in the air can be looked up anywhere the feed can see them.
- The free route list is sometimes out of date. If a route doesn't fit where the plane is heading, the page leaves it out and says so.

## What's here

- `live.py`: the watcher and the web server. `page.html` is the page.
- `pipeline/`: downloads the public data and builds everything in `data/`. Run `fetch.py` first, from inside that folder, then the others.
- `test_live.py`, `test_data.py`: run with `python3 -m unittest`.

## Sources

Seat maps: transcribed from [Delta's aircraft pages](https://www.delta.com/us/en/aircraft/boeing/737-900er), read December 27, 2026. Flights and inventories: [US Bureau of Transportation Statistics](https://www.transtats.bts.gov). Live positions and routes: [adsb.lol](https://www.adsb.lol), under the ODbL. Plane types: [tar1090-db](https://github.com/wiedehopf/tar1090-db). Airports: [OurAirports](https://ourairports.com/data/). Map: [us-atlas](https://github.com/topojson/us-atlas).

A personal project, not affiliated with Delta Air Lines.
