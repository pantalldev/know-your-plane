# Know your plane

See the inside of the plane you'll be on, seat by seat, anywhere in the world. Type a flight in the air, tap a plane on the map, or pick your airport if you haven't left yet.

![An Emirates A380 on its way from Los Angeles to Dubai, with a photo of its business seats](docs/live.jpg)

It finds flights on any airline. Cabins are drawn for nine: Delta, United, Southwest, British Airways, Ryanair, Lufthansa, Emirates, Singapore Airlines and ANA. American gets seat counts only, because I couldn't find a seat map on its site to check against.

## Run it

    python3 live.py

Then open http://127.0.0.1:8790. It needs Python 3 and nothing else: no packages, accounts or keys.

## The cabins

There are 120 layouts, 29,786 seats in all. Every seat is typed in from the airline's own seat map in [`pipeline/layouts.py`](pipeline/layouts.py), including the rows with a missing window seat, the two-deck planes and the business cabins where the seats zigzag. For 94 of them, every cabin has to add up to the number the airline publishes or the build stops. British Airways and Emirates don't publish numbers that can be checked this way, so theirs are counted from the map, and the page says so.

## The photos

46 photos show the real seats, one for each cabin where I found one that fits. They come from [Wikimedia Commons](https://commons.wikimedia.org), and [`pipeline/photos.py`](pipeline/photos.py) lists which photo goes with which layout. If a photo is from a different plane with the same kind of seat, the page names that plane and says yours may look different. Cabins with no good match have no photo. That's 19 of the 120 drawn layouts, including all of Southwest's and most of ANA's planes inside Japan.

## The hard part: planes with the same name

An airline can fly several cabins under one plane name, and most don't say which plane has which. The page only picks one when something settles it:

| Evidence | Works for |
|---|---|
| Ten months of flight records | Delta's three 737-900ERs |
| The government's seat counts by tail number, where the versions have different totals | Delta and American |
| Where the flight goes | ANA, which keeps separate planes for flights inside Japan, and British Airways at Gatwick |

Otherwise it shows every version it could be and says it can't tell. The government's list isn't used for United, because its numbers don't match the ones United publishes.

Delta's 737-900ER is the interesting one. Two of its three layouts have 180 seats, so a seat count can't tell them apart. 130 of the 163 planes were bought new and share the main layout. The other 33 were bought used, with one of two older layouts, and are being rebuilt to match. Delta said the ones still waiting [would stay on short flights from Atlanta](https://eyeoftheflyer.com/2022/09/27/new-delta-737-900er-seatmaps-features/). So a rebuild leaves a mark in the public flight records: a plane flies only from Atlanta, disappears for weeks, then comes back flying all over the country.

[`pipeline/versions.py`](pipeline/versions.py) reads ten months of flights and applies that rule. Through October 31, 2026:

| Planes | Layout |
|---|---|
| 130 bought new | Main |
| 17 bought used | Main, rebuilt |
| 1 bought used | Probably rebuilt, but only back three days |
| 15 bought used | Older layout |

The yearly government inventories can check this for 21 of the 33, because those went from 173 seats to 180. They agree on all 21. It's still an inference: no public record says "rebuilt."

## Finding a flight

- **Ticket numbers aren't radio codes.** BA283 might be flying as BAW7D. When a number isn't on the feed, `live.py` looks for the airline's planes flying the same trip under another code and offers those.
- **500 lookups a day, about ten a minute.** One request per plane type covers the whole world, so the map fills in over about five minutes and refreshes once an hour. That leaves room for searches.
- **Stale routes.** The free route list is sometimes out of date. If a route doesn't fit where the plane is heading, the page leaves it out and says so.

## Before takeoff

A parked plane sends no signal. Pick an airport and `live.py` checks the area every four minutes, remembering which planes landed and haven't left. [`pipeline/backtest.py`](pipeline/backtest.py) replays 1,147 real Delta departures from Charleston, August to October 2026, given the plane type on the booking:

| Before departure | Only one possible plane | It was the right one | Longest-waiting plane was right (all flights) |
|---|---|---|---|
| 2 hours | 39% | 94% | 50% |
| 1 hour | 68% | 99.7% | 77% |
| 30 minutes | 72% | 99.9% | 80% |

This assumes the plane type doesn't change and every arrival was seen. It's only been tested at Charleston. A big hub has many more planes waiting, so expect a list there, not an answer.

## What it doesn't do

- It has to keep running to know what's parked. It watches one airport at a time, and after a gap of more than 15 minutes it starts over.
- The feed comes from volunteers' antennas. It's thin over oceans and in parts of Africa, India and China.
- Some versions are missing where the airline's map couldn't be read or checked. The page says so on those planes.
- Regional partners aren't drawn.

## What's here

- `live.py`: the watcher and the web server. `page.html` is the page. `python3 live.py --snapshot out.html` saves the world as last seen and the photos so that they need no server.
- `pipeline/`: downloads the public data and builds everything in `data/`. Run `fetch.py` first, from inside that folder, then the others.
- `test_live.py`, `test_data.py`: run with `python3 -m unittest`.

## Sources

Seat maps: each airline's own site, read December 27 and 28, 2026, and linked under every cabin. US flights and inventories: [US Bureau of Transportation Statistics](https://www.transtats.bts.gov). Live positions and routes: [adsb.lol](https://www.adsb.lol), under the ODbL. Plane types: [tar1090-db](https://github.com/wiedehopf/tar1090-db). Airports: [OurAirports](https://ourairports.com/data/). The world map is a dot for each of its 49,376 airfields. US map: [us-atlas](https://github.com/topojson/us-atlas).

Photos: each one is credited under the picture and in [`data/photos.json`](data/photos.json), and keeps its own license. They were resized.

A personal project, not affiliated with any airline.
