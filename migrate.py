"""Migrate the bakery's legacy SQLite + CSV feeding log into the Pixeltable tables declared in app.py.

The same script loads a local catalog directory or a hosted one on Pixeltable Cloud (`pxt://<your-org>:<your-db>/dir`): the SDK
reaches a hosted database through the Cloud gateway over HTTPS, so nothing else changes.

    python make_legacy_data.py
    pxt schema update app.py sourdough
    python migrate.py sourdough                    # or: python migrate.py 'pxt://<your-org>:<your-db>/sourdough'

Steps: import_sql() streams the legacy tables into staging tables, import_csv() loads the rise-reading export,
then the rows are cleaned (local wall-clock text -> aware timestamps, '' -> null, 12 hourly readings -> one array)
and inserted into Starters and Feedings, whose computed columns and views do the rest. The script then checks the
computed values against an independent calculation on the raw files and exports the result to CSV and Parquet.
"""

import csv
import sys
import time
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import sqlalchemy as sql
from app import Feedings, LivelyFeedings, RiseHours, Starters, TableModel, feedings_for, hours_above

import pixeltable as pxt

DATA = Path(__file__).parent / 'data'
OUT = DATA / 'out'
BAKERY_TZ = ZoneInfo('America/Los_Angeles')  # the old app wrote local wall-clock time without a zone


def step(msg: str, t0: float) -> float:
    now = time.perf_counter()
    print(f'[{now - t0:6.2f}s] {msg}', flush=True)
    return now


def parse_local(text: str) -> datetime:
    fmt = '%Y-%m-%d %H:%M:%S' if text.count(':') == 2 else '%Y-%m-%d %H:%M'
    return datetime.strptime(text, fmt).replace(tzinfo=BAKERY_TZ)


