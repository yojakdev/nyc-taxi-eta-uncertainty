"""Render the offline portfolio graphic using the verified report."""
from pathlib import Path
import json, matplotlib.pyplot as plt
root=Path(__file__).resolve().parents[1]
m=json.loads((root/'artifacts/metrics.json').read_text())
fig=plt.figure(figsize=(8,10),dpi=135,facecolor='#111a2c')
def put(x,y,t,size,bold=False,color='#F6F8FF'):
    return fig.text(x,y,t,fontsize=size,color=color,weight='bold' if bold else 'normal',va='top')
mint='#78EFCA'; dim='#B6C7E5'
put(.08,.945,'PORTFOLIO CASE STUDY  /  NYC YELLOW TAXI',12,True,mint)
put(.08,.875,'How long will the\nride take?',36,True)
put(.08,.747,'Predicting trip duration with an uncertainty range',16,color=dim)
put(.08,.660,'POINT ETA ERROR',12,True,mint)
put(.08,.611,f"{m['baseline_mae']:.2f} → {m['model_mae']:.2f} min",31,True)
put(.08,.549,'Historical route baseline → boosted model',15,color=dim)
put(.08,.466,'RANGE RELIABILITY',12,True,mint)
put(.08,.417,f"{m['coverage']:.2%} coverage",29,True)
put(.08,.356,f"80% target  ·  {m['mean_width']:.2f} min mean width",15,color=dim)
put(.08,.258,'JAN: TRAIN         FEB: CALIBRATE         MAR: TEST',15,True)
put(.08,.198,'50,000 eligible held-out March 2025 trips',15,color=dim)
put(.08,.155,'NYC Taxi & Limousine Commission trip records',13,color=dim)
put(.08,.081,'Historical trip duration only. No live traffic or pickup wait.',11,color=dim)
fig.savefig(root/'docs/project-cover.png',facecolor=fig.get_facecolor())
