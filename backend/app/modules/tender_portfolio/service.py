"""Servicio del módulo 02: portafolio de concursos públicos del OECE.

Flujo (todo determinístico, sin IA generativa):
    concursos vigentes OECE -> filtro duro -> difuso #1 compatibilidad (por concurso)
    -> Top-N candidatos -> algoritmo genético ⇄ difuso #2 riesgo (por portafolio)
    -> portafolio recomendado + explicación.

Los datos se cargan una sola vez al arrancar la API (caché parquet de la descarga masiva del
OECE si existe; si no, la muestra de respaldo incluida en backend/data/tender_portfolio).
"""

from __future__ import annotations

import math
import threading
import time
from typing import Any

import numpy as np
import pandas as pd

from app.modules.tender_portfolio.core import compatibilidad as CO
from app.modules.tender_portfolio.core import explicacion, filtro, oece, perfil
from app.modules.tender_portfolio.core import portafolio_ag as PA
from app.modules.tender_portfolio.core import riesgo as R
from app.modules.tender_portfolio.core.difuso import regla_texto

LAMBDAS_BASE = {"recursos": 1.0, "fechas": 0.3, "ventana": 0.2}
MAX_COMBINACIONES_EXHAUSTIVO = 20_000
MIN_CANDIDATOS = 3


def _safe(value: Any) -> Any:
    """Convierte tipos de numpy/pandas a JSON nativo (NaN/NaT -> None)."""
    if isinstance(value, dict):
        return {str(k): _safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(v) for v in value]
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        ts = pd.Timestamp(value)
        return None if pd.isna(ts) else ts.date().isoformat()
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (float, np.floating)):
        number = float(value)
        return None if math.isnan(number) or math.isinf(number) else number
    if value is pd.NaT:
        return None
    return value


def _describir_sistema(modulo) -> dict[str, Any]:
    return {
        "variables": [
            {
                "nombre": nombre,
                "descripcion": modulo.DESCRIPCION[nombre],
                "universo": list(modulo.UNIVERSOS[nombre]),
                "terminos": {t: list(p) for t, p in terminos.items()},
            }
            for nombre, terminos in modulo.VARIABLES.items()
        ],
        "salida": {t: list(p) for t, p in modulo.SALIDA.items()},
        "reglas": [regla_texto(ant, cons) for ant, cons in modulo.REGLAS],
    }


def _regla(activa: tuple | None, salida: str) -> dict[str, Any] | None:
    if not activa:
        return None
    ant, cons, peso = activa[:3]
    return {"texto": regla_texto(ant, cons, salida=salida), "activacion": round(float(peso), 3)}


