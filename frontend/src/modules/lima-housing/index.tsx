import { Loader2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  getStatus,
  predictPrice,
  trainModel,
  type PredictInput,
  type PredictResponse,
  type StatusResponse,
} from "../../api/client";
import "./limaHousing.css";

const QUICK_PRESETS: PredictInput[] = [
  {
    district: "SAN ISIDRO",
    property_type: "DEPARTAMENTO",
    area_m2: 120,
    bedrooms: 3,
    bathrooms: 3,
    parking: 2,
    age_years: 8,
  },
  {
    district: "MIRAFLORES",
    property_type: "DEPARTAMENTO",
    area_m2: 95,
    bedrooms: 2,
    bathrooms: 2,
    parking: 1,
    age_years: 12,
  },
  {
    district: "SAN MARTÍN DE PORRES",
    property_type: "DEPARTAMENTO",
    area_m2: 70,
    bedrooms: 3,
    bathrooms: 2,
    parking: 0,
    age_years: 20,
  },
];

const INITIAL_FORM: PredictInput = {
  district: "SAN ISIDRO",
  property_type: "DEPARTAMENTO",
  area_m2: 90,
  bedrooms: 3,
  bathrooms: 2,
  parking: 1,
  age_years: 10,
};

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

function formatGrouped(value: number, digits = 0): string {
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

function formatUsd(value: number, digits = 0): string {
  return `$${formatGrouped(value, digits)}`;
}

function formatPen(value: number): string {
  return `S/ ${formatGrouped(value)}`;
}

function formatDelta(value: number): string {
  const rounded = value.toFixed(1);
  return value > 0 ? `+${rounded}%` : `${rounded}%`;
}

type SliderFieldProps = {
  id: string;
  label: string;
  min: number;
  max: number;
  step: number;
  value: number;
  onChange: (value: number) => void;
};

function SliderField({ id, label, min, max, step, value, onChange }: SliderFieldProps) {
  return (
    <div className="lh-slider">
      <div className="lh-slider-top">
        <label htmlFor={id}>{label}</label>
        <span className="lh-slider-value">{value}</span>
      </div>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </div>
  );
}

export default function LimaHousing() {
  const [status, setStatus] = useState<StatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [trees, setTrees] = useState<100 | 200 | 300>(200);
  const [training, setTraining] = useState(false);
  const [elapsed, setElapsed] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [form, setForm] = useState<PredictInput>(INITIAL_FORM);
  const [prediction, setPrediction] = useState<PredictResponse | null>(null);
  const [predicting, setPredicting] = useState(false);
  const [predictError, setPredictError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    getStatus(controller.signal)
      .then((data) => {
        setStatus(data);
        setLoadError(null);
      })
      .catch((error: unknown) => {
        if (isAbort(error)) {
          return;
        }
        setLoadError(humanError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!status?.is_trained || training) {
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setPredicting(true);
      setPredictError(null);
      predictPrice(form, controller.signal)
        .then((result) => {
          if (!controller.signal.aborted) {
            setPrediction(result);
          }
        })
        .catch((error: unknown) => {
          if (controller.signal.aborted || isAbort(error)) {
            return;
          }
          setPredictError(humanError(error));
        })
        .finally(() => {
          if (!controller.signal.aborted) {
            setPredicting(false);
          }
        });
    }, 90);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [form, status?.is_trained, training]);

  const districtOptions = useMemo(() => {
    const fromStatus = status?.districts ?? [];
    const merged = [...fromStatus];
    for (const preset of QUICK_PRESETS) {
      if (!merged.includes(preset.district)) {
        merged.push(preset.district);
      }
    }
    if (form.district && !merged.includes(form.district)) {
      merged.push(form.district);
    }
    return merged.length > 0 ? merged : QUICK_PRESETS.map((item) => item.district);
  }, [form.district, status]);

  const propertyOptions = useMemo(() => {
    const fromStatus = status?.property_types ?? [];
    const base = fromStatus.length > 0 ? [...fromStatus] : ["DEPARTAMENTO", "CASA"];
    if (form.property_type && !base.includes(form.property_type)) {
      base.push(form.property_type);
    }
    return base;
  }, [form.property_type, status]);

  function updateForm<K extends keyof PredictInput>(key: K, value: PredictInput[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function runTrain() {
    setTraining(true);
    setActionError(null);
    setPrediction(null);
    try {
      const next = await trainModel({ n_estimators: trees, test_size: 0.2 });
      setStatus(next);
      setElapsed(next.training_report?.training_time_sec ?? null);
    } catch (error) {
      setActionError(humanError(error));
    } finally {
      setTraining(false);
    }
  }

  if (loading && !status) {
    return (
      <section className="lh">
        <p className="lh-loading">Cargando estado…</p>
      </section>
    );
  }

  if (!status) {
    return (
      <section className="lh">
        <header className="lh-header">
          <h1>Tasación Inmobiliaria — Lima Metropolitana</h1>
        </header>
        <p className="lh-alert" role="alert">
          {loadError ?? "No se pudo cargar el estado del módulo."}
        </p>
      </section>
    );
  }

  const report = status.training_report;
  const stats = status.dataset_stats;
  const r2Label = report ? report.r2.toFixed(2) : null;
  const maxImportance = report
    ? Math.max(...report.feature_importance.map((item) => item.importance), 0.0001)
    : 1;
  const aboveMarket = (prediction?.delta_vs_district_pct ?? 0) > 0;
  const comparisonScale = prediction
    ? Math.max(prediction.price_per_m2_usd, prediction.district_median_price_m2, 1)
    : 1;
  const valuePct = prediction
    ? Math.min(100, (prediction.price_per_m2_usd / comparisonScale) * 100)
    : 0;
  const medianPct = prediction
    ? Math.min(100, (prediction.district_median_price_m2 / comparisonScale) * 100)
    : 0;

  return (
    <section className="lh">
      <header className="lh-header">
        <h1>Tasación Inmobiliaria — Lima Metropolitana</h1>
        <div className="lh-controls">
          <label className="lh-trees">
            Árboles
            <select
              value={trees}
              disabled={training}
              onChange={(event) => setTrees(Number(event.target.value) as 100 | 200 | 300)}
            >
              <option value={100}>100</option>
              <option value={200}>200</option>
              <option value={300}>300</option>
            </select>
          </label>
          <span className={status.is_trained ? "lh-badge is-ready" : "lh-badge is-idle"}>
            {status.is_trained && r2Label ? `ENTRENADO · R² ${r2Label}` : "SIN ENTRENAR"}
          </span>
          <button type="button" className="lh-primary" onClick={() => void runTrain()} disabled={training}>
            {training ? <Loader2 className="spin" size={16} aria-hidden /> : null}
            <span>{training ? "Entrenando…" : status.is_trained ? "↻ Reentrenar" : "▶ Entrenar Modelo"}</span>
          </button>
          {elapsed !== null && !training ? <span className="lh-elapsed">{elapsed.toFixed(1)}s</span> : null}
        </div>
      </header>
      {actionError ? (
        <p className="lh-alert" role="alert">
          {actionError}
        </p>
      ) : null}

      <div className="lh-columns">
        <section className="lh-panel">
          <h2 className="lh-section-title">Inmueble</h2>
          <div className="lh-quick">
            {QUICK_PRESETS.map((preset) => (
              <button
                key={preset.district}
                type="button"
                className={form.district === preset.district ? "lh-quick-btn is-active" : "lh-quick-btn"}
                onClick={() => setForm(preset)}
              >
                {preset.district}
              </button>
            ))}
          </div>
          <div className="lh-field">
            <label htmlFor="district">Distrito</label>
            <select
              id="district"
              value={form.district}
              onChange={(event) => updateForm("district", event.target.value)}
            >
              {districtOptions.map((district) => (
                <option key={district} value={district}>
                  {district}
                </option>
              ))}
            </select>
          </div>
          <div className="lh-field">
            <label htmlFor="property-type">Tipo de inmueble</label>
            <select
              id="property-type"
              value={form.property_type}
              onChange={(event) => updateForm("property_type", event.target.value)}
            >
              {propertyOptions.map((propertyType) => (
                <option key={propertyType} value={propertyType}>
                  {propertyType}
                </option>
              ))}
            </select>
          </div>
          <SliderField
            id="area"
            label="Área Total (m²)"
            min={20}
            max={400}
            step={1}
            value={form.area_m2}
            onChange={(value) => updateForm("area_m2", value)}
          />
          <SliderField
            id="bedrooms"
            label="Dormitorios"
            min={1}
            max={6}
            step={1}
            value={form.bedrooms}
            onChange={(value) => updateForm("bedrooms", value)}
          />
          <SliderField
            id="bathrooms"
            label="Baños"
            min={1}
            max={5}
            step={1}
            value={form.bathrooms}
            onChange={(value) => updateForm("bathrooms", value)}
          />
          <SliderField
            id="parking"
            label="Cocheras"
            min={0}
            max={4}
            step={1}
            value={form.parking}
            onChange={(value) => updateForm("parking", value)}
          />
          <SliderField
            id="age"
            label="Antigüedad (años)"
            min={0}
            max={60}
            step={1}
            value={form.age_years}
            onChange={(value) => updateForm("age_years", value)}
          />
        </section>

        <div className="lh-right">
          <section className="lh-panel">
            <h2 className="lh-section-title">Tasación</h2>
            {training ? (
              <p className="lh-callout">Entrenando el modelo…</p>
            ) : !status.is_trained ? (
              <p className="lh-callout">Presiona ▶ Entrenar Modelo para tasar este inmueble.</p>
            ) : prediction ? (
              <>
                <p className="lh-price">{formatUsd(prediction.prediction_usd)}</p>
                <p className="lh-pen">{formatPen(prediction.prediction_pen)}</p>
                <p className="lh-range">
                  Rango estimado de mercado:{" "}
                  <strong>
                    {formatUsd(prediction.price_range_usd.min)} – {formatUsd(prediction.price_range_usd.max)}
                  </strong>
                </p>
                {predicting ? <p className="lh-updating">Actualizando…</p> : null}
                <div className="lh-cmp">
                  <div className="lh-cmp-row">
                    <span>Valor por m²</span>
                    <span className="mono">{formatUsd(prediction.price_per_m2_usd)} / m²</span>
                  </div>
                  <div className="lh-cmp-row">
                    <span>Mediana del distrito</span>
                    <span className="mono">{formatUsd(prediction.district_median_price_m2)} / m²</span>
                  </div>
                  <div className="lh-track" aria-hidden>
                    <div
                      className={aboveMarket ? "lh-fill is-above" : "lh-fill is-below"}
                      style={{ width: `${valuePct}%` }}
                    />
                    <div className="lh-mark" style={{ left: `${medianPct}%` }} />
                  </div>
                  <p className={aboveMarket ? "lh-delta is-above" : "lh-delta is-below"}>
                    {formatDelta(prediction.delta_vs_district_pct)}
                    <span className="lh-delta-note">
                      {aboveMarket
                        ? "sobre la mediana"
                        : prediction.delta_vs_district_pct < 0
                          ? "bajo la mediana"
                          : "en la mediana"}
                    </span>
                  </p>
                  <p className="lh-caption">La marca vertical indica la mediana del distrito.</p>
                </div>
              </>
            ) : (
              <p className="lh-callout">Calculando tasación…</p>
            )}
            {predictError ? (
              <p className="lh-alert" role="alert">
                {predictError}
              </p>
            ) : null}
          </section>

          <section className="lh-panel">
            <h2 className="lh-section-title">Resultados del entrenamiento</h2>
            {report ? (
              <>
                <div className="lh-kpis">
                  <article className="lh-kpi">
                    <p className="lh-kpi-label">Registros limpios</p>
                    <p className="lh-kpi-value">{formatGrouped(stats.rows_clean)}</p>
                  </article>
                  <article className="lh-kpi">
                    <p className="lh-kpi-label">R²</p>
                    <p className="lh-kpi-value">{report.r2.toFixed(2)}</p>
                  </article>
                  <article className="lh-kpi">
                    <p className="lh-kpi-label">MAE USD</p>
                    <p className="lh-kpi-value">{formatUsd(report.mae_usd)}</p>
                  </article>
                  <article className="lh-kpi">
                    <p className="lh-kpi-label">MAPE</p>
                    <p className="lh-kpi-value">{report.mape_pct.toFixed(1)}%</p>
                  </article>
                  <article className="lh-kpi">
                    <p className="lh-kpi-label">Tiempo (s)</p>
                    <p className="lh-kpi-value">{report.training_time_sec.toFixed(2)}</p>
                  </article>
                </div>
                <p className="lh-caption">
                  {stats.data_origin === "fallback"
                    ? "Datos: muestra sintética calibrada con precios de referencia por m² de cada distrito " +
                      "(no hay un CSV real en backend/data/lima_housing/). Las métricas no miden el mercado real."
                    : `Datos: ${stats.data_origin.replace(/^csv:/, "")}`}
                </p>
                <div className="lh-imp">
                  <h3>Importancia de variables</h3>
                  {report.feature_importance.map((item) => (
                    <div className="lh-imp-row" key={item.name}>
                      <span>{item.name}</span>
                      <div className="lh-imp-track" aria-hidden>
                        <div
                          className="lh-imp-fill"
                          style={{ width: `${(item.importance / maxImportance) * 100}%` }}
                        />
                      </div>
                      <span className="lh-imp-value">{item.importance.toFixed(3)}</span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <p className="lh-empty">Aún no hay un entrenamiento en esta sesión ni artefactos guardados.</p>
            )}
          </section>
        </div>
      </div>
    </section>
  );
}
