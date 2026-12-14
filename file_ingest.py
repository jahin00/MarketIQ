"""Robust new-file detection for MarketIQ.

Accepts the files a user actually gets from BTRC / operator reports:
CSV or Excel, title rows above the header, renamed columns
("GP", "Robi", "Banglalink", "Teletalk", "Total"), dates as
"Dec 2021" / "December 2021" / "2021-12" / "31/12/2021" / Excel dates,
and numbers with commas, spaces or % signs. Returns a normalised
frame plus a human-readable detection report; never guesses silently.
"""
import io
import re

import numpy as np
import pandas as pd

ALIASES = {
    "period": ["period", "month", "date", "as of", "as_of", "time", "quarter"],
    "grameenphone_mn": ["grameenphone_mn", "grameenphone", "gp", "gp_mn",
                        "grameenphone subscribers", "gp subscribers"],
    "robi_axiata_mn": ["robi_axiata_mn", "robi", "robi axiata", "robi_mn",
                       "robi subscribers", "robi axiata subscribers"],
    "banglalink_mn": ["banglalink_mn", "banglalink", "bl", "bl_mn",
                      "banglalink subscribers"],
    "teletalk_mn": ["teletalk_mn", "teletalk", "tt", "teletalk subscribers"],
    "total_mn": ["total_mn", "total", "market total", "total subscribers",
                 "grand total", "all operators"],
    "source": ["source", "sources", "reference", "note", "notes"],
}
REQUIRED = ["period", "grameenphone_mn", "robi_axiata_mn", "banglalink_mn"]


def _norm_header(h):
    return re.sub(r"[^a-z0-9]+", " ", str(h).strip().lower()).strip()


def _map_columns(df):
    lookup = {}
    for canon, names in ALIASES.items():
        for n in names:
            lookup[_norm_header(n)] = canon
    mapping, used = {}, set()
    for col in df.columns:
        canon = lookup.get(_norm_header(col))
        if canon and canon not in used:
            mapping[col] = canon
            used.add(canon)
    return mapping


def _read_raw(data, filename):
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(data), header=None, dtype=object)
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(data), header=None, dtype=object,
                               encoding=enc, sep=None, engine="python")
        except Exception:
            continue
    raise ValueError("Could not read the file as CSV or Excel.")


def _find_header_row(raw):
    """First row that maps to at least period + two operators."""
    for i in range(min(len(raw), 15)):
        probe = pd.DataFrame([raw.iloc[i].tolist()],
                             columns=[str(c) for c in raw.iloc[i].tolist()])
        mapped = set(_map_columns(probe).values())
        if "period" in mapped and len(mapped & set(REQUIRED)) >= 3:
            return i
    return None


def _clean_number(v):
    if pd.isna(v):
        return np.nan
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v)
    s = str(v).strip().replace(",", "").replace("%", "").replace("\u00a0", "")
    s = re.sub(r"(?i)\b(mn|million|crore|lakh)\b", "", s).strip()
    if s in ("", "-", "—", "n/a", "na", "null"):
        return np.nan
    try:
        return float(s)
    except ValueError:
        return np.nan


def _parse_period(v):
    if pd.isna(v):
        return pd.NaT
    if isinstance(v, (pd.Timestamp,)):
        return v
    s = str(v).strip()
    for fmt in ("%b %Y", "%B %Y", "%b-%y", "%B-%y", "%Y-%m", "%Y/%m",
                "%d/%m/%Y", "%d-%m-%Y", "%m/%Y", "%Y"):
        try:
            return pd.to_datetime(s, format=fmt)
        except Exception:
            pass
    return pd.to_datetime(s, errors="coerce", dayfirst=True)


def detect_subscribers_file(data, filename="upload.csv"):
    """Return (normalised_df, report_dict). Raises ValueError with a
    clear message when the file cannot be recognised."""
    raw = _read_raw(data, filename)
    header_row = _find_header_row(raw)
    if header_row is None:
        raise ValueError(
            "No recognisable header row found in the first 15 rows. "
            "Expected columns like: period/month, Grameenphone (or GP), "
            "Robi, Banglalink, Teletalk, Total. "
            f"First row seen: {list(raw.iloc[0].astype(str))[:8]}")
    df = raw.iloc[header_row + 1:].copy()
    df.columns = [str(c) for c in raw.iloc[header_row].tolist()]
    mapping = _map_columns(df)
    df = df.rename(columns=mapping)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(
            f"Missing required column(s): {', '.join(missing)}. "
            f"Columns detected: {sorted(mapping.values())}. "
            "Rename the operator columns to GP / Robi / Banglalink or "
            "grameenphone_mn / robi_axiata_mn / banglalink_mn.")
    keep = [c for c in ALIASES if c in df.columns]
    df = df[keep].copy()
    df["date"] = df["period"].map(_parse_period)
    bad_dates = int(df["date"].isna().sum())
    df = df[df["date"].notna()].copy()
    if df.empty:
        raise ValueError("Header recognised, but no rows had a parseable "
                         "period/date (try 'Dec 2021' or '2021-12').")
    for c in keep:
        if c not in ("period", "source", "date"):
            df[c] = df[c].map(_clean_number)
    # subscribers are in millions; values > 1000 are raw counts -> convert
    converted = []
    for c in ["grameenphone_mn", "robi_axiata_mn", "banglalink_mn",
              "teletalk_mn", "total_mn"]:
        if c in df.columns:
            big = df[c] > 1000  # raw counts, cell by cell (mixed files exist)
            if big.any():
                df.loc[big, c] = df.loc[big, c] / 1e6
                converted.append(c)
    if "teletalk_mn" not in df.columns:
        df["teletalk_mn"] = np.nan
    ops = ["grameenphone_mn", "robi_axiata_mn", "banglalink_mn", "teletalk_mn"]
    total_derived = False
    if "total_mn" not in df.columns or df["total_mn"].isna().all():
        df["total_mn"] = df[ops].sum(axis=1, skipna=True)
        total_derived = True
    else:
        fill = df["total_mn"].isna()
        if fill.any():
            df.loc[fill, "total_mn"] = df.loc[fill, ops].sum(axis=1, skipna=True)
            total_derived = True
    if "source" not in df.columns:
        df["source"] = f"Uploaded file: {filename}"
    df["period"] = df["date"].dt.strftime("%b %Y")
    df = df.sort_values("date").drop_duplicates("period", keep="last")
    df = df.reset_index(drop=True)
    report = {
        "filename": filename,
        "header_row": int(header_row) + 1,
        "columns_mapped": {str(k): v for k, v in mapping.items()},
        "rows": int(len(df)),
        "periods": df["period"].tolist(),
        "rows_dropped_bad_date": bad_dates,
        "total_derived": total_derived,
        "counts_converted_to_millions": converted,
    }
    return df, report
