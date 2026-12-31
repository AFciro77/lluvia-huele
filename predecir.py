"""Probabilidad de lluvia en las próximas 3 horas. Uso: py predecir.py"""
import os

import joblib
import pandas as pd
import requests

VARIABLES = ["precipitation", "temperature_2m", "relative_humidity_2m",
             "surface_pressure", "cloud_cover", "wind_speed_10m", "wind_direction_10m"]


def pronostico(lat, lon, variables):
    r = requests.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude": lat, "longitude": lon, "hourly": ",".join(variables),
        "models": "gfs_seamless", "past_days": 2, "forecast_days": 2,
        "timezone": "America/Guayaquil"}, timeout=60)
    r.raise_for_status()
    d = pd.DataFrame(r.json()["hourly"])
    d["time"] = pd.to_datetime(d["time"])
    return d.set_index("time")


def proximas_3h(s):
    return s.shift(-1) + s.shift(-2) + s.shift(-3)


def registrar(hora, p, lat, lon):
    archivo = "registro.csv"
    if os.path.exists(archivo):
        t = pd.read_csv(archivo, parse_dates=["hora"])
    else:
        t = pd.DataFrame(columns=["hora", "probabilidad", "lluvia_estimada_mm"])
    if not (t["hora"] == hora).any():
        t.loc[len(t)] = [hora, round(float(p), 2), None]
    t["hora"] = pd.to_datetime(t["hora"])

    # Completa las predicciones antiguas con la estimación de ERA5
    faltan = t[t["lluvia_estimada_mm"].isna() &
               (t["hora"] < hora - pd.Timedelta(days=7))]
    if len(faltan):
        try:
            r = requests.get("https://archive-api.open-meteo.com/v1/archive", params={
                "latitude": lat, "longitude": lon, "models": "era5",
                "start_date": str(faltan["hora"].min().date()),
                "end_date": str((faltan["hora"].max() + pd.Timedelta(days=1)).date()),
                "hourly": "precipitation", "timezone": "America/Guayaquil"}, timeout=60)
            r.raise_for_status()
            d = r.json()["hourly"]
            real = pd.Series(d["precipitation"], index=pd.to_datetime(d["time"]), dtype=float)
            for i, h in faltan["hora"].items():
                v = real.reindex([h + pd.Timedelta(hours=n) for n in (1, 2, 3)])
                if v.notna().all():
                    t.loc[i, "lluvia_estimada_mm"] = round(v.sum(), 2)
        except requests.RequestException:
            print("No se pudo completar el registro; se intentará la próxima vez.")
    t.to_csv(archivo, index=False)


def main():
    g = joblib.load("modelo_lluvia.joblib")
    lat, lon = g["lat"], g["lon"]
    X = pronostico(lat, lon, VARIABLES)
    arriba = pronostico(lat - 0.12, lon - 0.08, ["precipitation"])["precipitation"]
    lluvia = X["precipitation"]
    X["lluvia_pronosticada_3h"] = proximas_3h(lluvia)
    X["hora"] = X.index.hour
    X["mes"] = X.index.month
    X["lluvia_previa_6h"] = lluvia.rolling(6).sum()
    X["lluvia_previa_24h"] = lluvia.rolling(24).sum()
    X["arriba_3h"] = proximas_3h(arriba)
    X["arriba_24h"] = arriba.rolling(24).sum()

    ahora = pd.Timestamp.now(tz="America/Guayaquil").tz_localize(None).floor("h")
    fila = X.loc[[ahora], g["columnas"]]
    if fila.isna().any().any():
        raise SystemExit("Faltan datos del pronóstico. Intenta más tarde.")
    p = g["modelo"].predict_proba(fila)[0, 1]

    registrar(ahora, p, lat, lon)

    print(f"\nHuele, desde las {ahora:%H:%M} del {ahora:%d/%m/%Y}")
    print(f"Probabilidad de lluvia en las próximas 3 horas: {p:.0%}")
    print("Es probable que llueva" if p >= g["umbral"] else "No se espera lluvia")
    print("Esto no avisa de crecientes del río.")


if __name__ == "__main__":
    main()
