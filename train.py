"""Jan training → Feb calibration → March locked test on official TLC data."""
import argparse, json, hashlib
from pathlib import Path
from urllib.request import urlretrieve
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OrdinalEncoder
from eta import (MONTHS, ROOT, CDN, PICKUP, DROPOFF, SOURCE, clean_month,
                 feature_frame, prediction, conformal_offset, intervals, rush_hours)

def raw_path(data, month):
    name = 'yellow_tripdata_'+month+'.parquet'
    target = data/name
    local = data/(month[-2:]+'.parquet')
    if local.exists():
        return local
    if not target.exists():
        tmp = target.with_suffix('.part')
        urlretrieve(f'{CDN}/trip-data/{name}', tmp)
        tmp.replace(target)
    return target

def run(data, out, sample_sizes=(80000, 35000, 50000)):
    data.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    cols = [PICKUP, DROPOFF, 'PULocationID', 'DOLocationID']
    months, manifest = [], {}
    for i, (month, n) in enumerate(zip(MONTHS, sample_sizes, strict=True)):
        path = raw_path(data, month)
        raw = pd.read_parquet(path, columns=cols, engine='pyarrow')
        clean = clean_month(raw, month)
        draw = clean.sample(n=min(n, len(clean)), random_state=802+i)
        draw = draw.sort_values(PICKUP, kind='stable').reset_index(drop=True)
        with path.open('rb') as f:
            sha = hashlib.file_digest(f, 'sha256').hexdigest()
        manifest[month] = dict(raw_rows=len(raw), eligible_rows=len(clean), sampled_rows=len(draw), sha256=sha)
        print(month, manifest[month], flush=True)
        months.append(draw)
        del raw, clean
    train, cal, test = months
    assert train[PICKUP].max() < cal[PICKUP].min() < cal[PICKUP].max() < test[PICKUP].min()
    x = feature_frame(train)
    y = train.duration_min.to_numpy()
    bundle = {}
    for key, q in [('median',.5), ('lower',.1), ('upper',.9)]:
        encoder = ColumnTransformer([('zones', OrdinalEncoder(
            handle_unknown='use_encoded_value', unknown_value=-1, max_categories=240),
            ['PULocationID','DOLocationID'])], remainder='passthrough')
        model = HistGradientBoostingRegressor(loss='quantile', quantile=q, max_iter=100,
            learning_rate=.11, max_leaf_nodes=35, categorical_features=[0, 1],
            random_state=89, early_stopping=False)
        bundle[key] = make_pipeline(encoder, model).fit(x, y)
    xc = feature_frame(cal)
    a, b = [bundle[key].predict(xc) for key in ('lower','upper')]
    bundle['offset'] = conformal_offset(cal.duration_min.to_numpy(), np.minimum(a,b), np.maximum(a,b))
    actual = test.duration_min.to_numpy()
    median, low, high = prediction(bundle, test)
    xt = feature_frame(test)
    a, b = [bundle[key].predict(xt) for key in ('lower','upper')]
    base_low, base_high = intervals(a,b,median,0.)
    routes = train.groupby(['PULocationID','DOLocationID']).duration_min.agg(['size','median'])
    route_median = routes.loc[routes['size'].ge(15), 'median']
    index = pd.MultiIndex.from_frame(test[['PULocationID','DOLocationID']])
    fallback = float(np.median(y))
    naive = route_median.reindex(index).fillna(fallback).to_numpy()
    cover = (low <= actual) & (actual <= high)
    result = test.copy()
    result['prediction_min'] = median
    result['covered'] = cover
    result['interval_width'] = high-low
    result['abs_error'] = np.abs(actual-median)
    result['time_band'] = rush_hours(xt.hour)
    bands = result.groupby('time_band',sort=False).agg(
        trips=('covered','size'),coverage=('covered','mean'),mae=('abs_error','mean'),width=('interval_width','mean')).reset_index().to_dict('records')
    by_route = result.groupby(['PULocationID','DOLocationID']).agg(
        trips=('covered','size'),coverage=('covered','mean'),mae=('abs_error','mean'),width=('interval_width','mean'),
        mean_actual=('duration_min','mean')).reset_index()
    route_rows = by_route.query('trips >= 40').sort_values(['mae','trips'],ascending=[False,False]).head(12).to_dict('records')
    report = dict(source=SOURCE, months=manifest, calibration_offset_min=bundle['offset'],
        interval_target=.8, baseline_mae=float(np.mean(np.abs(actual-naive))),
        global_median_mae=float(np.mean(np.abs(actual-fallback))),
        model_mae=float(np.mean(np.abs(actual-median))),
        uncalibrated_coverage=float(np.mean((base_low<=actual)&(actual<=base_high))),
        uncalibrated_width=float(np.mean(base_high-base_low)), coverage=float(np.mean(cover)),
        mean_width=float(np.mean(high-low)), baseline_route_fallback=float(np.mean(~index.isin(route_median.index))),
        below_range=float(np.mean(actual<low)), above_range=float(np.mean(actual>high)),
        by_time=bands, high_error_routes=route_rows)
    joblib.dump(bundle, out/'model.joblib', compress=6)
    (out/'metrics.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    # Small outcome-free aggregates for the artifact; row-level export stays in ignored data/.
    result.groupby(['time_band']).size().rename('n').to_csv(out/'test_band_counts.csv')
    test.rename(columns={PICKUP:'pickup_at','PULocationID':'pickup_zone','DOLocationID':'dropoff_zone'}).to_csv(data/'mysql_clean_trips.csv',index=False)
    print(json.dumps({k:v for k,v in report.items() if k not in ('months','by_time','high_error_routes')},indent=2))

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=ROOT/'data')
    p.add_argument('--out',type=Path,default=ROOT/'artifacts')
    p.add_argument('--samples',type=int,nargs=3,default=[80000,35000,50000])
    a=p.parse_args()
    if any(n < 30 for n in a.samples):
        p.error('Use at least 30 eligible rows per split.')
    run(a.data,a.out,tuple(a.samples))
