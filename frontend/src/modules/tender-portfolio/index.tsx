import { useEffect, useRef, useState, type ReactNode } from "react";
import { Loader2, Play } from "lucide-react";
import {
  getTenderStatus,
  optimizeTenders,
  type FuzzySystem,
  type TenderCategory,
  type TenderOptimizeResponse,
  type TenderParams,
  type TenderProfile,
  type TenderStatus,
} from "../../api/client";
import "./tenderPortfolio.css";

type Tab = "resultado" | "concursos" | "ag" | "riesgo" | "reglas";

const TABS: Array<{ id: Tab; label: string }> = [
  { id: "resultado", label: "Resultado" },
  { id: "concursos", label: "Concursos y compatibilidad" },
  { id: "ag", label: "Algoritmo genético" },
  { id: "riesgo", label: "Riesgo del portafolio" },
  { id: "reglas", label: "Sistemas difusos" },
];

const DEFAULT_PARAMS: TenderParams = {
  lambda_riesgo: 1,
  forma: "descuento",
  penalidades: false,
  umbral: 60,
  top_n: 15,
  poblacion: 80,
  generaciones: 150,
};

const RISK_LABELS: Record<string, string> = {
  cantidad: "Cantidad / capacidad operativa",
  capital: "Capital comprometido",
  personal: "Personal requerido",
  fechas: "Choque de cierres",
};

const soles = new Intl.NumberFormat("es-PE", {
  style: "currency",
  currency: "PEN",
  maximumFractionDigits: 0,
});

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

function riskClass(level: string): string {
  if (level === "bajo") return "is-low";
  if (level === "medio") return "is-mid";
  return "is-high";
}

/** Markdown mínimo de la explicación: **negrita**, *cursiva* y viñetas. */
function renderInline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g).map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**")) return <b key={index}>{part.slice(2, -2)}</b>;
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <i key={index}>{part.slice(1, -1)}</i>;
    }
    return part;
  });
}

