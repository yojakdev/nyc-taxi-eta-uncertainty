"""Launch the local ETA dashboard: python app.py."""
import argparse, csv, html, json, math
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
import joblib
import pandas as pd
from eta import ROOT, PICKUP, prediction

A = ROOT/'artifacts'
def load(artifacts=A):
    with (artifacts/'zones.csv').open(newline='',encoding='utf-8-sig') as f:
        zones = {int(r['LocationID']): f"{r['Borough']} · {r['Zone']}" for r in csv.DictReader(f)
                 if 1 <= int(r['LocationID']) <= 263}
    return joblib.load(artifacts/'model.joblib'), json.loads((artifacts/'metrics.json').read_text()), zones

def estimate(bundle, zones, params):
    try:
        a=int(params['pickup'][0]); b=int(params['dropoff'][0])
        dt=datetime.fromisoformat(params['when'][0])
        if a not in zones or b not in zones or dt.tzinfo is not None or len(params['when'][0]) != 16:
            raise ValueError
    except (ValueError, KeyError, IndexError, OverflowError):
        raise ValueError('Choose two listed zones and enter a local NYC date and time.') from None
    row = pd.DataFrame({PICKUP:[dt],'PULocationID':[a],'DOLocationID':[b]})
    mid,lo,hi = (float(x[0]) for x in prediction(bundle,row))
    # Round outward so UI display never narrows the measured interval.
    return dict(eta=round(mid), low=math.floor(lo), high=math.ceil(hi), pickup=a, dropoff=b,
                when=params['when'][0])

def page(report,zones,result=None,error=None):
    e=html.escape
    def options(key, default):
        chosen=result[key] if result else default
        return ''.join(f'<option value="{i}" {"selected" if i==chosen else ""}>{e(t)} ({i})</option>'
                       for i,t in sorted(zones.items(),key=lambda x:x[1]))
    bands=''.join(f"<tr><th scope='row'>{e(b['time_band'])}</th><td>{b['trips']:,}</td><td>{b['mae']:.2f} min</td><td>{b['coverage']:.1%}</td><td>{b['width']:.1f} min</td></tr>" for b in report['by_time'])
    routes=''.join(f"<tr><th scope='row'>{e(zones.get(b['PULocationID'],str(b['PULocationID'])))} → {e(zones.get(b['DOLocationID'],str(b['DOLocationID'])))}</th><td>{b['trips']:,}</td><td>{b['mae']:.2f} min</td><td>{b['coverage']:.1%}</td><td>{b['width']:.1f} min</td></tr>" for b in report['high_error_routes'])
    state=f"<p role='alert' class='err'>{e(error)}</p>" if error else ""
    if result:
        state+=f"<div class='result'><p>Estimated trip time</p><strong>{result['low']}–{result['high']} min</strong><p>Point estimate: {result['eta']} min. Pickup to drop-off only; does not include waiting for a taxi.</p></div>"
    when=result['when'] if result else '2025-03-12T17:30'
    test_n=report['months']['2025-03']['sampled_rows']
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>NYC Taxi ETA Lab</title>
<style>
*{{box-sizing:border-box}} body{{background:#101727;color:#f5f7ff;font:16px/1.55 system-ui;margin:0}} main{{max-width:1120px;margin:auto;padding:32px 22px 60px}} h1{{font-size:clamp(2rem,6vw,3.5rem);line-height:1.05;margin:.4em 0}} h2{{margin:0 0 10px}} .kicker{{color:#7de5cb;text-transform:uppercase;letter-spacing:.09em;font-weight:700}} .sub{{color:#bdcbe2}} .metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin:24px 0}} .tile,section{{background:#1b263d;border:1px solid #394964;border-radius:18px;padding:18px}} .tile strong,.result strong{{color:#7de5cb;display:block;font-size:2rem}} section{{margin:14px 0}} .inputs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}} label{{display:block;font-weight:700}} select,input,button{{width:100%;border-radius:10px;padding:10px;font:inherit}} select,input{{background:#101727;color:#fff;border:1px solid #8496b1}} button{{margin-top:14px;background:#7de5cb;color:#101727;font-weight:750;cursor:pointer;border:0}} .result{{background:#142741;border:1px solid #7de5cb;border-radius:12px;padding:12px;margin:15px 0}} .result p{{margin:0}} .err{{color:#ffd0cb}} .scroll{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;min-width:540px}} td,th{{text-align:left;padding:8px 12px;border-bottom:1px solid #394964}} a{{color:#7de5cb}}
</style></head><body><main>
<p class="kicker">Portfolio case study · NYC Yellow Taxi</p><h1>How long will the ride take?</h1><p class="sub">An estimate and an uncertainty range for trip duration. Evaluated on {test_n:,} sampled, eligible March 2025 trips.</p>
<div class="metrics">
<div class="tile">Route baseline MAE<strong>{report['baseline_mae']:.2f} min</strong></div>
<div class="tile">Model MAE<strong>{report['model_mae']:.2f} min</strong></div>
<div class="tile">Test coverage<strong>{report['coverage']:.1%}</strong>80% target</div>
<div class="tile">Mean interval width<strong>{report['mean_width']:.2f} min</strong></div></div>
<section><h2>Try a route</h2><p class="sub">A historical model, not a live prediction service. The destination zone is assumed known at pickup.</p>
<form action="/estimate" method="get"><div class="inputs">
<label>Pickup zone<select name="pickup">{options('pickup',161)}</select></label>
<label>Destination zone<select name="dropoff">{options('dropoff',230)}</select></label>
<label>Pickup time (NYC local)<input name="when" type="datetime-local" value="{e(when)}" required></label></div><button>Estimate travel time</button></form>{state}</section>
<section><h2>Performance by pickup time</h2><div class="scroll"><table><thead><tr><th scope="col">Time band</th><th scope="col">Trips</th><th scope="col">MAE</th><th scope="col">Coverage</th><th scope="col">Width</th></tr></thead><tbody>{bands}</tbody></table></div></section>
<section><h2>Where predictions are hardest</h2><p class="sub">Highest mean absolute errors among test routes with at least 40 rides. Observational comparison, not evidence of a cause.</p><div class="scroll"><table><thead><tr><th scope="col">Route</th><th scope="col">Trips</th><th scope="col">MAE</th><th scope="col">Coverage</th><th scope="col">Width</th></tr></thead><tbody>{routes}</tbody></table></div></section>
<p class="sub">Trained on January, calibrated on February, tested on March. An 80% target is not a promise for each route or future month. Source: <a href="{e(report['source'])}">NYC TLC Trip Record Data</a>.</p>
</main></body></html>"""

def handler(bundle, report, zones):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            u = urlsplit(self.path)
            status, result, error = 200, None, None
            if u.path == '/estimate':
                try:
                    result = estimate(bundle,zones,parse_qs(u.query,max_num_fields=8))
                except ValueError as ex:
                    status,error=400,str(ex)
            elif u.path != '/':
                self.send_error(404)
                return
            body=page(report,zones,result,error).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    return Handler

if __name__ == '__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--port',type=int,default=8000)
    args=ap.parse_args()
    with ThreadingHTTPServer(('127.0.0.1',args.port),handler(*load())) as server:
        print(f'NYC Taxi ETA Lab: http://127.0.0.1:{server.server_port}',flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
