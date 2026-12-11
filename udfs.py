"""UDFs for the sourdough starter ledger: steps that have no expression form."""

import numpy as np

import pixeltable as pxt

VIGOR_BANDS = ((30.0, 'lively'), (20.0, 'steady'), (0.0, 'sluggish'))


@pxt.udf
def peak_hour(rise_mm: pxt.Array[(12,), pxt.Float]) -> int:
    """Hour (0-11) at which the jar reached its highest rise."""
    return int(np.argmax(rise_mm))


@pxt.udf
def doubled_by(rise_mm: pxt.Array[(12,), pxt.Float], start_mm: float) -> int | None:
    """First hour at which the rise reached the starting height (the jar doubled), or None if it never did."""
    hits = np.nonzero(rise_mm >= start_mm)[0]
    return int(hits[0]) if len(hits) else None


@pxt.udf
def vigor(peak_mm: float | None) -> str:
    """Band a feeding by its peak rise."""
    if peak_mm is None:
        return 'unknown'
    for floor, label in VIGOR_BANDS:
        if peak_mm >= floor:
            return label
    return 'sluggish'
