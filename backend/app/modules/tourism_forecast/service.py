"""Carga las series, hace el backtesting y genera pronósticos con intervalo al 80%."""

import json
from pathlib import Path

import numpy as np

from app.modules.tourism_forecast.models import MODELOS, pronosticar

DATA = Path(__file__).resolve().parents[3] / "data" / "tourism_forecast" / "series.json"
N_TEST = 3  # ventanas del backtesting (rolling origin)
Z_80 = 1.2816


def _etiqueta(a: int) -> str:
    return f"{a - 1}/{str(a)[-2:]}"


def _metricas(reales, preds, mae_naive):
    e = reales - preds
    den = np.abs(reales) + np.abs(preds)
    smape = float(np.mean(np.where(den == 0, 0, 2 * np.abs(e) / np.where(den == 0, 1, den))) * 100)
    mae = float(np.mean(np.abs(e)))
    return {
        "mae": mae,
        "rmse": float(np.sqrt(np.mean(e**2))),
        "smape_pct": smape,
        "rel_mae": mae / mae_naive if mae_naive > 0 else None,
    }


class TourismForecastService:
    def __init__(self) -> None:
        self.data: dict | None = None
        self.backtests: dict[str, dict] = {}

    def try_load_artifacts(self) -> None:
        if DATA.exists():
            self.data = json.loads(DATA.read_text(encoding="utf-8"))
            self.backtests = {}

    def _require(self) -> dict:
        if self.data is None:
            self.try_load_artifacts()
        if self.data is None:
            raise RuntimeError("Faltan las series. Ejecuta scripts/preparar_series_turismo.py.")
        return self.data

    def _serie(self, serie_id: str) -> dict:
        for s in self._require()["series"]:
            if f"{s['grupo']}|{s['nombre']}" == serie_id:
                return s
        raise ValueError(f"Serie desconocida: {serie_id}")

    def _backtest(self, serie_id: str) -> dict:
        # predicción a 1 paso en las N_TEST últimas ventanas, para cada modelo
        if serie_id in self.backtests:
            return self.backtests[serie_id]
        y = np.asarray(self._serie(serie_id)["valores"], float)
        t = np.asarray(self.data["anios_cierre"])
        preds = {
            m: np.asarray([pronosticar(m, y[:i], t[:i], 1)[0] for i in range(len(y) - N_TEST, len(y))])
            for m in MODELOS
        }
        reales = y[-N_TEST:]
        mae_naive = float(np.mean(np.abs(reales - preds["Naive"])))
        tabla = [
            {"modelo": m, **_metricas(reales, p, mae_naive), "predicciones": [round(float(v), 1) for v in p]}
            for m, p in preds.items()
        ]
        orden = list(MODELOS)
        tabla.sort(key=lambda r: (r["mae"], orden.index(r["modelo"])))
        self.backtests[serie_id] = {"tabla": tabla, "mejor": tabla[0]["modelo"]}
        return self.backtests[serie_id]

    def status(self) -> dict:
        d = self._require()
        return {
            "fuente": d["fuente"],
            "fecha_extraccion": d["fecha_extraccion"],
            "mensajes_crudos": d["mensajes_crudos"],
            "mensajes_limpios": d["mensajes_limpios"],
            "mensajes_en_ventanas": d["mensajes_en_ventanas"],
            "hilos": d["hilos"],
            "ventanas": d["ventanas"],
            "modelos": list(MODELOS),
            "series": [
                {"id": f"{s['grupo']}|{s['nombre']}", "grupo": s["grupo"], "nombre": s["nombre"],
                 "total": int(sum(s["valores"]))}
                for s in d["series"]
            ],
        }

    def forecast(self, serie_id: str, modelo: str | None, horizonte: int) -> dict:
        d = self._require()
        if modelo and modelo not in MODELOS:
            raise ValueError(f"Modelo desconocido: {modelo}")
        s = self._serie(serie_id)
        bt = self._backtest(serie_id)
        modelo = modelo or bt["mejor"]
        y = np.asarray(s["valores"], float)
        anios = d["anios_cierre"]
        f = pronosticar(modelo, y, np.asarray(anios), horizonte)
        # intervalo 80%: RMSE del backtesting que crece con raíz del horizonte
        rmse = next(r["rmse"] for r in bt["tabla"] if r["modelo"] == modelo)
        amp = Z_80 * rmse * np.sqrt(np.arange(1, horizonte + 1))
        pron = [
            {"ventana": _etiqueta(anios[-1] + i + 1), "pronostico": round(float(v)),
             "lim_inf": round(float(max(v - a, 0))), "lim_sup": round(float(v + a))}
            for i, (v, a) in enumerate(zip(f, amp))
        ]
        variacion = (f[0] - y[-1]) / y[-1] * 100 if y[-1] > 0 else None
        tendencia = "estable"
        if variacion is not None and variacion > 5:
            tendencia = "sube"
        elif variacion is not None and variacion < -5:
            tendencia = "baja"
        return {
            "serie_id": serie_id,
            "grupo": s["grupo"],
            "nombre": s["nombre"],
            "modelo": modelo,
            "mejor_modelo": bt["mejor"],
            "historico": [{"ventana": v, "valor": int(x)} for v, x in zip(d["ventanas"], s["valores"])],
            "ventanas_test": d["ventanas"][-N_TEST:],
            "backtesting": bt["tabla"],
            "pronostico": pron,
            "variacion_pct": round(float(variacion), 1) if variacion is not None else None,
            "tendencia": tendencia,
        }


tourism_forecast_service = TourismForecastService()
