import { useEffect, useRef, useState, type DragEvent } from "react";
import { Loader2, Upload } from "lucide-react";
import {
  classifyBanknote,
  getBanknoteStatus,
  type BanknoteMetrics,
  type BanknotePrediction,
  type BanknoteStatus,
} from "../../api/client";
import "./imageClassification.css";

type Tab = "clasificar" | "metricas";
type MatrixMode = "conteos" | "normalizada";

const ACCEPTED_TYPES = ["image/jpeg", "image/png"];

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

function percent(value: number): string {
  return `${(value * 100).toFixed(2)} %`;
}

function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** billete50_anverso_nuevo -> "50 · anv · nueva" (o la versión larga). */
function classLabel(className: string, long = false): string {
  const [denomination, side, series] = className.replace("billete", "").split("_");
  const seriesText = series === "antiguo" ? "antigua" : "nueva";
  return long
    ? `S/ ${denomination} · ${side} · serie ${seriesText}`
    : `${denomination} · ${side.slice(0, 3)} · ${seriesText}`;
}

export default function ImageClassification() {
  const [status, setStatus] = useState<BanknoteStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("clasificar");

  useEffect(() => {
    const controller = new AbortController();
    getBanknoteStatus(controller.signal)
      .then(setStatus)
      .catch((error: unknown) => {
        if (!isAbort(error)) {
          setLoadError(humanError(error));
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, []);

  if (loading) {
    return (
      <section className="ic">
        <p className="ic-loading">Cargando módulo de billetes…</p>
      </section>
    );
  }

  if (!status) {
    return (
      <section className="ic">
        <h1 className="ic-title">Clasificación de billetes peruanos</h1>
        <p className="ic-alert" role="alert">
          {loadError ?? "No se pudo cargar el módulo."}
        </p>
      </section>
    );
  }

  return (
    <section className="ic">
      <header className="ic-header">
        <div>
          <h1 className="ic-title">Clasificación de billetes peruanos</h1>
          <p className="ic-subtitle">
            Reconoce denominación (S/ 10, 20, 50 y 100), lado y serie a partir de una foto.
          </p>
        </div>
        <span className={status.model_loaded ? "ic-badge" : "ic-badge is-idle"}>
          {status.model_loaded ? "MODELO CARGADO" : "MODELO NO DISPONIBLE"}
        </span>
      </header>

      <div className="ic-tabs" role="tablist" aria-label="Vistas del módulo">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "clasificar"}
          className={tab === "clasificar" ? "ic-tab is-active" : "ic-tab"}
          onClick={() => setTab("clasificar")}
        >
          Clasificar
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "metricas"}
          className={tab === "metricas" ? "ic-tab is-active" : "ic-tab"}
          onClick={() => setTab("metricas")}
        >
          Métricas del modelo
        </button>
      </div>

      {/* Se oculta en vez de desmontarse para conservar la imagen al cambiar de pestaña. */}
      <div hidden={tab !== "clasificar"}>
        <ClassifyTab status={status} />
      </div>
      {tab === "metricas" ? <MetricsTab metrics={status.metrics} /> : null}
    </section>
  );
}

function ClassifyTab({ status }: { status: BanknoteStatus }) {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [result, setResult] = useState<BanknotePrediction | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [predicting, setPredicting] = useState(false);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const requestRef = useRef<AbortController | null>(null);

  useEffect(() => () => requestRef.current?.abort(), []);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function resetRequest() {
    requestRef.current?.abort();
    requestRef.current = null;
    setPredicting(false);
    setResult(null);
    setError(null);
  }

  function selectFile(selected: File | undefined) {
    if (!selected) {
      return;
    }
    resetRequest();
    if (!ACCEPTED_TYPES.includes(selected.type)) {
      setFile(null);
      setError("Formato no admitido. Sube una imagen JPEG o PNG.");
      return;
    }
    setFile(selected);
  }

  function clearImage() {
    resetRequest();
    setFile(null);
  }

  function handleDrop(event: DragEvent<HTMLButtonElement>) {
    event.preventDefault();
    setDragging(false);
    selectFile(event.dataTransfer.files[0]);
  }

  async function handleClassify() {
    if (!file) {
      return;
    }
    resetRequest();
    const controller = new AbortController();
    requestRef.current = controller;
    setPredicting(true);
    try {
      const prediction = await classifyBanknote(file, controller.signal);
      if (!controller.signal.aborted) {
        setResult(prediction);
      }
    } catch (requestError) {
      if (!controller.signal.aborted && !isAbort(requestError)) {
        setError(humanError(requestError));
      }
    } finally {
      if (!controller.signal.aborted) {
        setPredicting(false);
      }
    }
  }

  return (
    <div className="ic-stack">
      {!status.model_loaded ? (
        <div className="ic-callout" role="status">
          <b>El modelo no está cargado.</b> Revisa que los artefactos estén en
          backend/artifacts/image_classification/ y reinicia la API.
        </div>
      ) : null}

      <div className="ic-two-cols">
        <div className="ic-panel">
          <h2 className="ic-section-title">Imagen del billete</h2>
          <input
            ref={inputRef}
            type="file"
            accept={ACCEPTED_TYPES.join(",")}
            hidden
            onChange={(event) => {
              selectFile(event.target.files?.[0]);
              // Permite volver a elegir el mismo archivo.
              event.target.value = "";
            }}
          />
          <button
            type="button"
            className={dragging ? "ic-dropzone is-dragging" : "ic-dropzone"}
            onClick={() => inputRef.current?.click()}
            onDragOver={(event) => {
              event.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
          >
            {previewUrl ? (
              <img src={previewUrl} alt="Vista previa del billete" />
            ) : (
              <>
                <Upload size={22} aria-hidden />
                <span>Arrastra una imagen aquí o haz clic para elegirla</span>
                <small>JPEG o PNG, máximo 10 MB</small>
              </>
            )}
          </button>
          {file ? <p className="ic-caption">{file.name}</p> : null}
          <div className="ic-form-actions">
            <button
              type="button"
              className="ic-primary"
              onClick={handleClassify}
              disabled={!file || predicting || !status.model_loaded}
            >
              {predicting ? <Loader2 className="spin" size={16} aria-hidden /> : null}
              {predicting ? "Clasificando…" : "Clasificar billete"}
            </button>
            <button type="button" className="ic-secondary" onClick={clearImage}>
              Nueva imagen
            </button>
          </div>
          {error ? (
            <p className="ic-alert" role="alert">
              {error}
            </p>
          ) : null}
        </div>

        <div className="ic-panel" aria-live="polite">
          <h2 className="ic-section-title">Resultado</h2>
          {result ? (
            <PredictionResult result={result} threshold={status.confidence_threshold} />
          ) : (
            <div className="ic-callout">
              {predicting
                ? "Clasificando la imagen…"
                : "Sube una foto de un billete y pulsa Clasificar billete."}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function PredictionResult({
  result,
  threshold,
}: {
  result: BanknotePrediction;
  threshold: number;
}) {
  return (
    <>
      {result.low_confidence ? (
        <div className="ic-callout ic-warning" role="alert">
          <b>Confianza baja.</b> Está por debajo del {Math.round(threshold * 100)} %. Toma el
          resultado con cautela o prueba con una foto más nítida del billete.
        </div>
      ) : null}
      <div className="ic-result-card">
        <p className="ic-kicker">Billete reconocido</p>
        <h2>S/ {result.denomination}</h2>
        <p className="ic-result-detail">
          {capitalize(result.side)} · Serie {result.series}
        </p>
        <p className="ic-result-meta">
          Confianza: <span className="mono">{percent(result.confidence)}</span>
        </p>
      </div>
      <h3 className="ic-mini-title">5 clases más probables</h3>
      <div className="ic-prob">
        {result.top5.map((item) => (
          <div className="ic-prob-row" key={item.class_name}>
            <span>{classLabel(item.class_name, true)}</span>
            <div className="ic-prob-track">
              <div className="ic-prob-fill" style={{ width: `${item.probability * 100}%` }} />
            </div>
            <span className="ic-prob-value">{percent(item.probability)}</span>
          </div>
        ))}
      </div>
    </>
  );
}

function MetricsTab({ metrics }: { metrics: BanknoteMetrics | null }) {
  const [mode, setMode] = useState<MatrixMode>("conteos");

  if (!metrics) {
    return (
      <div className="ic-callout" role="status">
        <b>Métricas no disponibles.</b> Genera metrics.json desde backend/ con
        python scripts/export_image_metrics.py y vuelve a abrir el módulo.
      </div>
    );
  }

  return (
    <div className="ic-stack">
      <div className="ic-kpis">
        <div className="ic-kpi">
          <p className="ic-kpi-label">Accuracy (test)</p>
          <p className="ic-kpi-value">{percent(metrics.accuracy)}</p>
        </div>
        <div className="ic-kpi">
          <p className="ic-kpi-label">Macro-F1 (test)</p>
          <p className="ic-kpi-value">{percent(metrics.macro_f1)}</p>
        </div>
      </div>

      <div className="ic-panel">
        <h2 className="ic-section-title">Matriz de confusión</h2>
        <label className="ic-inline-field">
          Valores
          <select value={mode} onChange={(event) => setMode(event.target.value as MatrixMode)}>
            <option value="conteos">Conteos</option>
            <option value="normalizada">Normalizada por fila (%)</option>
          </select>
        </label>
        <p className="ic-caption">Filas: clase real. Columnas: clase predicha.</p>
        <div className="ic-matrix-wrap">
          <table className="ic-matrix">
            <thead>
              <tr>
                <th scope="col">Real \ Predicha</th>
                {metrics.classes.map((name) => (
                  <th scope="col" key={name} title={classLabel(name, true)}>
                    <span>{classLabel(name)}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {metrics.confusion_matrix.map((row, rowIndex) => {
                const total = row.reduce((sum, count) => sum + count, 0);
                const actual = metrics.classes[rowIndex];
                return (
                  <tr key={actual}>
                    <th scope="row" title={classLabel(actual, true)}>
                      {classLabel(actual)}
                    </th>
                    {row.map((count, columnIndex) => {
                      const predicted = metrics.classes[columnIndex];
                      const share = total > 0 ? count / total : 0;
                      // Verde para aciertos (diagonal) y ámbar para confusiones.
                      const color = rowIndex === columnIndex ? "16, 185, 129" : "245, 158, 11";
                      return (
                        <td
                          key={predicted}
                          title={`Real: ${classLabel(actual, true)}\nPredicha: ${classLabel(predicted, true)}\n${count} de ${total} (${percent(share)})`}
                          style={
                            count > 0
                              ? { background: `rgba(${color}, ${0.15 + share * 0.6})` }
                              : undefined
                          }
                        >
                          {count === 0 ? "" : mode === "conteos" ? count : Math.round(share * 100)}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="ic-caption">
          El conjunto de test tiene {metrics.num_test_images} imágenes y se tomó de la partición
          de validación original del dataset. Las celdas vacías equivalen a cero.
        </p>
      </div>
    </div>
  );
}
