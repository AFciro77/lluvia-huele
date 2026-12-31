import os, re, subprocess, sys
from datetime import datetime, timedelta, timezone
import joblib

g = joblib.load("modelo_publico.joblib")
g["lat"], g["lon"] = float(os.environ["LAT"]), float(os.environ["LON"])
joblib.dump(g, "modelo_lluvia.joblib")
r = subprocess.run([sys.executable, "predecir.py"], capture_output=True,
                   text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
p = re.search(r"(\d+)%", r.stdout)
if r.returncode or not p:
    sys.exit("No se pudo predecir")
texto = "Posible lluvia" if "Es probable" in r.stdout else "No se espera lluvia"
ahora = datetime.now(timezone(timedelta(hours=-5)))
os.makedirs("sitio", exist_ok=True)
with open("sitio/index.html", "w", encoding="utf-8") as s:
    s.write(f"""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Lluvia Huele</title>
<body style="font-family:sans-serif;background:#123;color:#fff;text-align:center;padding:24px">
<h1>Huele</h1><h2>{texto}</h2><h1>{p.group(1)} %</h1>
<p>Próximas 3 horas. Calculado: {ahora:%d/%m %H:%M}</p><p id="v"></p>
<p>No avisa de crecientes del río.</p>
<script>if(Date.now()-{int(ahora.timestamp()*1000)}>108e5)
document.getElementById("v").textContent="ATENCIÓN: esta predicción está vencida"</script>""")