function Explanation({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  let items: string[] = [];
  const flush = () => {
    if (items.length) {
      blocks.push(
        <ul key={`ul-${blocks.length}`}>
          {items.map((item, i) => (
            <li key={i}>{renderInline(item)}</li>
          ))}
        </ul>,
      );
      items = [];
    }
  };
  text.split("\n").forEach((line) => {
    const trimmed = line.trim();
    if (trimmed.startsWith("- ")) {
      items.push(trimmed.slice(2));
      return;
    }
    flush();
    if (trimmed) blocks.push(<p key={`p-${blocks.length}`}>{renderInline(trimmed)}</p>);
  });
  flush();
  return <div className="tp-explanation">{blocks}</div>;
}

export default function TenderPortfolio() {
  const [status, setStatus] = useState<TenderStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getTenderStatus(controller.signal)
      .then(setStatus)
      .catch((error: unknown) => {
        if (!isAbort(error)) setLoadError(humanError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  if (loading) {
    return (
      <section className="tp">
        <p className="tp-muted">Cargando módulo de concursos…</p>
      </section>
    );
  }

  if (!status) {
    return (
      <section className="tp">
        <h1 className="tp-title">Portafolio inteligente de concursos públicos</h1>
        <p className="tp-alert" role="alert">
          {loadError ?? "No se pudo cargar el módulo."}
        </p>
      </section>
    );
  }

  return <Workspace status={status} />;
}

function Workspace({ status }: { status: TenderStatus }) {
  const [companyIndex, setCompanyIndex] = useState(0);
  const [profile, setProfile] = useState<TenderProfile>(status.empresas[0].ficha);
  const [keywordsText, setKeywordsText] = useState(status.empresas[0].ficha.rubro_keywords.join("\n"));
  const [coverageText, setCoverageText] = useState(
    status.empresas[0].ficha.departamentos_cobertura.join(", "),
  );
  const [params, setParams] = useState<TenderParams>(DEFAULT_PARAMS);
  const [result, setResult] = useState<TenderOptimizeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [tab, setTab] = useState<Tab>("resultado");
  const requestRef = useRef<AbortController | null>(null);

  useEffect(() => () => requestRef.current?.abort(), []);

  function loadCompany(index: number) {
    const ficha = status.empresas[index].ficha;
    setCompanyIndex(index);
    setProfile(ficha);
    setKeywordsText(ficha.rubro_keywords.join("\n"));
    setCoverageText(ficha.departamentos_cobertura.join(", "));
  }

  function update<K extends keyof TenderProfile>(key: K, value: TenderProfile[K]) {
    setProfile((current) => ({ ...current, [key]: value }));
  }

  function toggleCategory(category: TenderCategory) {
    setProfile((current) => ({
      ...current,
      categorias: current.categorias.includes(category)
        ? current.categorias.filter((c) => c !== category)
        : [...current.categorias, category],
    }));
  }

  async function run() {
    requestRef.current?.abort();
    const controller = new AbortController();
    requestRef.current = controller;
    setRunning(true);
    setError(null);
    const ficha: TenderProfile = {
      ...profile,
      rubro_keywords: keywordsText.split("\n").map((k) => k.trim()).filter(Boolean),
      departamentos_cobertura: coverageText.split(",").map((d) => d.trim().toUpperCase()).filter(Boolean),
    };
    try {
      const response = await optimizeTenders({ ficha, params }, controller.signal);
      if (!controller.signal.aborted) {
        setResult(response);
        setTab("resultado");
      }
    } catch (requestError) {
      if (!controller.signal.aborted && !isAbort(requestError)) setError(humanError(requestError));
    } finally {
      if (!controller.signal.aborted) setRunning(false);
    }
  }

  const dataset = status.dataset;

  return (
    <section className="tp">
      <header className="tp-header">
        <div>
          <h1 className="tp-title">Portafolio inteligente de concursos públicos</h1>
          <p className="tp-subtitle">
            Recomienda a qué licitaciones del OECE postular: lógica difusa de compatibilidad por concurso y
            un algoritmo genético que elige la combinación, con un segundo sistema difuso de riesgo en el
            fitness.
          </p>
        </div>
        <span className={status.loaded ? "tp-badge" : "tp-badge is-idle"}>
          {status.loaded ? "DATOS OECE CARGADOS" : "SIN DATOS"}
        </span>
      </header>

      {dataset ? (
        <p className="tp-source mono">
          {dataset.fuente} · {dataset.procesos.toLocaleString("es-PE")} procesos ·{" "}
          {dataset.vigentes.toLocaleString("es-PE")} vigentes · referencia {dataset.fecha_referencia}
        </p>
      ) : (
        <p className="tp-alert" role="alert">
          {status.error ?? "No hay datos del OECE."}
        </p>
      )}

      <div className="tp-layout">
        <aside className="tp-panel tp-form">
          <h2 className="tp-section-title">Empresa</h2>
          <label className="tp-field">
            <span>Perfil de ejemplo</span>
            <select value={companyIndex} onChange={(e) => loadCompany(Number(e.target.value))}>
              {status.empresas.map((empresa, index) => (
                <option key={empresa.nombre} value={index}>
                  {empresa.nombre}
                </option>
              ))}
            </select>
          </label>
          <label className="tp-field">
            <span>Palabras clave del rubro (una por línea)</span>
            <textarea rows={6} value={keywordsText} onChange={(e) => setKeywordsText(e.target.value)} />
          </label>
          <fieldset className="tp-field">
            <span>Categorías</span>
            <div className="tp-checks">
              {(Object.keys(status.categorias) as TenderCategory[]).map((category) => (
                <label key={category} className="tp-check">
                  <input
                    type="checkbox"
                    checked={profile.categorias.includes(category)}
                    onChange={() => toggleCategory(category)}
                  />
                  {status.categorias[category]}
                </label>
              ))}
            </div>
          </fieldset>
          <div className="tp-grid2">
            <NumberField label="Capacidad financiera (S/)" value={profile.capacidad_financiera} step={50000}
              onChange={(v) => update("capacidad_financiera", v)} />
            <NumberField label="Monto mínimo de interés (S/)" value={profile.monto_minimo_interes} step={5000}
              onChange={(v) => update("monto_minimo_interes", v)} />
            <NumberField label="Presupuesto de postulaciones (S/)" value={profile.presupuesto_postulaciones}
              step={5000} onChange={(v) => update("presupuesto_postulaciones", v)} />
            <NumberField label="Años de experiencia" value={profile.experiencia_anios}
              onChange={(v) => update("experiencia_anios", v)} />
            <NumberField label="Personal disponible" value={profile.personal_disponible}
              onChange={(v) => update("personal_disponible", Math.round(v))} />
            <NumberField label="Proyectos simultáneos" value={profile.capacidad_operativa}
              onChange={(v) => update("capacidad_operativa", Math.round(v))} />
          </div>
          <div className="tp-grid2">
            <label className="tp-field">
              <span>Departamento base</span>
              <select value={profile.departamento_base} onChange={(e) => update("departamento_base", e.target.value)}>
                {status.departamentos.map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
            </label>
            <label className="tp-field">
              <span>Cobertura</span>
              <select value={profile.cobertura}
                onChange={(e) => update("cobertura", e.target.value as TenderProfile["cobertura"])}>
                <option value="nacional">Nacional</option>
                <option value="regional">Regional</option>
              </select>
            </label>
          </div>
          <label className="tp-field">
            <span>Departamentos de cobertura (separados por coma)</span>
            <input value={coverageText} onChange={(e) => setCoverageText(e.target.value)} />
          </label>

          <h2 className="tp-section-title tp-gap">Modelo</h2>
          <label className="tp-field">
            <span>
              λ aversión al riesgo <b className="mono">{params.lambda_riesgo.toFixed(2)}</b>
            </span>
            <input type="range" min={0} max={params.forma === "resta" ? 6 : 3} step={0.25}
              value={params.lambda_riesgo}
              onChange={(e) => setParams({ ...params, lambda_riesgo: Number(e.target.value) })} />
          </label>
          <div className="tp-grid2">
            <label className="tp-field">
              <span>Riesgo en el fitness</span>
              <select value={params.forma} onChange={(e) => {
                const forma = e.target.value as TenderParams["forma"];
                setParams({ ...params, forma, lambda_riesgo: Math.min(params.lambda_riesgo, forma === "resta" ? 6 : 3) });
              }}>
                <option value="descuento">Descuento Σs·(1−R/100)^λ</option>
                <option value="resta">Resta Σs − λ·R</option>
              </select>
            </label>
            <NumberField label="Umbral de compatibilidad" value={params.umbral} min={0} max={90}
              onChange={(v) => setParams({ ...params, umbral: v })} />
            <NumberField label="Top-N candidatos" value={params.top_n} min={5} max={25}
              onChange={(v) => setParams({ ...params, top_n: Math.round(v) })} />
            <NumberField label="Población del AG" value={params.poblacion} min={20} max={200} step={10}
              onChange={(v) => setParams({ ...params, poblacion: Math.round(v) })} />
            <NumberField label="Generaciones máx." value={params.generaciones} min={20} max={400} step={10}
              onChange={(v) => setParams({ ...params, generaciones: Math.round(v) })} />
          </div>
          <label className="tp-check">
            <input type="checkbox" checked={params.penalidades}
              onChange={(e) => setParams({ ...params, penalidades: e.target.checked })} />
            Penalidades clásicas (recursos, fechas, ventana)
          </label>

          <button type="button" className="tp-primary" onClick={run} disabled={running || !status.loaded}>
            {running ? <Loader2 size={16} className="spin" aria-hidden /> : <Play size={16} aria-hidden />}
            {running ? "Optimizando…" : "Optimizar portafolio"}
          </button>
          {error ? <p className="tp-alert" role="alert">{error}</p> : null}
        </aside>

        <div className="tp-results">
          {!result ? (
            <div className="tp-callout">
              <b>Elige un perfil de empresa y pulsa «Optimizar portafolio».</b> El sistema filtra los concursos
              vigentes, puntúa cada uno con lógica difusa y el algoritmo genético arma la mejor combinación.
            </div>
          ) : !result.ok ? (
            <div className="tp-stack">
              <p className="tp-alert" role="alert">{result.mensaje}</p>
              <Funnel stages={result.embudo} />
            </div>
          ) : (
            <>
              <div className="tp-tabs" role="tablist" aria-label="Vistas del resultado">
                {TABS.map((item) => (
                  <button key={item.id} type="button" role="tab" aria-selected={tab === item.id}
                    className={tab === item.id ? "tp-tab is-active" : "tp-tab"} onClick={() => setTab(item.id)}>
                    {item.label}
                  </button>
                ))}
              </div>
              {tab === "resultado" ? <ResultTab result={result} /> : null}
              {tab === "concursos" ? <TendersTab result={result} /> : null}
              {tab === "ag" ? <GeneticTab result={result} /> : null}
              {tab === "riesgo" ? <RiskTab result={result} /> : null}
              {tab === "reglas" ? (
                <div className="tp-stack">
                  <FuzzyRules title="Difuso #1 · Compatibilidad empresa-concurso" system={status.compatibilidad} />
                  <FuzzyRules title="Difuso #2 · Riesgo del portafolio" system={status.riesgo} />
                </div>
              ) : null}
            </>
          )}
        </div>
      </div>
    </section>
  );
}

function NumberField(props: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  step?: number;
  min?: number;
  max?: number;
}) {
  return (
    <label className="tp-field">
      <span>{props.label}</span>
      <input type="number" value={props.value} step={props.step ?? 1} min={props.min ?? 0} max={props.max}
        onChange={(e) => props.onChange(Number(e.target.value))} />
    </label>
  );
}

function Kpi({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div className={`tp-kpi ${tone ?? ""}`}>
      <span>{label}</span>
      <b className="mono">{value}</b>
    </div>
  );
}

function ResultTab({ result }: { result: TenderOptimizeResponse }) {
  const p = result.portafolio!;
  const selected = (result.candidatos ?? []).filter((c) => c.seleccionado);
  return (
    <div className="tp-stack">
      <div className="tp-kpis">
        <Kpi label="Licitaciones" value={String(p.n_licitaciones)} />
        <Kpi label="Σ compatibilidad" value={p.suma_compatibilidad.toFixed(0)} />
        <Kpi label="Riesgo difuso" value={`${p.riesgo.toFixed(0)}/100 · ${p.nivel_riesgo}`}
          tone={riskClass(p.nivel_riesgo)} />
        <Kpi label="Monto total" value={soles.format(p.monto_total)} />
        <Kpi label="Costo de postular" value={soles.format(p.costo_postulacion)} />
        <Kpi label="Fitness" value={p.fitness.toFixed(1)} />
      </div>

      <div className="tp-panel">
        <h2 className="tp-section-title">Portafolio recomendado</h2>
        <div className="tp-table-wrap">
          <table className="tp-table">
            <thead>
              <tr>
                <th>ID</th><th>Concurso</th><th>Entidad</th><th>Dpto.</th><th>Monto</th><th>Cierre est.</th>
                <th>Compat.</th>
              </tr>
            </thead>
            <tbody>
              {selected.map((c) => (
                <tr key={c.id}>
                  <td className="mono">{c.id}</td>
                  <td className="tp-desc" title={c.descripcion}>{c.descripcion}</td>
                  <td>{c.entidad}</td>
                  <td>{c.departamento}</td>
                  <td className="mono">
                    {soles.format(c.monto_pen)}
                    {c.monto_estimado ? <small className="tp-est"> est.</small> : null}
                  </td>
                  <td className="mono">{c.cierre_est ?? "—"}</td>
                  <td><ScoreBar value={c.score} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="tp-two-cols">
        <div className="tp-panel">
          <h2 className="tp-section-title">Explicación</h2>
          <Explanation text={result.explicacion ?? ""} />
        </div>
        <div className="tp-panel">
          <h2 className="tp-section-title">Composición del fitness</h2>
          {Object.entries(p.descomposicion).map(([name, value]) => (
            <div key={name} className="tp-row">
              <span>{name}</span>
              <b className={value < 0 ? "mono tp-neg" : "mono"}>{value.toFixed(1)}</b>
            </div>
          ))}
          <p className="tp-caption">
            Calculado en {result.tiempo_s?.toFixed(2)} s · fecha de referencia {result.fecha_referencia}.
          </p>
        </div>
      </div>
    </div>
  );
}

function ScoreBar({ value }: { value: number }) {
  return (
    <span className="tp-score">
      <span className="tp-score-track"><span style={{ width: `${Math.min(100, value)}%` }} /></span>
      <b className="mono">{value.toFixed(0)}</b>
    </span>
  );
}

function Funnel({ stages }: { stages: Array<{ etapa: string; quedan: number }> }) {
  const max = Math.max(1, ...stages.map((s) => s.quedan));
  return (
    <div className="tp-panel">
      <h2 className="tp-section-title">Embudo del filtro duro</h2>
      {stages.map((stage) => (
        <div key={stage.etapa} className="tp-funnel-row">
          <span>{stage.etapa}</span>
          <span className="tp-funnel-bar"><span style={{ width: `${(stage.quedan / max) * 100}%` }} /></span>
          <b className="mono">{stage.quedan.toLocaleString("es-PE")}</b>
        </div>
      ))}
    </div>
  );
}

function TendersTab({ result }: { result: TenderOptimizeResponse }) {
  const candidates = result.candidatos ?? [];
  return (
    <div className="tp-stack">
      <Funnel stages={result.embudo} />
      {result.aviso_umbral ? (
        <div className="tp-callout">
          Menos de 3 concursos superan el umbral: se tomaron los mejores {candidates.length} sin umbral.
        </div>
      ) : null}
      <div className="tp-panel">
        <h2 className="tp-section-title">
          {result.factibles} factibles · {candidates.length} candidatos para el AG
        </h2>
        <div className="tp-table-wrap">
          <table className="tp-table">
            <thead>
              <tr>
                <th>ID</th><th>Concurso</th><th>Monto</th><th>Afinidad</th><th>Experiencia</th><th>Plazo (d)</th>
                <th>Ubicación</th><th>Compatibilidad</th><th>Regla dominante</th>
              </tr>
            </thead>
            <tbody>
              {candidates.map((c) => (
                <tr key={c.id} className={c.seleccionado ? "is-selected" : undefined}>
                  <td className="mono">{c.id}{c.seleccionado ? " ✓" : ""}</td>
                  <td className="tp-desc" title={`${c.descripcion} — ${c.entidad}`}>{c.descripcion}</td>
                  <td className="mono">{soles.format(c.monto_pen)}</td>
                  <td className="mono">{c.entradas.tecnica.toFixed(2)}</td>
                  <td className="mono">{c.entradas.experiencia.toFixed(2)}</td>
                  <td className="mono">{c.entradas.plazo.toFixed(0)}</td>
                  <td className="mono">{c.entradas.ubicacion.toFixed(2)}</td>
                  <td><ScoreBar value={c.score} /> <small className="tp-muted">{c.lectura}</small></td>
                  <td className="tp-rule">{c.regla_dominante?.texto ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

/** Gráfico de líneas SVG simple (sin dependencias). */
function LineChart(props: {
  series: Array<{ name: string; values: number[]; color: string }>;
  xLabels?: Array<string | number>;
  height?: number;
  yMax?: number;
}) {
  const width = 560;
  const height = props.height ?? 200;
  const pad = { l: 40, r: 10, t: 10, b: 24 };
  const n = Math.max(...props.series.map((s) => s.values.length));
  const all = props.series.flatMap((s) => s.values);
  const yMax = props.yMax ?? Math.max(1, ...all);
  const yMin = Math.min(0, ...all);
  const x = (i: number) => pad.l + (n <= 1 ? 0 : (i / (n - 1)) * (width - pad.l - pad.r));
  const y = (v: number) => pad.t + (1 - (v - yMin) / (yMax - yMin || 1)) * (height - pad.t - pad.b);
  const ticks = [yMin, (yMin + yMax) / 2, yMax];
  return (
    <figure className="tp-chart">
      <svg viewBox={`0 0 ${width} ${height}`} role="img">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={pad.l} x2={width - pad.r} y1={y(t)} y2={y(t)} className="tp-grid-line" />
            <text x={pad.l - 6} y={y(t) + 4} textAnchor="end" className="tp-axis">{t.toFixed(0)}</text>
          </g>
        ))}
        {props.xLabels?.map((label, i) => (
          <text key={i} x={x(i)} y={height - 6} textAnchor="middle" className="tp-axis">{label}</text>
        ))}
        {props.series.map((s) => (
          <polyline key={s.name} fill="none" stroke={s.color} strokeWidth={2}
            points={s.values.map((v, i) => `${x(i)},${y(v)}`).join(" ")} />
        ))}
      </svg>
      <figcaption className="tp-legend">
        {props.series.map((s) => (
          <span key={s.name}><i style={{ background: s.color }} />{s.name}</span>
        ))}
      </figcaption>
    </figure>
  );
}

function GeneticTab({ result }: { result: TenderOptimizeResponse }) {
  const ag = result.ag!;
  const ex = result.exhaustivo;
  const p = result.portafolio!;
  const gap = ex ? ((ex.fitness - p.fitness) / Math.max(1e-9, Math.abs(ex.fitness))) * 100 : 0;
  return (
    <div className="tp-stack">
      <div className="tp-kpis">
        <Kpi label="Generaciones" value={String(ag.generaciones)} />
        <Kpi label="Portafolios evaluados" value={ag.evaluaciones.toLocaleString("es-PE")} />
        <Kpi label="Espacio de búsqueda" value={ag.espacio_busqueda.toLocaleString("es-PE")} />
      </div>
      <div className="tp-two-cols">
        <div className="tp-panel">
          <h2 className="tp-section-title">Convergencia del fitness</h2>
          <LineChart series={[
            { name: "Mejor", values: ag.historial.mejor, color: "#f59e0b" },
            { name: "Media de la población", values: ag.historial.media, color: "#9aa3b2" },
          ]} />
        </div>
        <div className="tp-panel">
          <h2 className="tp-section-title">AG frente a búsqueda exhaustiva</h2>
          {ex ? (
            <>
              <div className="tp-row"><span>Fitness AG</span><b className="mono">{p.fitness.toFixed(2)}</b></div>
              <div className="tp-row"><span>Óptimo exhaustivo</span><b className="mono">{ex.fitness.toFixed(2)}</b></div>
              <div className="tp-row"><span>Brecha</span><b className="mono">{gap.toFixed(2)} %</b></div>
              <div className="tp-row"><span>Combinaciones evaluadas</span><b className="mono">{ex.evaluados.toLocaleString("es-PE")}</b></div>
              <div className="tp-row"><span>Selección óptima</span><b className="mono">{ex.seleccion.join(", ")}</b></div>
              <p className="tp-caption">
                {ex.coincide_con_ag
                  ? "El AG encontró el óptimo global evaluando solo una fracción de las combinaciones."
                  : "El AG quedó cerca del óptimo; más generaciones o población reducen la brecha."}
              </p>
            </>
          ) : (
            <p className="tp-caption">
              El espacio de búsqueda es demasiado grande para la búsqueda exhaustiva: solo el AG es viable.
            </p>
          )}
        </div>
      </div>
      <div className="tp-panel">
        <h2 className="tp-section-title">Barrido de λ (aversión al riesgo)</h2>
        <table className="tp-table">
          <thead>
            <tr><th>λ</th><th>Nº licitaciones</th><th>Σ compatibilidad</th><th>Riesgo</th><th>Fitness</th></tr>
          </thead>
          <tbody>
            {(result.barrido_lambda ?? []).map((row) => (
              <tr key={row.lambda}>
                <td className="mono">{row.lambda}</td>
                <td className="mono">{row.n_licitaciones}</td>
                <td className="mono">{row.suma_compatibilidad.toFixed(1)}</td>
                <td className="mono">{row.riesgo.toFixed(1)}</td>
                <td className="mono">{row.fitness.toFixed(1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="tp-panel">
        <h2 className="tp-section-title">Mejores portafolios de la última generación</h2>
        <table className="tp-table">
          <thead><tr><th>#</th><th>Selección</th><th>Fitness</th><th>Riesgo</th></tr></thead>
          <tbody>
            {ag.ranking.map((row, i) => (
              <tr key={i}>
                <td className="mono">{i + 1}</td>
                <td className="mono">{row.seleccion.join(", ")}</td>
                <td className="mono">{row.fitness.toFixed(1)}</td>
                <td className="mono">{row.riesgo.toFixed(1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function RiskTab({ result }: { result: TenderOptimizeResponse }) {
  const p = result.portafolio!;
  const curve = result.curva_riesgo ?? [];
  return (
    <div className="tp-stack">
      <div className="tp-two-cols">
        <div className="tp-panel">
          <h2 className="tp-section-title">Entradas del riesgo del portafolio elegido</h2>
          {Object.entries(p.entradas_riesgo).map(([name, value]) => {
            const max = name === "fechas" ? 1 : 2;
            return (
              <div key={name} className="tp-funnel-row">
                <span>{RISK_LABELS[name] ?? name}</span>
                <span className="tp-funnel-bar"><span style={{ width: `${(value / max) * 100}%` }} /></span>
                <b className="mono">{name === "fechas" ? value.toFixed(2) : `${(value * 100).toFixed(0)} %`}</b>
              </div>
            );
          })}
          <h3 className="tp-mini-title">Reglas activadas</h3>
          <ul className="tp-rules">
            {p.reglas_riesgo.map((rule, i) =>
              rule ? (
                <li key={i}>
                  <span>{rule.texto}</span>
                  <b className="mono">{rule.activacion.toFixed(2)}</b>
                </li>
              ) : null,
            )}
          </ul>
        </div>
        <div className="tp-panel">
          <h2 className="tp-section-title">Riesgo frente al nº de licitaciones</h2>
          <LineChart
            series={[{ name: "Riesgo difuso (0-100)", values: curve.map((c) => c.riesgo), color: "#f87171" }]}
            xLabels={curve.map((c) => c.k)}
            yMax={100}
          />
          <p className="tp-caption">
            Cada licitación extra suma capital y personal; al superar la capacidad operativa el término
            EXCESIVA lleva el riesgo a CRÍTICO.
          </p>
        </div>
      </div>
    </div>
  );
}

function FuzzyRules({ title, system }: { title: string; system: FuzzySystem }) {
  return (
    <div className="tp-panel">
      <h2 className="tp-section-title">{title}</h2>
      <div className="tp-two-cols">
        <div>
          <h3 className="tp-mini-title">Variables de entrada</h3>
          <ul className="tp-vars">
            {system.variables.map((v) => (
              <li key={v.nombre}>
                <b className="mono">{v.nombre}</b> [{v.universo.join(" – ")}] · {v.descripcion}
                <small className="tp-muted"> ({Object.keys(v.terminos).join(", ")})</small>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3 className="tp-mini-title">Base de reglas ({system.reglas.length})</h3>
          <ol className="tp-rule-list">
            {system.reglas.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ol>
        </div>
      </div>
    </div>
  );
}
