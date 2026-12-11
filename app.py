"""Interactive Flask dashboard. Reads live data from model_service.py."""
import os
import requests
from flask import Flask, jsonify, render_template_string

MODEL_SERVICE_URL = os.getenv("MODEL_SERVICE_URL", "http://model-service:8000").rstrip("/")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "4"))
app = Flask(__name__)

HTML = r"""
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Predictive Maintenance Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>
:root{font-family:Inter,system-ui,Arial,sans-serif;color:#e8eef8;background:#0b1220}
body{margin:0;padding:28px;max-width:1400px;margin:auto}
header{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
h1{margin:0;font-size:27px}.muted{color:#93a4bd}.pill{padding:7px 12px;border-radius:30px;background:#163b32;color:#8cf0c2}
.grid{display:grid;grid-template-columns:repeat(5,minmax(130px,1fr));gap:14px;margin:24px 0}
.card{background:#141f31;border:1px solid #26354b;border-radius:14px;padding:17px}
.metric{font-size:12px;color:#9fb0c8;text-transform:uppercase;letter-spacing:.08em}
.value{font-size:28px;font-weight:700;margin-top:9px}.unit{font-size:13px;color:#9fb0c8}
.columns{display:grid;grid-template-columns:2fr 1fr;gap:14px}.chartbox{height:310px}
.alert{border-left:4px solid #f97373;margin:10px 0;padding:10px 12px;background:#2a1c29;border-radius:6px}
.ok{color:#8cf0c2}.bad{color:#ff8989}.small{font-size:12px;color:#9fb0c8}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{text-align:left;padding:9px;border-bottom:1px solid #2a3a50}
@media(max-width:900px){.grid{grid-template-columns:repeat(2,1fr)}.columns{grid-template-columns:1fr}}
</style></head>
<body>
<header><div><h1>Predictive Maintenance</h1><div class="muted">Industrial equipment · live condition monitoring</div></div>
<div><span id="connection" class="pill">Connecting…</span><div class="small" id="updated">Waiting for first reading</div></div></header>
<section class="grid">
<div class="card"><div class="metric">Temperature</div><div class="value" id="temperature">—</div><span class="unit">°C</span></div>
<div class="card"><div class="metric">Vibration</div><div class="value" id="vibration">—</div><span class="unit">mm/s</span></div>
<div class="card"><div class="metric">Pressure</div><div class="value" id="pressure">—</div><span class="unit">bar</span></div>
<div class="card"><div class="metric">RPM</div><div class="value" id="rpm">—</div><span class="unit">rev/min</span></div>
<div class="card"><div class="metric">Current</div><div class="value" id="current">—</div><span class="unit">A</span></div>
</section>
<section class="columns">
<div class="card"><h3>Sensor trends</h3><div class="chartbox"><canvas id="trend"></canvas></div></div>
<div class="card"><h3>Failure prediction</h3><div class="value" id="probability">—</div>
<div class="muted">Predicted failure within 24 hours</div><p id="risk">Waiting for data</p>
<div style="height:12px;background:#29384d;border-radius:20px;overflow:hidden"><div id="bar" style="height:100%;width:0;background:#38c995"></div></div>
<p class="small">Alert threshold: <b id="threshold">0.70</b></p><h3>Recent alerts</h3><div id="alerts" class="small">No alerts yet.</div></div>
</section>
<section class="card" style="margin-top:14px"><h3>Latest readings</h3><div style="overflow:auto"><table><thead><tr><th>Time</th><th>Temp</th><th>Vibration</th><th>Pressure</th><th>RPM</th><th>Current</th><th>Failure risk</th><th>Status</th></tr></thead><tbody id="rows"></tbody></table></div></section>
<script>
const labels=[], series={temperature:[],vibration:[],pressure:[],rpm:[],current:[]};
const colors={temperature:'#ff9b71',vibration:'#b99cff',pressure:'#58c7e8',rpm:'#f4ce65',current:'#65d69b'};
const chart=new Chart(document.getElementById('trend'),{type:'line',data:{labels,datasets:Object.keys(series).map(k=>({label:k,data:series[k],borderColor:colors[k],backgroundColor:colors[k],tension:.25,pointRadius:0,borderWidth:2}))},options:{responsive:true,maintainAspectRatio:false,animation:false,scales:{x:{ticks:{color:'#9fb0c8',maxTicksLimit:7},grid:{color:'#26354b'}},y:{ticks:{color:'#9fb0c8'},grid:{color:'#26354b'}}},plugins:{legend:{labels:{color:'#dce6f5'}}}}});
function fmt(v,d=2){return Number(v).toFixed(d)}
async function refresh(){
 try{
  const [h,a]=await Promise.all([fetch('/api/history'),fetch('/api/alerts')]);
  if(!h.ok||!a.ok)throw new Error('API unavailable');
  const history=await h.json(), alerts=await a.json();
  document.getElementById('connection').textContent='Live connection';
  document.getElementById('connection').style.background='#163b32';
  if(!history.length)return;
  const latest=history[history.length-1];
  for(const k of Object.keys(series))document.getElementById(k).textContent=fmt(latest[k],k==='rpm'?0:2);
  const p=latest.failure_probability;
  document.getElementById('probability').textContent=(p*100).toFixed(1)+'%';
  document.getElementById('bar').style.width=(p*100)+'%';
  document.getElementById('bar').style.background=p>=latest.threshold?'#ff7777':'#38c995';
  document.getElementById('threshold').textContent=fmt(latest.threshold);
  const risk=document.getElementById('risk');risk.textContent=latest.alert_triggered?'ALERT: elevated failure risk':'Normal operating risk';
  risk.className=latest.alert_triggered?'bad':'ok';
  document.getElementById('updated').textContent='Updated '+new Date(latest.timestamp).toLocaleTimeString();
  const recent=history.slice(-30);
  labels.splice(0,labels.length,...recent.map(x=>new Date(x.timestamp).toLocaleTimeString()));
  for(const k of Object.keys(series))series[k].splice(0,series[k].length,...recent.map(x=>x[k]));
  chart.update('none');
  document.getElementById('rows').innerHTML=history.slice(-10).reverse().map(x=>`<tr><td>${new Date(x.timestamp).toLocaleTimeString()}</td><td>${fmt(x.temperature)}</td><td>${fmt(x.vibration)}</td><td>${fmt(x.pressure)}</td><td>${fmt(x.rpm,0)}</td><td>${fmt(x.current)}</td><td>${(x.failure_probability*100).toFixed(1)}%</td><td class="${x.alert_triggered?'bad':'ok'}">${x.alert_triggered?'ALERT':'Normal'}</td></tr>`).join('');
  document.getElementById('alerts').innerHTML=alerts.length?alerts.slice(0,5).map(x=>`<div class="alert">${(x.failure_probability*100).toFixed(1)}% risk · ${new Date(x.timestamp).toLocaleTimeString()}</div>`).join(''):'No alerts yet.';
 }catch(e){document.getElementById('connection').textContent='Service disconnected';document.getElementById('connection').style.background='#552b32';}
}
refresh();setInterval(refresh,2000);
</script></body></html>
"""

def service_get(path):
    response = requests.get(f"{MODEL_SERVICE_URL}{path}", timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.json()

@app.get("/")
def index():
    return render_template_string(HTML)

@app.get("/api/history")
def api_history():
    try:
        return jsonify(service_get("/history"))
    except requests.RequestException as exc:
        return jsonify({"error": str(exc)}), 503

@app.get("/api/alerts")
def api_alerts():
    try:
        return jsonify(service_get("/alerts"))
    except requests.RequestException as exc:
        return jsonify({"error": str(exc)}), 503

@app.get("/health")
def health():
    try:
        return jsonify({"status": "ok", "model_service": service_get("/health")})
    except requests.RequestException as exc:
        return jsonify({"status": "degraded", "error": str(exc)}), 503

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("DASHBOARD_PORT", "5000")))
