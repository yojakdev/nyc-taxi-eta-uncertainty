"""Create a dependency-free .ipynb source with optional cached plot output."""
import json, pathlib, ast, io, contextlib, base64
root=pathlib.Path(__file__).resolve().parent
nb=[]
def md(s):nb.append(dict(cell_type='markdown',metadata={},source=s.splitlines(True)))
def code(s):nb.append(dict(cell_type='code',metadata={},source=s.splitlines(True),execution_count=None,outputs=[]))
md("""# NYC Taxi ETA with Uncertainty
**Goal:** At pickup, estimate the travel time to a specified destination zone. Instead of one number, give a range and check how often the real duration falls inside it.

**Flow:** January train → February calibrate → March test. Real NYC TLC Yellow Taxi records, sampled after eligibility checks. This notebook reads included summaries and model, so it runs without redownloading the 181 MB of source data.

**Simple Hinglish:** January se model ne patterns seekhe. February se range adjust ki. March sirf final checking ke liye use hua.""")
code("""from pathlib import Path
import json
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from eta import PICKUP, DROPOFF, clean_month, feature_frame, conformal_offset
from app import load, estimate
report = json.loads(Path('artifacts/metrics.json').read_text())
pd.DataFrame(report['months']).T[['raw_rows', 'eligible_rows', 'sampled_rows']]""")
md("""## 1. Cleaning and feature safety
Trip duration = drop-off time − pickup time. Use the drop-off timestamp **only** to calculate the target and filter rows. Exclude impossible or out-of-scope durations, invalid zone IDs, trips crossing month boundaries so the label is available within its split, and records involving the March 9 daylight-saving transition. Raw taxi data isn't ground truth and the filtered sample isn't all NYC journeys.

The destination zone in the historical data is the recorded drop-off. Here we use it as a proxy for the destination supplied at pickup. Do not use the trip's actual distance or fare, either.""")
code("""# Toy example to demonstrate the actual cleaning and feature code.
raw_example = pd.DataFrame({
    PICKUP: pd.to_datetime(['2025-01-03 18:00', '2025-01-03 19:00']),
    DROPOFF: pd.to_datetime(['2025-01-03 18:21', '2025-01-03 18:55']),
    'PULocationID': [161, 161], 'DOLocationID': [230, 230]
})
clean_example = clean_month(raw_example, '2025-01')
feature_frame(clean_example).assign(actual_duration_min=clean_example.duration_min)""")
md("""## 2. Baseline, model and confidence range
- **Baseline:** January median per route with ≥15 train trips; otherwise January global median.
- **Point ETA:** gradient boosting trained for the median. Two more models predict the 10th and 90th percentiles.
- **Calibration:** measure how far outside the estimated bounds each February ride landed; use a finite-sample rank to widen the bounds. No March outcomes were used to fit the models or calibrate the interval.
- **MAE** is the average absolute error in minutes. **Coverage** is the fraction of real outcomes inside the bounds. **Width** shows how useful the range is: a very wide range can cover many rides without being useful.

The observed coverage is an empirical test result. Formal split-conformal guarantees rely on exchangeability, which can fail when traffic shifts between months.""")
code("""comparison = pd.DataFrame({
    'method': ['Historical route median', 'Boosted median'],
    'March MAE (min)': [report['baseline_mae'], report['model_mae']]
})
print(comparison.round(2).to_string(index=False))
for name, c, w in [('Before calibration', report['uncalibrated_coverage'], report['uncalibrated_width']),
                   ('After calibration', report['coverage'], report['mean_width'])]:
    print(f'{name}: coverage {c:.2%}, mean width {w:.2f} minutes')
print(f"February buffer: {report['calibration_offset_min']:.2f} min per side")""")
md("""## 3. Where does it miss?
Compare both coverage and MAE by pickup time. Look at the sample count and the difficult routes before drawing conclusions. A route with low coverage is a place to investigate, not proof of a cause.""")
code("""by_time = pd.DataFrame(report['by_time']).sort_values('coverage')
fig, ax = plt.subplots(1, 2, figsize=(11, 3.4), layout='constrained')
ax[0].barh(by_time.time_band, by_time.mae, color='#087f72')
ax[0].set(xlabel='Mean absolute error (minutes)', title='Point ETA error by time')
ax[1].barh(by_time.time_band, 100*by_time.coverage, color='#4a68bb')
ax[1].axvline(80, color='#95286a', linestyle='--', label='80% target')
ax[1].set(xlim=(0,100), xlabel='Coverage (%)', title='Range reliability by time')
ax[1].legend()
plt.show()""")
code("""bundle, _, zones = load()
hard = pd.DataFrame(report['high_error_routes'])
hard['from'] = hard.PULocationID.map(zones)
hard['to'] = hard.DOLocationID.map(zones)
hard[['from','to','trips','mae','coverage','width']].head(6).round(3)""")
md("""## 4. Predict like the app
Use two official taxi zone IDs and a pickup time, in NYC local time. Try a different route and hour. There is no live traffic input. The digits below are model output for a historical example, not a promise for your next trip.""")
code("""demo = estimate(bundle, zones, {'pickup':['161'], 'dropoff':['230'], 'when':['2025-03-12T17:30']})
print(zones[demo['pickup']], '→', zones[demo['dropoff']])
print(f"Point ETA: {demo['eta']} min; plausible range: {demo['low']}–{demo['high']} min")""")
md("""## Interview answer
> I trained a trip-duration model on January taxi data, calibrated prediction intervals on February, and tested both on March. I compared the point model against a historical route median, and checked whether the range was reliable without making it too wide. I used drop-off timestamps to compute the outcome, never as inputs.

**Next improvement:** Add a booking-time route-distance estimate (not the distance recorded after the ride), test other months, and monitor error and coverage by route. The SQL scripts separately show route/hour slow spots for exploratory analysis.""")
notebook=dict(cells=nb,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':'3.12'}},nbformat=4,nbformat_minor=5)
for i,c in enumerate(nb):c['id']=f'eta-{i:02d}'
if __name__=='__main__':
    import os
    if os.environ.get('RENDER_NOTEBOOK')=='1':
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        g={}
        counter=0
        for c in nb:
            if c['cell_type']!='code':continue
            src=''.join(c['source'])
            module=ast.parse(src)
            end=module.body[-1] if module.body else None
            out=io.StringIO()
            value=None
            with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
                if isinstance(end,ast.Expr):
                    exec(compile(ast.Module(body=module.body[:-1],type_ignores=[]),'notebook','exec'),g)
                    value=eval(compile(ast.Expression(end.value),'notebook','eval'),g)
                else:exec(compile(module,'notebook','exec'),g)
            counter+=1
            c['execution_count']=counter
            if out.getvalue():c['outputs'].append(dict(output_type='stream',name='stdout',text=out.getvalue().splitlines(True)))
            if value is not None:
                data={'text/plain':repr(value)}
                if hasattr(value,'to_html'):data['text/html']=value.to_html()
                c['outputs'].append(dict(output_type='execute_result',execution_count=counter,data=data,metadata={}))
            for j in plt.get_fignums():
                b=io.BytesIO()
                plt.figure(j).savefig(b,format='png',dpi=100)
                c['outputs'].append(dict(output_type='display_data',data={'image/png':base64.b64encode(b.getvalue()).decode()},metadata={}))
            plt.close('all')
        print(f'Executed {counter} notebook cells')
    (root/'nyc_taxi_eta.ipynb').write_text(json.dumps(notebook,indent=1,ensure_ascii=False)+'\n')
