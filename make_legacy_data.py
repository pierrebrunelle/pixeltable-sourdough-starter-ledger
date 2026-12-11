"""Write the bakery's legacy data: a SQLite database and a CSV export of hourly rise readings.

This stands in for the stack being migrated: a small SQLite file kept by the bakery's old Flask app
(`starters`, `feedings`) and a spreadsheet export of the jar rise readings (one row per feeding and hour).
It also draws a few small jar photos. Everything is deterministic.

    python make_legacy_data.py
"""

import csv
import math
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import PIL.Image
import PIL.ImageDraw

DATA = Path(__file__).parent / 'data'
STARTERS = [
    ('levain-rye', 'Old Rye', 'whole rye', '2019-03-02', 'Ines'),
    ('levain-white', 'Bianca', 'bread flour', '2021-07-15', 'Tomas'),
    ('levain-spelt', 'Speltacus', 'whole spelt', '2023-01-09', None),
    ('levain-einkorn', 'Ein', 'einkorn', '2024-11-30', 'Ines'),
]
# (peak height in mm, hour of peak) per starter: rye peaks early and high, einkorn is sluggish
PROFILE = {'levain-rye': (42.0, 5), 'levain-white': (35.0, 7), 'levain-spelt': (30.0, 6), 'levain-einkorn': (16.0, 10)}


def rise_curve(starter_id: str, room_c: float, rng: random.Random) -> list[float]:
    peak, hour = PROFILE[starter_id]
    hour = max(2, min(11, round(hour - (room_c - 24.0) / 2)))  # warmer room -> earlier peak
    out = []
    for h in range(12):
        if h <= hour:
            v = peak * (math.sin(math.pi / 2 * h / hour) ** 1.6)
        else:
            v = peak * (1 - 0.06 * (h - hour))  # collapse after the peak
        out.append(round(max(0.0, v + rng.uniform(-0.8, 0.8)), 1))
    out[0] = 0.0
    return out


def jar_photo(path: Path, fill_frac: float) -> None:
    img = PIL.Image.new('RGB', (96, 128), (238, 232, 220))
    d = PIL.ImageDraw.Draw(img)
    d.rectangle((18, 20, 78, 120), outline=(90, 90, 90), width=3)
    top = int(118 - 96 * fill_frac)
    d.rectangle((21, top, 75, 117), fill=(222, 205, 160))
    for i in range(14):
        x, y = 24 + (i * 7) % 48, top + 4 + (i * 11) % max(6, 116 - top)
        d.ellipse((x, y, x + 3, y + 3), fill=(180, 160, 120))
    img.save(path)


def main() -> None:
    DATA.mkdir(exist_ok=True)
    rng = random.Random(1211)
    db = DATA / 'legacy_bakery.db'
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)
    con.execute('CREATE TABLE starters (id TEXT PRIMARY KEY, name TEXT, flour TEXT, born_on TEXT, baker TEXT)')
    con.execute(
        'CREATE TABLE feedings (id INTEGER PRIMARY KEY, starter_id TEXT REFERENCES starters(id), fed_at TEXT,'
        ' starter_g REAL, flour_g REAL, water_g REAL, room_c REAL, notes TEXT)'
    )
    con.executemany('INSERT INTO starters VALUES (?,?,?,?,?)', STARTERS)
    t0 = datetime(2026, 11, 1, 7, 30)
    rise_rows = []
    fid = 1
    for day in range(10):
        for sid, *_ in STARTERS:
            room = round(21.0 + 4.0 * rng.random(), 1)
            flour = rng.choice([50.0, 100.0, 100.0, 150.0])
            water = round(flour * rng.choice([0.8, 1.0, 1.0, 1.2]), 1)
            starter = round(flour * rng.choice([0.2, 0.5, 1.0]), 1)
            # the old app stored local wall-clock time as text, sometimes without seconds
            fed_at = (t0 + timedelta(days=day, minutes=rng.randint(0, 90))).strftime(
                '%Y-%m-%d %H:%M' if fid % 3 else '%Y-%m-%d %H:%M:%S'
            )
            note = rng.choice([None, '', 'smelled of acetone', 'lots of bubbles', 'hooch on top', 'fed late'])
            room_val = None if fid % 17 == 0 else room  # thermometer missing some days
            con.execute(
                'INSERT INTO feedings VALUES (?,?,?,?,?,?,?,?)',
                (fid, sid, fed_at, starter, flour, water, room_val, note),
            )
            for h, mm in enumerate(rise_curve(sid, room, rng)):
                rise_rows.append({'feeding_id': fid, 'hour': h, 'rise_mm': mm})
            fid += 1
    con.commit()
    con.close()
    rng.shuffle(rise_rows)  # the spreadsheet export is not sorted
    with open(DATA / 'rise_readings.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['feeding_id', 'hour', 'rise_mm'])
        w.writeheader()
        w.writerows(rise_rows)
    for i, frac in enumerate([0.25, 0.5, 0.75, 0.95]):
        jar_photo(DATA / f'jar_{i + 1}.png', frac)
    print(f'wrote {db.name} ({fid - 1} feedings), rise_readings.csv ({len(rise_rows)} rows), 4 jar photos')


if __name__ == '__main__':
    main()
