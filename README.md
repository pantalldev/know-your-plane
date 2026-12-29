# Know your plane

For people booking flights. Pick a route and a time, and see which seats have usually flown it, because airlines sell very different cabins under the same plane name.

![Atlanta to Los Angeles: six Delta departures, the cabin each one usually has, and how often](docs/live.jpg)

Delta's 7:00 am from Atlanta to Los Angeles and its 8:15 are both sold as an A321neo. The 7:00 usually has 20 seats in First. The 8:15 had 44 on 30 of 31 days.

It covers 95 airlines, which is every major one that flies to, from or inside the US. How much it knows depends on what the airline publishes:

| | Airlines |
|---|---|
| Seats drawn for some or all planes | 12: Air France, Alaska, ANA, British Airways, Delta, Emirates, KLM, Lufthansa, Ryanair, Singapore, Southwest, United |
| Seats in each cabin, or the total, but no map | 29, including Air Canada, American, Cathay Pacific, Japan Airlines, JetBlue, Korean Air, Qantas, Qatar and Turkish |
| Plane type and number of seats, from government records | The rest, like Avianca, Finnair, TAP, Volaris and WestJet |

## Run it

    python3 live.py

Then open http://127.0.0.1:8790. It needs Python 3 and nothing else: no packages, accounts or keys.

## The cabins

There are 298 layouts, and 145 of them are drawn, 36,128 seats in all. Every seat is typed in from the airline's own seat map in [`pipeline/layouts.py`](pipeline/layouts.py), including the rows with a missing window seat, the two-deck planes and the business cabins where the seats zigzag. For 118 of them, every cabin has to add up to the number the airline publishes or the build stops. British Airways and Emirates don't publish numbers that can be checked this way, so theirs are counted from the map, and the page says so.

For 21 airlines I didn't read the page itself, because many of those sites refuse scripts. Their numbers are what a search of the airline's own site showed. A layout like that is only kept if the government's records show the airline flying that many seats, and `abroad.py` stops the build if one doesn't. Five failed and were left out. The page says when a number came this way.

## The photos

