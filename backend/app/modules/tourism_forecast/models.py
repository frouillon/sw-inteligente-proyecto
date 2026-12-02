"""Modelos de pronóstico del notebook de series temporales, en numpy/scikit-learn.

Casi todos trabajan en escala log1p para que el pronóstico no salga negativo.
"""

import numpy as np
from sklearn.linear_model import LinearRegression, Ridge

COVID = [2021]  # ventana jul-2020 a jun-2021


def _log(y):
    return np.log1p(np.asarray(y, float))


def _exp(z):
    return np.expm1(np.asarray(z, float))


def m_naive(y, t, h):
    return np.repeat(y[-1], h)


def m_deriva(y, t, h):
    z = _log(y)
    pendiente = (z[-1] - z[0]) / (len(z) - 1)
    return _exp(z[-1] + pendiente * np.arange(1, h + 1))


def m_media_movil(y, t, h, k=3):
    return np.repeat(np.mean(y[-k:]), h)


def _ses(z, a):
    nivel, sse = z[0], 0.0
    for v in z[1:]:
        sse += (v - nivel) ** 2
        nivel = a * v + (1 - a) * nivel
    return sse, nivel


def m_ses(y, t, h):
    z = _log(y)
    a = min(np.linspace(0.05, 1, 20), key=lambda a: _ses(z, a)[0])
    return _exp(np.repeat(_ses(z, a)[1], h))


def _holt(z, a, b, phi):
    nivel, tend, sse = z[0], z[1] - z[0], 0.0
    for v in z[1:]:
        pred = nivel + phi * tend
        sse += (v - pred) ** 2
        nuevo = a * v + (1 - a) * pred
        tend = b * (nuevo - nivel) + (1 - b) * phi * tend
        nivel = nuevo
    return sse, nivel, tend


def m_holt(y, t, h):
    # Holt con tendencia amortiguada; parámetros por grilla (mínimo SSE)
    z = _log(y)
    grilla = [(a, b, p) for a in np.linspace(0.1, 1, 10) for b in np.linspace(0.05, 0.5, 6) for p in (0.8, 0.9, 0.98)]
    a, b, phi = min(grilla, key=lambda g: _holt(z, *g)[0])
    _, nivel, tend = _holt(z, a, b, phi)
    return _exp(nivel + np.cumsum(phi ** np.arange(1, h + 1)) * tend)


def m_ar1(y, t, h):
    # AR(1) con constante sobre log, equivale a un ARIMA(1,0,0)
    z = _log(y)
    reg = LinearRegression().fit(z[:-1].reshape(-1, 1), z[1:])
    out, ultimo = [], z[-1]
    for _ in range(h):
        ultimo = reg.predict([[ultimo]])[0]
        out.append(ultimo)
    return _exp(out)


def m_regresion(y, t, h):
    # tendencia lineal + dummy de la ventana COVID
    t = np.asarray(t, float)
    X = np.column_stack([t, np.isin(t, COVID)])
    reg = LinearRegression().fit(X, _log(y))
    t_fut = t[-1] + np.arange(1, h + 1)
    return _exp(reg.predict(np.column_stack([t_fut, np.zeros(h)])))


def m_ridge(y, t, h, lags=2):
    z = list(_log(y))
    t = list(np.asarray(t, float))
    X = [[z[i - 1], z[i - 2], t[i]] for i in range(lags, len(z))]
    modelo = Ridge(alpha=1.0).fit(X, z[lags:])
    pred = []
    for _ in range(h):
        nuevo = modelo.predict([[z[-1], z[-2], t[-1] + 1]])[0]
        z.append(nuevo)
        t.append(t[-1] + 1)
        pred.append(nuevo)
    return _exp(pred)


MODELOS = {
    "Naive": m_naive,
    "Deriva": m_deriva,
    "Media móvil (3)": m_media_movil,
    "SES": m_ses,
    "Holt amortiguado": m_holt,
    "AR(1)": m_ar1,
    "Regresión con intervención": m_regresion,
    "Ridge autorregresivo": m_ridge,
}


def pronosticar(modelo, y, t, h):
    # si un modelo falla (serie corta o sin variación) se usa el naive
    try:
        f = np.asarray(MODELOS[modelo](np.asarray(y, float), np.asarray(t), h), float)
        if not np.all(np.isfinite(f)):
            raise ValueError
    except Exception:
        f = m_naive(np.asarray(y, float), t, h)
    return np.clip(f, 0, None)
