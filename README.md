# DorkNet room converter

Turns rooms saved by later versions of the game (2023 to 2025) into rooms the
2023.03.21 game can open. It is made for the admin page "Import rooms" of
[DorkNet](https://github.com/DorkSquadRR/DorkNet), and also works by itself.

**The code needs a folder with data that is not in this repository**, because
it is made from the game's own files (its message layout, the list of chips,
Unity type layouts, shaders). It can't be downloaded here. The converter looks
for it in `data/` next to the code, or where `CONVERTER_DATA` points. Without it,
the converter doesn't start; the service also names the files that are missing.

    pip install -r requirements.txt
    python convert.py "X:\Some archive\RoomName__123" -o out

- The input is a room folder (with `room.json` or `RoomDetails.json`), a zip of
  one, or a folder full of rooms. It is only read, never changed.
- The result is one zip per room. Import it on the admin page "Import rooms",
  tab "From a zip".
- Next to each zip is a `.txt` that says what was converted and what was lost.
- `--search "<folder>"` looks in other folders for a missing Studio bundle, by
  save number. `--index share_index.json` does the same with a ready file list,
  which is much faster on a network share.
- `--history` also converts the older saves of every sub-room.

## As a service for the admin site

`server.py` does the same over HTTP, so the server can convert rooms by itself:

    docker build -t dorknet-room-converter .
    docker run -d --name room-converter --network <the server's network> -v /srv/room-converter-data:/data:ro dorknet-room-converter

Then set `RoomArchive__ConverterUrl=http://room-converter:8090` for the server.
It has no login, so **never publish its port**: only the server's own Docker
network should reach it. The image holds no game data, that is only in the
mounted folder. The files must be readable for every user. Limits, as environment variables: `PARALLEL` (rooms at once,
1), `TIMEOUT_S` (1200), `MAX_MB` (8000). A big Studio room needs about 2 GB of
memory. The HTTP contract is in `docs/room-archive.md` of the DorkNet repo, and
what is converted and why in its `docs/recroom-room-files.md`.

| File | Does |
|---|---|
| `convert.py` | whole rooms in, zips out |
| `server.py`, `Dockerfile` | the same as a web service |
| `downgrade.py` | the room blob: chips, circuits, prefabs, versions, base scene |
| `worldviews.py`, `world.py`, `dots.py`, `utags.py` | reads the object world of later saves and writes it back as Maker Pen objects |
| `bundle_down.py` | the Studio bundle: Unity 2021 or Unity 6 back to Unity 2020.3 |

Not converted: bundles for Quest (the ones already made for this game are kept), chips and objects the
2023 game never had, and the older "deprecated" circuits V1 chips (kept as they are).

## License

AGPL-3.0, like DorkNet. See `LICENSE`.