def main(target: str) -> None:
    t0 = time.perf_counter()
    TableModel.bind_all(target)
    engine = sql.create_engine(f'sqlite:///{DATA / "legacy_bakery.db"}')
    meta = sql.MetaData()
    legacy_starters = sql.Table('starters', meta, autoload_with=engine)
    legacy_feedings = sql.Table('feedings', meta, autoload_with=engine)

    # 1. Stage the legacy tables as they are (import_sql streams them in batches).
    # import_sql() has no skip-existing mode, so a rerun reuses the staged table instead of importing again.
    staging_f = pxt.get_table(f'{target}/legacy_feedings', if_not_exists='ignore')
    if staging_f is None:
        staging_f = pxt.io.import_sql(sql.select(legacy_feedings), engine, f'{target}/legacy_feedings', primary_key='id')
    staging_r = pxt.get_table(f'{target}/legacy_rise', if_not_exists='ignore')
    if staging_r is None:
        staging_r = pxt.io.import_csv(f'{target}/legacy_rise', str(DATA / 'rise_readings.csv'))
    step(f'staged {staging_f.count()} legacy feedings, {staging_r.count()} rise readings', t0)

    # 2. Starters: born_on is TEXT in SQLite and a Date here, so convert while reading.
    s_rows = [
        {
            'starter_id': r.id,
            'name': r.name,
            'flour': r.flour,
            'born_on': date.fromisoformat(r.born_on),
            'baker': r.baker,
        }
        for r in engine.connect().execute(sql.select(legacy_starters))
    ]
    st = Starters.insert(s_rows, if_exists='ignore')
    step(f'starters: inserted {st.row_count_stats.inserted_rows}, skipped {st.row_count_stats.skipped_rows}', t0)

    # 3. Feedings: pivot the long rise export into one 12-reading array per feeding.
    rise: dict[int, list[float]] = defaultdict(lambda: [0.0] * 12)
    for r in staging_r.select(staging_r.feeding_id, staging_r.hour, staging_r.rise_mm).collect():
        rise[r['feeding_id']][r['hour']] = float(r['rise_mm'])
    photos = {i + 1: str(DATA / f'jar_{i + 1}.png') for i in range(4)}
    f_rows = []
    for r in staging_f.order_by(staging_f.id).collect():
        f_rows.append(
            {
                'feeding_id': r['id'],
                'starter_id': r['starter_id'],
                'fed_at': parse_local(r['fed_at']),
                'starter_g': r['starter_g'],
                'flour_g': r['flour_g'],
                'water_g': r['water_g'],
                'room_c': r['room_c'],
                'notes': r['notes'] or None,
                'rise_mm': np.array(rise[r['id']], dtype=np.float32),
                'jar_photo': photos.get(r['id']),
            }
        )
    st = Feedings.insert(f_rows, if_exists='ignore')
    step(f'feedings: inserted {st.row_count_stats.inserted_rows}, skipped {st.row_count_stats.skipped_rows}', t0)

    # 4. Check the computed columns against the raw files.
    raw = {int(k): v for k, v in rise.items()}
    got = Feedings.select(
        Feedings.feeding_id, Feedings.rise_mm, Feedings.peak_rise, Feedings.mean_rise, Feedings.peak_at,
        Feedings.final_rise, Feedings.rise_4h, Feedings.first_half, Feedings.hydration_pct, Feedings.water_g,
        Feedings.flour_g,
    ).collect()
    bad = 0
    for g in got:
        exp = np.array(raw[g['feeding_id']], dtype=np.float32)
        ok = (
            np.allclose(g['rise_mm'], exp)
            and abs(g['peak_rise'] - float(exp.max())) < 1e-4
            and abs(g['mean_rise'] - float(exp.mean())) < 1e-4
            and g['peak_at'] == int(exp.argmax())
            and abs(g['final_rise'] - float(exp[11])) < 1e-4
            and abs(g['rise_4h'] - float(exp[4])) < 1e-4
            and np.allclose(g['first_half'], exp[:6])
            and abs(g['hydration_pct'] - g['water_g'] / g['flour_g'] * 100) < 1e-6
        )
        bad += not ok
    step(f'verified {len(got)} feedings against the raw files: {bad} mismatches', t0)

    # 5. Report: per-starter summary, views, queries.
    summary = (
        Feedings.group_by(Feedings.starter_id)
        .order_by(Feedings.starter_id)
        .select(
            Feedings.starter_id,
            n=pxt.functions.count(Feedings.feeding_id),
            peak=pxt.functions.max(Feedings.peak_rise),
            avg_hydration=pxt.functions.mean(Feedings.hydration_pct),
        )
        .collect()
    )
    print(summary.to_pandas().to_string(index=False))
    print('lively feedings:', LivelyFeedings.count(), '| rise-hour rows:', RiseHours.count())
    bands = Feedings.group_by(Feedings.band).select(Feedings.band, n=pxt.functions.count(Feedings.feeding_id)).collect()
    print('bands:', {r['band']: r['n'] for r in bands})
    print('rye feedings (first 3):', list(pxt.eval_udf(feedings_for, 'levain-rye'))[:3])
    print('feeding 1, hours at >= 30 mm:', [r['pos'] for r in pxt.eval_udf(hours_above, 1, 30.0)])
    print('photos:', Feedings.where(Feedings.jar_photo != None).count())

    # 6. Export what the next stack (or a notebook) reads.
    if target.split(':', 1)[0] != 'pxt':  # local catalog directory
        OUT.mkdir(parents=True, exist_ok=True)
        q = Feedings.select(
            Feedings.feeding_id, Feedings.starter_id, Feedings.fed_at, Feedings.hydration_pct, Feedings.rise_mm,
            Feedings.peak_rise, Feedings.band,
        )
        pxt.io.export_csv(q, OUT / 'feedings.csv')
        pxt.io.export_parquet(q, OUT / 'feedings_parquet', if_exists='replace')
        step(f'exported {OUT.name}/feedings.csv and {OUT.name}/feedings_parquet', t0)
    step('done', t0)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'sourdough')