46 photos show the real seats, one for each cabin where I found one that fits. They come from [Wikimedia Commons](https://commons.wikimedia.org), and [`pipeline/photos.py`](pipeline/photos.py) lists which photo goes with which layout. If a photo is from a different plane with the same kind of seat, the page names that plane and says yours may look different. Cabins with no good match have no photo. That includes all of Southwest's, most of ANA's planes inside Japan, and the 31 airlines added last.

## The hard part: planes with the same name

An airline can fly several cabins under one plane name, and most don't say which plane has which. The page only picks one when something settles it:

| Evidence | Works for |
|---|---|
| Ten months of flight records | Delta's three 737-900ERs |
| The government's seat counts by tail number, where the versions have different totals | Delta, American, JetBlue and Allegiant |
| Where the flight goes | ANA, which keeps separate planes for flights inside Japan, and British Airways at Gatwick |

Otherwise it shows every version it could be and says it can't tell. The government's numbers for United don't match the ones United publishes, so they're only used for two groups that can't be anything else. Those, and Delta's six 148-seat A321neos, are listed with the reasons in `ONLY` in [`pipeline/flights.py`](pipeline/flights.py).

Delta's 737-900ER is the interesting one. Two of its three layouts have 180 seats, so a seat count can't tell them apart. 130 of the 163 planes were bought new and share the main layout. The other 33 were bought used, with one of two older layouts, and are being rebuilt to match. Delta said the ones still waiting [would stay on short flights from Atlanta](https://eyeoftheflyer.com/2022/09/27/new-delta-737-900er-seatmaps-features/). So a rebuild leaves a mark in the public flight records: a plane flies only from Atlanta, disappears for weeks, then comes back flying all over the country.

[`pipeline/versions.py`](pipeline/versions.py) reads ten months of flights and applies that rule. Through October 31, 2026:

| Planes | Layout |
|---|---|
| 130 bought new | Main |
| 17 bought used | Main, rebuilt |
| 1 bought used | Probably rebuilt, but only back three days |
| 15 bought used | Older layout |

The yearly government inventories can check this for 21 of the 33, because those went from 173 seats to 180. They agree on all 21. It's still an inference: no public record says "rebuilt."

## Which seats fly this route at this time?

[`pipeline/routes.py`](pipeline/routes.py) reads every flight in the newest month of government records, which cover 12 airlines. Envoy and PSA only fly for American, so theirs count as American. SkyWest and Republic fly for several airlines and the records don't say which, so they're listed under their own names with the airlines that sell their seats. It groups each airline's flights on a route by scheduled departure time and counts which cabin flew each one. The page shows the count, like 23 of 30, and the other cabins that turned up.

To see if last month says anything about next month, I built the same history from September 2026 and checked it against every October flight. This is how often the exact cabin was right, by how steady the departure had been:

| Most common cabin flew | Delta | American | United | Southwest |
|---|---|---|---|---|
| 95% or more | 84% | 81% | 87% | 55% |
| 75 to 95% | 66% | 74% | 68% | 41% |
| 50 to 75% | 49% | 57% | 39% | 38% |
| Under 50% | 34% | 39% | 30% | 36% |
| All of them | 75% | 73% | 56% | 43% |

Overall it was 79% for JetBlue, 71% for Allegiant, 63% for Frontier, 55% for Alaska, 82% for SkyWest and 89% for Republic. For the last two that means the same plane with the same number of seats.

October flights with no September history within an hour are left out: 4% for Delta, 3% for United, 10% for American and 22% for Southwest. Where United's version isn't known, only the plane type is checked. From two months back, an earlier version of this test was about 7 points worse for the first three airlines. Southwest swaps its three planes freely, so its history says little.

## Flights abroad

Those records stop at the border. For routes between the US and another country, [`pipeline/abroad.py`](pipeline/abroad.py) uses the government's monthly T-100 records, which foreign airlines have to file too. They have no departure times and no tail numbers, only flights and seats for each airline, route and plane type.

The seats turn out to be enough. Divide seats by flights and the average usually lands on a layout the airline publishes. United's 767-300s average 167 or 203 seats, and those are its two versions. When a plane has two versions at least 10 seats apart and the average falls between them, it's split as a mix of both. When several versions have the same or nearly the same total, the page doesn't pick one. If none of an airline's layouts fit, the page shows the plane type and the average seats. That settles the exact version on 53% of these flights, in the newest month each route was flown. For the first ten airlines it's 76%.

Some airlines file the wrong plane. Aer Lingus files its A321neos as A330s, Air India files its 777s as 767s, and TAP files its long-range A321neos as A330-900s. The seat counts give them away, and `abroad.py` corrects them.

Taking each route's most common cabin one month and checking it against the next, from January to September 2026:

| | | | |
|---|---|---|---|
| Japan Airlines 96% | ANA 90% | Qantas 83% | KLM 82% |
| Delta 81% | Cathay Pacific 80% | Korean Air 79% | American 78% |
| United 78% | Emirates 76% | Singapore 76% | Alaska 74% |
| JetBlue 72% | Lufthansa 69% | Southwest 67% | Air Canada 66% |
| Air France 59% | British Airways 59% | Virgin Atlantic 56% | |

That test reads versions from seat averages on both sides, so it can't catch a mistake in that step. As a separate check on plane types, before the newer airlines were added, I compared September's records with 377 flights the app saw in the air in late December 2026. The most common plane was right on 65%, and the plane was somewhere in the route's list on 81%.

## If you already have a flight number

A parked plane sends no signal, so the page uses the best of these that it has:

1. **In the air now.** The exact plane.
2. **Seen before.** While `live.py` runs, it looks at every plane in the air every three hours and remembers which one flew each flight for three weeks.
3. **Government records.** [`pipeline/flights.py`](pipeline/flights.py) counts which planes flew each US flight in the newest two weeks of records, which are about two months old.
4. **The route.** If the flight number is new, whatever the airline last flew between those two cities.

The page always says which one it used. To see how good each is, I predicted the flights four US airlines flew from October 18 to 31, 2026, and counted how often the plane type was right. Flights a method had no answer for are left out:

| | Delta | American | United | Southwest |
|---|---|---|---|---|
| One sighting, 4 to 17 days old | 94% | 84% | 66% | 63% |
| Same flight in two-month-old records | 70% | 68% | 49% | 45% |
| Same route in two-month-old records | 67% | 60% | 40% | 46% |

A layout is harder than a type: for Delta, a sighting gives the right layout 90% of the time. I can't test international flights or airlines outside the US this way, because these records don't cover them.

## What it doesn't do

- Routes abroad have no departure times. Between two countries outside the US, it only lists flights it has seen in the air. Leave it running for a day to fill in.
- The newest records are about two months old, and airlines change schedules between seasons.
- The feed comes from volunteers' antennas. It's thin over oceans and in parts of Africa, India and China.
- Some versions are missing where the airline's map couldn't be read or checked. The page says so on those planes.
- Airlines that never fly to the US are missing, except Ryanair's cabins and flights it has seen in the air.
- Regional partners show a plane type and seat count, not a map. The exceptions are Alaska's Embraer 175s.

## What's here

- `live.py`: the web server, the flight number search and the memory of what flew. `page.html` is the page. `python3 live.py --static folder` saves a version that needs no server, with every flight seen so far.
- `pipeline/`: downloads the public data and builds everything in `data/`. Run `fetch.py` first, from inside that folder, then the others.
- `test_live.py`, `test_data.py`: run with `python3 -m unittest`.

## Sources

Seat maps: each airline's own site, read December 27 to 29, 2026, and linked under every cabin. US flights and inventories: [US Bureau of Transportation Statistics](https://www.transtats.bts.gov). Live positions and routes: [adsb.lol](https://www.adsb.lol), under the ODbL. Plane types: [tar1090-db](https://github.com/wiedehopf/tar1090-db).

Photos: each one is credited under the picture and in [`data/photos.json`](data/photos.json), and keeps its own license. They were resized.

A personal project, not affiliated with any airline.
