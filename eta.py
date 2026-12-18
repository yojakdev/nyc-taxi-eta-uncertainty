"""Leakage-aware offline NYC yellow taxi travel-time model."""
import math
from pathlib import Path
import numpy as np
import pandas as pd

MONTHS = ('2025-01', '2025-02', '2025-03')
PICKUP = 'tpep_pickup_datetime'
DROPOFF = 'tpep_dropoff_datetime'
FEATURES = ['PULocationID', 'DOLocationID', 'hour', 'weekday', 'zone_pair_same']
ROOT = Path(__file__).resolve().parent
SOURCE = 'https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page'
CDN = 'https://d37ci6vzurychx.cloudfront.net'

def clean_month(raw, month):
    """Use completed-trip timestamps only to define the outcome and eligibility."""
    start = pd.Period(month, freq='M').start_time
    stop = (pd.Period(month, freq='M') + 1).start_time
    df = raw[[PICKUP, DROPOFF, 'PULocationID', 'DOLocationID']].copy()
    df['duration_min'] = (df[DROPOFF] - df[PICKUP]).dt.total_seconds() / 60
    valid = (df[PICKUP].ge(start) & df[PICKUP].lt(stop) & df[DROPOFF].lt(stop)
             & df['duration_min'].between(1, 180)
             & df.PULocationID.between(1, 263) & df.DOLocationID.between(1, 263))
    # Naive local timestamps cannot resolve the spring-forward discontinuity reliably.
    dst = pd.Timestamp('2025-03-09')
    valid &= ~df[PICKUP].dt.normalize().eq(dst) & ~df[DROPOFF].dt.normalize().eq(dst)
    return df.loc[valid, [PICKUP, 'PULocationID', 'DOLocationID', 'duration_min']].copy()

def feature_frame(df):
    dt = pd.to_datetime(df[PICKUP])
    out = df[['PULocationID', 'DOLocationID']].astype(int).copy()
    out['hour'] = dt.dt.hour
    out['weekday'] = dt.dt.dayofweek
    out['zone_pair_same'] = (out.PULocationID == out.DOLocationID).astype(int)
    return out[FEATURES]

def conformal_offset(y, low, high, coverage=.8):
    """Finite-sample split-conformal rank; clip negative scores at zero."""
    score = np.maximum(0., np.maximum(np.asarray(low)-y, y-np.asarray(high)))
    n = len(score)
    k = math.ceil((n + 1) * coverage)
    if not 0 < coverage < 1 or not 1 <= k <= n or not np.isfinite(score).all():
        raise ValueError('Calibration data too small or invalid for requested coverage.')
    return float(np.partition(score, k-1)[k-1])

def intervals(lo, hi, mid, offset):
    # Expand rather than discard crossed quantiles or point estimates.
    lower = np.maximum(0., np.minimum(np.minimum(lo, hi)-offset, mid))
    upper = np.maximum(np.maximum(lo, hi)+offset, mid)
    return lower, upper

def prediction(bundle, frame):
    x = feature_frame(frame)
    median = np.maximum(0., bundle['median'].predict(x))
    a, b = [bundle[key].predict(x) for key in ('lower', 'upper')]
    lo, hi = intervals(a, b, median, bundle['offset'])
    return median, lo, hi

def rush_hours(hour):
    return np.select([hour.between(7, 9), hour.between(16, 19), hour.between(10, 15)],
                     ['AM rush', 'PM rush', 'Midday'], default='Off-peak')
