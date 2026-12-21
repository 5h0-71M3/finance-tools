"""Checks on the Allianz EU reports (Germany, Denmark, France, Sweden, UK Branch of GmbH), run in
pipeui after the "Allianz <country> BDX" set (``finance-tools allianz-intl-bdx setup`` attaches them).

pipeui registers only functions DEFINED in this file, so the number helper is copied inline.
"""
from __future__ import annotations

import pandas as pd

SUBLIMITS = ("System Improvement Sublimit", "Business Interruption Sublimit")
AGGREGATE = "Aggregate Total Limit"


def _num(values: pd.Series) -> pd.Series:
    """Numbers from a column that may hold '$1,234', '(100)' or real numbers. Blank → NaN."""
    if pd.api.types.is_numeric_dtype(values) and not pd.api.types.is_bool_dtype(values):
        return values.astype(float)
    text = values.astype("string").str.strip()
    negative = text.str.startswith("(") & text.str.endswith(")")
    text = text.str.replace(r"[$,%()\s]", "", regex=True)
    out = pd.to_numeric(text, errors="coerce")
    return out.where(~negative.fillna(False), -out)


def allianz_sublimits_within_aggregate_limit(df: pd.DataFrame) -> pd.Series[bool]:
    """The System Improvement and Business Interruption sublimits (from Policy Query) are no more
    than the row's Aggregate Total Limit, compared as sizes (cancellations carry negative limits).

    A $0 transaction passes: NetSuite zeroes its limits while Policy Query gives the policy's
    sublimits (4 Germany endorsements in Oct 2026)."""
    tbp_column = "Total Bound Premium" if "Total Bound Premium" in df.columns else None
    tbp = _num(df[tbp_column]).fillna(0) if tbp_column else pd.Series(1.0, index=df.index)
    aggregate = _num(df[AGGREGATE]).fillna(0).abs() if AGGREGATE in df.columns else pd.Series(0.0, index=df.index)
    ok = pd.Series(True, index=df.index)
    for column in SUBLIMITS:
        if column in df.columns:
            ok &= (_num(df[column]).fillna(0).abs() <= aggregate).fillna(False)
    return (ok | (tbp == 0)).astype(bool)
