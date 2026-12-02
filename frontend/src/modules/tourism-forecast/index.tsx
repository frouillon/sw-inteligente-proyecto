import { useEffect, useMemo, useRef, useState } from "react";
import { Loader2, TrendingDown, TrendingUp, Minus, LineChart } from "lucide-react";
import {
  forecastTourism,
  getTourismStatus,
  type TourismForecast,
  type TourismStatus,
} from "../../api/client";
import "./tourismForecast.css";

const BEST = "";

function isAbort(error: unknown): boolean {
  return error instanceof Error && error.name === "AbortError";
}

function humanError(error: unknown): string {
  if (error instanceof Error) {
    if (error.message === "Failed to fetch" || error.message.includes("NetworkError")) {
      return "No se pudo contactar el servidor. Comprueba que la API esté en el puerto 8000.";
    }
    return error.message;
  }
  return "Ocurrió un error inesperado.";
}

const fmt = (n: number) => n.toLocaleString("es-PE", { maximumFractionDigits: 0 });

export default function TourismForecastModule() {
  const [status, setStatus] = useState<TourismStatus | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [serieId, setSerieId] = useState("Total|Total del foro");
  const [modelo, setModelo] = useState(BEST);
  const [horizonte, setHorizonte] = useState(3);
  const [result, setResult] = useState<TourismForecast | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const reqRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const c = new AbortController();
    getTourismStatus(c.signal)
      .then(setStatus)
      .catch((e: unknown) => {
        if (!isAbort(e)) setStatusError(humanError(e));
      });
    return () => c.abort();
  }, []);

  // recalcula cada vez que cambia la serie, el modelo o el horizonte
  useEffect(() => {
    if (!status) return;
    reqRef.current?.abort();
    const c = new AbortController();
    reqRef.current = c;
    setLoading(true);
    setError(null);
    forecastTourism({ serie_id: serieId, modelo: modelo || null, horizonte }, c.signal)
      .then((r) => {
        if (!c.signal.aborted) setResult(r);
      })
      .catch((e: unknown) => {
        if (!c.signal.aborted && !isAbort(e)) setError(humanError(e));
      })
      .finally(() => {
        if (!c.signal.aborted) setLoading(false);
      });
    return () => c.abort();
  }, [status, serieId, modelo, horizonte]);

  const grupos = useMemo(() => {
    const g: Record<string, TourismStatus["series"]> = {};
    status?.series.forEach((s) => (g[s.grupo] ??= []).push(s));
    return g;
  }, [status]);

  if (statusError) {
    return (
      <section className="tf">
        <h1 className="tf-title">02 · Demanda turística</h1>
        <p className="tf-alert" role="alert">{statusError}</p>
      </section>
    );
  }
  if (!status) {
    return (
      <section className="tf">
        <p className="tf-loading">Cargando módulo de series temporales…</p>
      </section>
    );
  }

  return (
    <section className="tf">
      <header className="tf-header">
        <div>
          <h1 className="tf-title">02 · Pronóstico de demanda turística (series temporales)</h1>
          <p className="tf-subtitle">
            Predice el volumen anual de comentarios del foro TripAdvisor Perú, un termómetro de cuánta información
            buscan los viajeros, para que iPerú, municipalidades y agencias planifiquen contenidos y personal.
            Compara 8 modelos con backtesting y elige el de menor error.
          </p>
        </div>
        <span className="tf-badge">{fmt(status.mensajes_en_ventanas)} MENSAJES · {status.ventanas.length} VENTANAS</span>
      </header>

      <div className="tf-stack">
        <div className="tf-panel tf-controls">
          <div className="tf-field">
            <label htmlFor="tf-serie">Serie</label>
            <select id="tf-serie" value={serieId} onChange={(e) => setSerieId(e.target.value)}>
              {Object.entries(grupos).map(([g, ss]) => (
                <optgroup key={g} label={g}>
                  {ss.map((s) => (
                    <option key={s.id} value={s.id}>{s.nombre} ({fmt(s.total)})</option>
                  ))}
                </optgroup>
              ))}
            </select>
          </div>
          <div className="tf-field">
            <label htmlFor="tf-modelo">Modelo</label>
            <select id="tf-modelo" value={modelo} onChange={(e) => setModelo(e.target.value)}>
              <option value={BEST}>Automático (mejor del backtesting)</option>
              {status.modelos.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </div>
          <div className="tf-field">
            <label htmlFor="tf-h">Horizonte (ventanas)</label>
            <input id="tf-h" type="number" min={1} max={5} value={horizonte}
              onChange={(e) => setHorizonte(Math.min(5, Math.max(1, Number(e.target.value) || 1)))} />
          </div>
          {loading ? <Loader2 className="spin" size={18} aria-label="Calculando" /> : null}
        </div>

        {error ? <p className="tf-alert" role="alert">{error}</p> : null}

        {result ? (
          <>
            <div className="tf-stats">
              <Stat label="Modelo usado" value={result.modelo} />
              <Stat label="Mejor en backtesting" value={result.mejor_modelo} />
              <Stat label={`Último real (${result.historico.at(-1)?.ventana})`} value={fmt(result.historico.at(-1)?.valor ?? 0)} />
              <Stat label={`Pronóstico ${result.pronostico[0].ventana}`} value={fmt(result.pronostico[0].pronostico)} />
              <Stat
                label="Tendencia"
                value={`${result.tendencia.toUpperCase()}${result.variacion_pct !== null ? ` (${result.variacion_pct > 0 ? "+" : ""}${result.variacion_pct}%)` : ""}`}
                icon={result.tendencia === "sube" ? <TrendingUp size={15} /> : result.tendencia === "baja" ? <TrendingDown size={15} /> : <Minus size={15} />}
              />
            </div>

            <div className="tf-panel">
              <h2 className="tf-section-title"><LineChart size={15} aria-hidden /> {result.grupo} · {result.nombre}</h2>
              <Chart result={result} />
              <div className="tf-legend">
                <span><i className="sw hist" /> histórico</span>
                <span><i className="sw bt" /> backtesting (1 paso)</span>
                <span><i className="sw fc" /> pronóstico</span>
                <span><i className="sw band" /> intervalo 80%</span>
                <span><i className="sw covid" /> pandemia (2020/21)</span>
              </div>
            </div>

            <div className="tf-two-cols">
              <div className="tf-panel">
                <h2 className="tf-section-title">Pronóstico</h2>
                <table className="tf-table">
                  <thead><tr><th>Ventana</th><th>Pronóstico</th><th>Límite inf. 80%</th><th>Límite sup. 80%</th></tr></thead>
                  <tbody>
                    {result.pronostico.map((p) => (
                      <tr key={p.ventana}>
                        <td>{p.ventana}</td>
                        <td className="tf-mono">{fmt(p.pronostico)}</td>
                        <td className="tf-mono">{fmt(p.lim_inf)}</td>
                        <td className="tf-mono">{fmt(p.lim_sup)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="tf-panel">
                <h2 className="tf-section-title">Backtesting ({result.ventanas_test.join(", ")})</h2>
                <table className="tf-table">
                  <thead><tr><th>Modelo</th><th>MAE</th><th>RMSE</th><th>sMAPE</th><th>RelMAE</th></tr></thead>
                  <tbody>
                    {result.backtesting.map((r) => (
                      <tr key={r.modelo} className={r.modelo === result.modelo ? "is-active" : undefined}>
                        <td>{r.modelo === result.mejor_modelo ? "★ " : ""}{r.modelo}</td>
                        <td className="tf-mono">{r.mae.toFixed(1)}</td>
                        <td className="tf-mono">{r.rmse.toFixed(1)}</td>
                        <td className="tf-mono">{r.smape_pct.toFixed(1)}%</td>
                        <td className="tf-mono">{r.rel_mae === null ? "-" : r.rel_mae.toFixed(2)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="tf-hint" style={{ marginTop: 8 }}>
                  RelMAE &lt; 1 significa que el modelo le gana al pronóstico ingenuo (repetir el último valor).
                </p>
              </div>
            </div>

            <div className="tf-callout">
              <strong>Datos.</strong> {status.fuente}: {fmt(status.mensajes_crudos)} mensajes crudos, {fmt(status.mensajes_limpios)} tras
              limpieza, {fmt(status.hilos)} hilos. Las fechas vienen como "Hace N años", así que cada punto es una ventana anual
              contada hacia atrás desde la extracción ({status.fecha_extraccion}).
            </div>
          </>
        ) : null}
      </div>
    </section>
  );
}

function Stat({ label, value, icon }: { label: string; value: string; icon?: React.ReactNode }) {
  return (
    <div className="tf-stat">
      <div className="tf-stat-label">{label}</div>
      <div className="tf-stat-value">{icon} {value}</div>
    </div>
  );
}

function Chart({ result }: { result: TourismForecast }) {
  const W = 900, H = 300, P = { l: 52, r: 34, t: 14, b: 36 };
  const labels = [...result.historico.map((h) => h.ventana), ...result.pronostico.map((p) => p.ventana)];
  const nHist = result.historico.length;
  const maxY = Math.max(
    ...result.historico.map((h) => h.valor),
    ...result.pronostico.map((p) => p.lim_sup),
    ...result.backtesting.find((b) => b.modelo === result.modelo)!.predicciones,
    1,
  );
  const x = (i: number) => P.l + (i * (W - P.l - P.r)) / (labels.length - 1);
  const y = (v: number) => H - P.b - (v / maxY) * (H - P.t - P.b);
  const line = (pts: [number, number][]) => pts.map(([i, v], k) => `${k ? "L" : "M"}${x(i)},${y(v)}`).join(" ");

  const hist = result.historico.map((h, i) => [i, h.valor] as [number, number]);
  const last = hist[nHist - 1];
  const fc = [last, ...result.pronostico.map((p, k) => [nHist + k, p.pronostico] as [number, number])];
  const band =
    `M${x(last[0])},${y(last[1])} ` +
    result.pronostico.map((p, k) => `L${x(nHist + k)},${y(p.lim_sup)}`).join(" ") +
    " " +
    [...result.pronostico].reverse().map((p, k) => `L${x(nHist + result.pronostico.length - 1 - k)},${y(p.lim_inf)}`).join(" ") +
    " Z";
  const bt = result.backtesting.find((b) => b.modelo === result.modelo)!.predicciones
    .map((v, k) => [nHist - result.ventanas_test.length + k, v] as [number, number]);
  const covidIdx = labels.indexOf("2020/21");
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => Math.round(maxY * f));
  const step = (W - P.l - P.r) / (labels.length - 1);

  return (
    <svg className="tf-chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Serie histórica y pronóstico">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={P.l} x2={W - P.r} y1={y(t)} y2={y(t)} className="grid" />
          <text x={P.l - 6} y={y(t) + 4} textAnchor="end" className="axis">{fmt(t)}</text>
        </g>
      ))}
      {covidIdx >= 0 ? <rect x={x(covidIdx) - step / 2} y={P.t} width={step} height={H - P.t - P.b} className="covid" /> : null}
      <path d={band} className="band" />
      <path d={line(hist)} className="hist" />
      <path d={line(bt)} className="bt" />
      <path d={line(fc)} className="fc" />
      {hist.map(([i, v]) => <circle key={i} cx={x(i)} cy={y(v)} r={3.5} className="dot-hist" />)}
      {fc.slice(1).map(([i, v]) => <circle key={i} cx={x(i)} cy={y(v)} r={3.5} className="dot-fc" />)}
      {labels.map((l, i) => (
        <text key={l} x={x(i)} y={H - 12} textAnchor="middle" className={i >= nHist ? "axis fut" : "axis"}>{l}</text>
      ))}
    </svg>
  );
}
