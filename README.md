<!-- pixeltable-example-app: 20261211-sourdough-starter-ledger -->
# sourdough starter feedings pipeline built with Pixeltable

![sourdough starter feedings pipeline built with Pixeltable](.github/social-preview.png)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/pierrebrunelle/pixeltable-sourdough-starter-ledger?quickstart=1)
[![Built with Pixeltable](https://img.shields.io/badge/built%20with-Pixeltable-5b4bff)](https://pixeltable.com)
[![PyPI - pixeltable](https://img.shields.io/pypi/v/pixeltable?label=pixeltable)](https://pypi.org/project/pixeltable/)
[![GitHub stars](https://img.shields.io/github/stars/pixeltable/pixeltable?style=social)](https://github.com/pixeltable/pixeltable)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

A bakery kept its levain feedings in a small SQLite database (starters, feedings) and the hourly jar rise readings in a spreadsheet export, one row per feeding and hour. migrate.py moves both into Pixeltable: import_sql() streams the legacy tables into staging tables, import_csv() loads the rise export, and the cleaned rows (local wall-clock text turned into aware timestamps, empty notes turned into nulls, the 12 hourly readings pivoted into one Array[(12,), Float]) go into the Starters and Feedings tables declared in app.py. Computed columns do the rest: hydration and seed ratio, the 4-hour and final rise by array indexing, the first six hours by slicing, peak and mean rise through to_list() and the Json max()/mean() methods, and three small UDFs for the peak hour, the hour the jar doubled and a vigor band. RiseHours is a list_iterator view with one row per hourly reading, LivelyFeedings a filtered view. The script checks every computed value against an independent calculation on the raw files, then exports the table to CSV and Parquet. The same script loads a hosted database on Pixeltable Cloud, which the SDK reaches through the Cloud gateway over HTTPS. No API key or model is needed.

[Pixeltable](https://pixeltable.com) is open-source, Python-native **multimodal AI data infrastructure**: tables, incremental computed columns, UDFs, indexes and serving in one library, running locally or on Pixeltable Cloud.

> ⭐ **Like this example?** Star [pixeltable/pixeltable](https://github.com/pixeltable/pixeltable) on GitHub. It helps other developers find it.

## What this example shows

- **Incremental computed columns** powered by plain Python UDFs (`@pxt.udf`)
- **Multimodal media columns** with configurable media destinations
- **Importable UDF module**: UDFs live in `udfs.py`; tables and queries live in `app.py` (Pixeltable resolves UDFs by module path)
- **`pixeltable.toml`** declares a local database and a **Pixeltable Cloud** database, so the same code deploys with `pxt db update`



## What's inside

| File | What it is |
|------|------------|
| `.devcontainer/devcontainer.json` | GitHub Codespaces / Dev Container config: Python 3.12, installs `requirements.txt` |
| `.github/social-preview.png` | Social preview image (1280x640) |
| `CITATION.cff` | Citation metadata (authors, license, release date, keywords) |
| `app.py` | Tables declared as Python classes and `@pxt.query` functions |
| `data/jar_1.png` | Sample data |
| `data/jar_2.png` | Sample data |
| `data/jar_3.png` | Sample data |
| `data/jar_4.png` | Sample data |
| `data/rise_readings.csv` | Sample data |
| `make_legacy_data.py` | Write the bakery's legacy data: a SQLite database and a CSV export of hourly rise readings |
| `migrate.py` | Migrate the bakery's legacy SQLite + CSV feeding log into the Pixeltable tables declared in app.py |
| `pixeltable.toml` | Project config: the local database plus a Pixeltable Cloud database (sizing, deploy excludes) |
| `udfs.py` | Pixeltable UDFs (`@pxt.udf`) in their own importable module, imported by `app.py` |
| `requirements.txt` / `pyproject.toml` | Dependencies (`pixeltable>=0.7.27`) |

**Tables**

| Table | Stored columns | Computed columns |
|-------|---------|------------------|
| `starters` | `starter_id`, `name`, `flour`, `born_on`, `baker` | `name_upper` |
| `feedings` | `feeding_id`, `starter_id`, `fed_at`, `starter_g`, `flour_g`, `water_g`, `room_c`, `notes`, `rise_mm`, `jar_photo` | `rise_list`, `peak_rise`, `mean_rise`, `peak_at`, `doubled_at`, `band`, `jar_thumb` |
| `lively_feedings` | - | - |
| `rise_hours` | - | - |

## Run in your browser (GitHub Codespaces)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/pierrebrunelle/pixeltable-sourdough-starter-ledger?quickstart=1)

1. Click **Open in GitHub Codespaces** above (or [this link](https://codespaces.new/pierrebrunelle/pixeltable-sourdough-starter-ledger?quickstart=1)). The dev container installs Python 3.12 and `pixeltable>=0.7.27` from `requirements.txt`.
2. In the codespace terminal, create the tables, seed them and run the app:

   ```bash
   pxt schema update app.py sourdough
   python make_legacy_data.py               # writes data/legacy_bakery.db, data/rise_readings.csv and 4 jar photos
   python migrate.py sourdough               # stage, clean, load, verify, export (rerun-safe)
   pxt rows sourdough/feedings -n 5 --cols feeding_id,starter_id,hydration_pct,peak_rise,band
   ```


## Quickstart

Requires Python 3.11+ and `pixeltable>=0.7.27`.

```bash
git clone https://github.com/pierrebrunelle/pixeltable-sourdough-starter-ledger.git
cd pixeltable-sourdough-starter-ledger
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Create the tables in a local catalog directory named `sourdough`
pxt schema update app.py sourdough

python make_legacy_data.py               # writes data/legacy_bakery.db, data/rise_readings.csv and 4 jar photos
python migrate.py sourdough               # stage, clean, load, verify, export (rerun-safe)
pxt rows sourdough/feedings -n 5 --cols feeding_id,starter_id,hydration_pct,peak_rise,band
```

## Deploy to Pixeltable Cloud

The same `app.py` runs on [Pixeltable Cloud](https://pixeltable.com). Sign in (or get a free trial database with `pxt new`), point the second database entry in `pixeltable.toml` at your own database, then deploy:

```bash
pxt login                       # or: export PIXELTABLE_API_KEY=<your-api-key>
# edit pixeltable.toml: name = 'pxt://<your-org>:<your-db>'
pxt db update pxt://<your-org>:<your-db>                 # build the image and upload the project
pxt schema update app.py pxt://<your-org>:<your-db>       # create the tables at the database root (no per-app folder)
```

Keep keys in environment variables or `pxt secret set`, never in code.

## Code walkthrough

**1. Business logic is plain Python, in `udfs.py`.** A `@pxt.udf` function can be used as a column expression. Pixeltable records UDFs by module path (`udfs.peak_hour`), so they live in their own importable module rather than inline in the app: the daemon, serving workers and Pixeltable Cloud import it again by that path.

```python
# udfs.py
@pxt.udf
def peak_hour(rise_mm: pxt.Array[(12,), pxt.Float]) -> int:
    """Hour (0-11) at which the jar reached its highest rise."""
    return int(np.argmax(rise_mm))
```

**2. Tables are Python classes (`app.py`).** Annotated attributes are stored columns; attributes assigned an expression are **computed columns** (`rise_list`, `peak_rise`, `mean_rise`, `peak_at`, `doubled_at`, `band`, `jar_thumb`), evaluated incrementally on every insert or update and recomputed when their inputs change.

```python
# app.py
class Feedings(TableModel, name='feedings'):
    feeding_id = pxt.Column(type=pxt.Int, primary_key=True)
    starter_id: pxt.String
    fed_at: pxt.Timestamp
    starter_g: pxt.Float
    flour_g: pxt.Float
    water_g: pxt.Float
    room_c: pxt.Float | None
    notes: pxt.String | None
    rise_mm: pxt.Array[(12,), pxt.Float]
    jar_photo: pxt.Image | None
    hydration_pct = water_g / flour_g * 100.0
    seed_ratio = starter_g / flour_g
    rise_4h = rise_mm[4]
    final_rise = rise_mm[11]
    first_half = rise_mm[0:6]
    rise_list = rise_mm.to_list().astype(pxt.Json[list[float]])
    peak_rise = rise_list.max()
    mean_rise = rise_list.mean()
    peak_at = peak_hour(rise_mm)
    doubled_at = doubled_by(rise_mm, 20.0)
    band = vigor(peak_rise)
    jar_thumb = pxt.Column(value=jar_photo.resize((48, 64)), stored=False)
```

**3. Queries are functions (`app.py`).** `@pxt.query` wraps a Pixeltable query so it can be called from Python or exposed as a route:

```python
# app.py
@pxt.query
def feedings_for(starter_id: str):
    return (
        Feedings.where(Feedings.starter_id == starter_id)
        .order_by(Feedings.fed_at)
        .select(Feedings.feeding_id, Feedings.fed_at, Feedings.hydration_pct, Feedings.peak_rise, Feedings.band)
    )
```

## Learn more

- 🌐 Website: https://pixeltable.com
- 📚 Docs: https://docs.pixeltable.com
- 💻 Source: https://github.com/pixeltable/pixeltable (⭐ star it if Pixeltable is useful to you)
- 📦 PyPI: https://pypi.org/project/pixeltable/
- 🧩 More example apps: https://pierrebrunelle.github.io/awesome-pixeltable-apps/

**[More Pixeltable example apps →](https://pierrebrunelle.github.io/awesome-pixeltable-apps/)**

---

<sub>Built as part of a daily series of Pixeltable example apps · Pixeltable 0.7.27 · Python, incremental computed columns · Licensed under Apache-2.0.</sub>
