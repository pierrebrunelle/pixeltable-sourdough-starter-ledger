"""Sourdough starter ledger: a bakery's feeding log, migrated from SQLite + CSV into Pixeltable.

`Starters` holds each jar of levain. `Feedings` holds one row per feeding: the weights, the room temperature, an
optional jar photo and the 12 hourly rise readings as one `Array[(12,), Float]`. Hydration, the 4-hour rise, the
final rise, the peak and the mean are expressions on the array; the peak hour, the doubling hour and a vigor band are
small UDFs. `RiseHours` is an iterator view with one row per hourly reading, and `LivelyFeedings` a filtered view.

    pxt schema update app.py sourdough
    python migrate.py sourdough
"""

# ruff: noqa: F821
import pixeltable as pxt
import pixeltable.functions as pxtf
from pixeltable.functions.json import list_iterator
from udfs import doubled_by, peak_hour, vigor

TableModel = pxt.model_base()


class Starters(TableModel, name='starters'):
    starter_id = pxt.Column(type=pxt.String, primary_key=True)
    name: pxt.String
    flour: pxt.String
    born_on: pxt.Date
    baker: pxt.String | None
    name_upper = pxtf.string.upper(name)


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


class LivelyFeedings(TableModel, name='lively_feedings', base=Feedings.where(Feedings.peak_rise >= 30.0)):
    rise_per_hour = peak_rise / (peak_at + 1)


class RiseHours(TableModel, name='rise_hours', base=Feedings, iterator=list_iterator(reading=Feedings.rise_list)):
    hour = pos


@pxt.query
def feedings_for(starter_id: str):
    return (
        Feedings.where(Feedings.starter_id == starter_id)
        .order_by(Feedings.fed_at)
        .select(Feedings.feeding_id, Feedings.fed_at, Feedings.hydration_pct, Feedings.peak_rise, Feedings.band)
    )


@pxt.query
def hours_above(feeding_id: int, mm: float):
    return (
        RiseHours.where((RiseHours.feeding_id == feeding_id) & (RiseHours.reading >= mm))
        .order_by(RiseHours.pos)
        .select(RiseHours.pos, RiseHours.reading)
    )