class TenderPortfolioService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.df: pd.DataFrame | None = None
        self.fuente: str | None = None
        self.montos_hist: dict | None = None
        self.vigentes: pd.DataFrame | None = None
        self.fecha_ref: pd.Timestamp | None = None
        self.corte: pd.Timestamp | None = None
        self.load_error: str | None = None

    @property
    def is_loaded(self) -> bool:
        return self.vigentes is not None

    def try_load_artifacts(self) -> None:
        try:
            df, fuente = oece.cargar_bulk()
            vig, fecha_ref, corte, _retro = oece.concursos_vigentes(df)
        except Exception as exc:  # sin datos: la API sigue viva y lo informa en /status
            self.load_error = str(exc)
            return
        self.df, self.fuente = df, fuente
        self.montos_hist = oece.tabla_montos_historicos(df)
        self.vigentes, self.fecha_ref, self.corte = vig, fecha_ref, corte
        self.load_error = None

    # ------------------------------------------------------------------ status
    def status(self) -> dict[str, Any]:
        empresas = [
            {"nombre": nombre, "ficha": _safe(ficha)} for nombre, ficha in perfil.EMPRESAS.items()
        ]
        dataset = None
        if self.is_loaded:
            dataset = {
                "fuente": self.fuente,
                "procesos": int(len(self.df)),
                "vigentes": int(len(self.vigentes)),
                "fecha_referencia": _safe(self.fecha_ref),
                "fecha_corte": _safe(self.corte),
            }
        return {
            "loaded": self.is_loaded,
            "error": self.load_error,
            "dataset": dataset,
            "empresas": empresas,
            "categorias": perfil.CATEGORIAS,
            "departamentos": perfil.DEPARTAMENTOS,
            "ag_defecto": PA.AG_DEFECTO,
            "compatibilidad": _describir_sistema(CO),
            "riesgo": _describir_sistema(R),
        }

    # ---------------------------------------------------------------- optimize
    def optimize(self, ficha: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
        if not self.is_loaded:
            raise RuntimeError(self.load_error or "Los datos del OECE no están cargados.")

        errores = perfil.validar(ficha)
        if errores:
            raise ValueError(" ".join(errores))
        ficha = {**ficha, "ventana_disponible": tuple(ficha["ventana_disponible"])}

        inicio = time.perf_counter()
        fecha_ref = self.fecha_ref
        factibles, embudo = filtro.aplicar(self.vigentes, ficha, self.montos_hist)
        embudo_out = [{"etapa": e, "quedan": int(q)} for e, q in embudo.itertuples(index=False)]
        if factibles.empty:
            return {
                "ok": False,
                "mensaje": "Ningún concurso pasa el filtro. Amplía palabras clave, categorías o la capacidad financiera.",
                "embudo": embudo_out,
                "factibles": 0,
            }

        evaluados = CO.evaluar(factibles, ficha, fecha_ref)
        cand = evaluados[evaluados["score"] >= params["umbral"]].head(params["top_n"])
        aviso_umbral = len(cand) < MIN_CANDIDATOS
        if aviso_umbral:
            cand = evaluados.head(params["top_n"])
        reglas_dom = list(cand["regla_dominante"])
        cand = cand.drop(columns=["regla_dominante"]).reset_index(drop=True)
        cand.index = [f"C{i + 1}" for i in range(len(cand))]

        lambdas = {**LAMBDAS_BASE, "riesgo": params["lambda_riesgo"]}
        forma, pen = params["forma"], params["penalidades"]
        ag_params = {
            "poblacion": params["poblacion"],
            "generaciones": params["generaciones"],
            "p_mut": params.get("p_mut"),
        }

        with self._lock:  # el AG usa su propio RNG con semilla; el lock evita picos de CPU en paralelo
            ctx = PA.construir_contexto(cand, ficha, fecha_ref)
            fit = PA.Evaluador(ctx, lambdas, forma, pen)
            res = PA.algoritmo_genetico(ctx, fit, ag_params)
            combinaciones = PA.n_combinaciones(ctx)
            exhaustivo = None
            if combinaciones <= MAX_COMBINACIONES_EXHAUSTIVO:
                t0 = time.perf_counter()
                xe, fe, n_eval = PA.exhaustivo(ctx, PA.Evaluador(ctx, lambdas, forma, pen))
                exhaustivo = {
                    "fitness": round(float(fe), 2),
                    "evaluados": int(n_eval),
                    "seleccion": [cid for cid, v in zip(cand.index, xe) if v],
                    # Por fitness y no por cromosoma: puede haber empates entre portafolios distintos.
                    "coincide_con_ag": bool(abs(float(fe) - float(res["ranking"][0][1])) < 1e-6),
                    "tiempo_s": round(time.perf_counter() - t0, 2),
                }
            valores = [0, 0.5, 1, 2, 3, 4, 6] if forma == "resta" else [0, 0.25, 0.5, 1, 1.5, 2, 3]
            barrido = PA.barrido_lambda(ctx, LAMBDAS_BASE, valores, forma, pen, ag_params)

        xb, fb = res["ranking"][0]
        riesgo_det = R.riesgo(xb, ctx, detalle=True)
        ks, curva = R.curva_por_cantidad(ficha["capacidad_operativa"])

        candidatos = []
        for (cid, fila), regla in zip(cand.iterrows(), reglas_dom):
            candidatos.append(
                {
                    "id": cid,
                    "ocid": fila["ocid"],
                    "descripcion": fila["descripcion"] or fila["titulo"],
                    "entidad": fila["entidad"],
                    "departamento": fila["departamento"],
                    "categoria": fila["categoria"],
                    "metodo": fila["metodo"],
                    "monto_pen": fila["monto_pen"],
                    "monto_estimado": bool(fila["monto_estimado"]),
                    "cierre_est": fila["cierre_est"],
                    "personal_req": fila["personal_req"],
                    "score": fila["score"],
                    "lectura": fila["lectura"],
                    "entradas": {k: round(float(fila[k]), 3) for k in CO.ENTRADAS},
                    "regla_dominante": _regla(regla, "compatibilidad"),
                    "seleccionado": bool(xb[cand.index.get_loc(cid)]),
                }
            )

        top_ranking = [
            {
                "seleccion": [cid for cid, v in zip(cand.index, x) if v],
                "fitness": round(float(f), 2),
                "riesgo": round(R.riesgo(x, ctx), 1),
            }
            for x, f in res["ranking"][:5]
        ]

        resultado = {
            "ok": True,
            "fecha_referencia": fecha_ref,
            "embudo": embudo_out,
            "factibles": int(len(factibles)),
            "aviso_umbral": aviso_umbral,
            "candidatos": candidatos,
            "portafolio": {
                "seleccion": [cid for cid, v in zip(cand.index, xb) if v],
                "n_licitaciones": int(xb.sum()),
                "suma_compatibilidad": round(float(ctx["s"] @ xb), 1),
                "monto_total": float(ctx["monto"] @ xb),
                "costo_postulacion": float(ctx["costo"] @ xb),
                "personal_total": float(ctx["pers"] @ xb),
                "fitness": round(float(fb), 2),
                "riesgo": round(float(riesgo_det["valor"]), 1),
                "nivel_riesgo": R.nivel(riesgo_det["valor"]),
                "entradas_riesgo": {k: round(float(v), 3) for k, v in riesgo_det["entradas"].items()},
                "reglas_riesgo": [
                    _regla(a, "riesgo") for a in riesgo_det.get("activas", [])[:5]
                ],
                "descomposicion": {k: round(float(v), 2) for k, v in fit.descomposicion(xb).items()},
            },
            "ag": {
                "generaciones": int(res["generaciones"]),
                "evaluaciones": int(res["evaluaciones"]),
                "espacio_busqueda": int(combinaciones),
                "historial": res["hist"],
                "ranking": top_ranking,
            },
            "exhaustivo": exhaustivo,
            "barrido_lambda": [
                {
                    "lambda": float(fila["λ riesgo"]),
                    "n_licitaciones": int(fila["nº licitaciones"]),
                    "suma_compatibilidad": float(fila["Σ compatibilidad"]),
                    "riesgo": float(fila["riesgo difuso"]),
                    "fitness": float(fila["fitness"]),
                }
                for _, fila in barrido.iterrows()
            ],
            "curva_riesgo": [{"k": int(k), "riesgo": round(float(v), 1)} for k, v in zip(ks, curva)],
            "explicacion": explicacion.texto(xb, cand, ctx, fit, ficha),
            "tiempo_s": round(time.perf_counter() - inicio, 2),
        }
        return _safe(resultado)


tender_portfolio_service = TenderPortfolioService()
