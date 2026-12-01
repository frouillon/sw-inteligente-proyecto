import { useEffect, useRef, useState } from "react";
import { FileText, Loader2, Sparkles } from "lucide-react";
import {
  getTextSummaryStatus,
  summarizeText,
  type TextSummaryResponse,
  type TextSummaryStatus,
} from "../../api/client";
import "./textSummarization.css";

type FormState = {
  text: string;
  reference_summary: string;
  max_length: number;
  min_length: number;
  num_beams: number;
  chunk_max_words: number;
};

const INITIAL_FORM: FormState = {
  text: "",
  reference_summary: "",
  max_length: 80,
  min_length: 25,
  num_beams: 4,
  chunk_max_words: 220,
};

const EXAMPLE_TEXT = `La transformación digital de las contrataciones públicas se ha convertido en una prioridad para los Estados que buscan gastar mejor los recursos de sus ciudadanos. En el Perú, cada año miles de entidades convocan procedimientos de selección para adquirir bienes, contratar servicios y ejecutar obras, y todo ese proceso se registra en plataformas electrónicas como el Sistema Electrónico de Contrataciones del Estado (SEACE) y el catálogo electrónico de Perú Compras. Esa información es pública, pero su volumen es tan grande que revisarla de forma manual resulta lento, costoso y propenso a errores.

Una convocatoria típica incluye bases administrativas, términos de referencia y especificaciones técnicas que pueden superar las cien páginas. Los proveedores deben leer esos documentos para decidir si les conviene participar, mientras que los analistas de las entidades deben verificar que los requisitos sean claros, no restrinjan la competencia y se ajusten a la normativa. En ambos casos, el tiempo disponible es limitado: los plazos para formular consultas y presentar ofertas son cortos, y una lectura incompleta puede llevar a perder una oportunidad de negocio o a presentar una propuesta que luego sea descalificada.

Frente a este escenario, las técnicas de procesamiento del lenguaje natural ofrecen una alternativa prometedora. Los sistemas de resumen automático permiten condensar documentos extensos en pocas líneas, de modo que una persona pueda identificar rápidamente el objeto de la contratación, los requisitos principales, el valor referencial y los plazos relevantes. Los métodos abstractivos, basados en modelos transformer, generan texto nuevo capaz de parafrasear y fusionar ideas, de manera similar a como lo haría un redactor humano.

Evaluar la calidad de un resumen no es trivial. La métrica ROUGE compara el resumen generado con uno de referencia, midiendo coincidencias de n-gramas y secuencias comunes. También es útil medir la tasa de compresión y el tiempo de ejecución, ya que en aplicaciones reales el equilibrio entre calidad, costo computacional y velocidad define qué técnica resulta más adecuada.`;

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

function countWords(text: string): number {
  const matches = text.trim().match(/\w+/gu);
  return matches ? matches.length : 0;
}

export default function TextSummarization() {
  const [status, setStatus] = useState<TextSummaryStatus | null>(null);
  const [loadingStatus, setLoadingStatus] = useState(true);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(INITIAL_FORM);
  const [result, setResult] = useState<TextSummaryResponse | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const requestRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getTextSummaryStatus(controller.signal)
      .then((next) => {
        setStatus(next);
        setForm((prev) => ({
          ...prev,
          max_length: next.defaults.max_length,
          min_length: next.defaults.min_length,
          num_beams: next.defaults.num_beams,
          chunk_max_words: next.defaults.chunk_max_words,
        }));
      })
      .catch((error: unknown) => {
        if (!isAbort(error)) setStatusError(humanError(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingStatus(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => () => requestRef.current?.abort(), []);

  const inputWords = countWords(form.text);
  const inputChars = form.text.trim().length;

  async function handleSubmit() {
    const text = form.text.trim();
    if (!text) {
      setSubmitError("Ingresa un texto para resumir.");
      return;
    }
    if (form.min_length >= form.max_length) {
      setSubmitError("La longitud mínima debe ser menor que la longitud máxima.");
      return;
    }

    requestRef.current?.abort();
    const controller = new AbortController();
    requestRef.current = controller;
    setSubmitting(true);
    setSubmitError(null);
    setResult(null);

    try {
      const response = await summarizeText(
        {
          text,
          reference_summary: form.reference_summary.trim() || undefined,
          max_length: form.max_length,
          min_length: form.min_length,
          num_beams: form.num_beams,
          chunk_max_words: form.chunk_max_words,
        },
        controller.signal,
      );
      if (!controller.signal.aborted) setResult(response);
    } catch (error) {
      if (!controller.signal.aborted && !isAbort(error)) setSubmitError(humanError(error));
    } finally {
      if (!controller.signal.aborted) setSubmitting(false);
    }
  }

  function loadExample() {
    setForm((prev) => ({ ...prev, text: EXAMPLE_TEXT }));
    setResult(null);
    setSubmitError(null);
  }

  function clearForm() {
    requestRef.current?.abort();
    setForm((prev) => ({ ...INITIAL_FORM, max_length: prev.max_length, min_length: prev.min_length, num_beams: prev.num_beams, chunk_max_words: prev.chunk_max_words }));
    setResult(null);
    setSubmitError(null);
    setSubmitting(false);
  }

  if (loadingStatus) {
    return (
      <section className="ts">
        <p className="ts-loading">Cargando módulo de resumen abstractivo…</p>
      </section>
    );
  }

  if (!status) {
    return (
      <section className="ts">
        <h1 className="ts-title">Resumen abstractivo</h1>
        <p className="ts-alert" role="alert">{statusError ?? "No se pudo cargar el módulo."}</p>
      </section>
    );
  }

  return (
    <section className="ts">
      <header className="ts-header">
        <div>
          <h1 className="ts-title">05 · Resumen abstractivo de texto</h1>
          <p className="ts-subtitle">
            Genera un resumen abstractivo en español usando el modelo preentrenado mT5 XLSum. El texto se
            divide en fragmentos cuando supera el límite de contexto del modelo.
          </p>
        </div>
        <span className={status.model_loaded ? "ts-badge" : "ts-badge is-idle"}>
          {status.model_loaded ? `MODELO CARGADO · ${status.device.toUpperCase()}` : "MODELO BAJO DEMANDA"}
        </span>
      </header>

      <div className="ts-stack">
        <div className="ts-two-cols">
          <div className="ts-panel">
            <h2 className="ts-section-title">Entrada</h2>
            <div className="ts-label-row">
              <label className="ts-label" htmlFor="ts-text">Texto original</label>
              <span className="ts-hint">{inputWords} palabras · {inputChars} caracteres</span>
            </div>
            <textarea
              id="ts-text"
              className="ts-textarea"
              value={form.text}
              onChange={(e) => setForm((p) => ({ ...p, text: e.target.value }))}
              placeholder="Pega aquí un texto largo en español..."
              spellCheck={false}
            />

            <div style={{ height: 14 }} />

            <div className="ts-label-row">
              <label className="ts-label" htmlFor="ts-ref">Referencia opcional para ROUGE</label>
              <span className="ts-hint">Opcional</span>
            </div>
            <textarea
              id="ts-ref"
              className="ts-textarea reference"
              value={form.reference_summary}
              onChange={(e) => setForm((p) => ({ ...p, reference_summary: e.target.value }))}
              placeholder="Si tienes un resumen de referencia, pégalo aquí para calcular ROUGE-1/2/L."
              spellCheck={false}
            />

            <div style={{ height: 14 }} />

            <details className="ts-details">
              <summary>Parámetros avanzados</summary>
              <div className="ts-details-body">
                <div className="ts-field">
                  <label htmlFor="ts-max">Longitud máxima (tokens)</label>
                  <input id="ts-max" type="number" min={30} max={200} value={form.max_length}
                    onChange={(e) => setForm((p) => ({ ...p, max_length: Number(e.target.value) }))} />
                </div>
                <div className="ts-field">
                  <label htmlFor="ts-min">Longitud mínima (tokens)</label>
                  <input id="ts-min" type="number" min={10} max={120} value={form.min_length}
                    onChange={(e) => setForm((p) => ({ ...p, min_length: Number(e.target.value) }))} />
                </div>
                <div className="ts-field">
                  <label htmlFor="ts-beams">Num beams</label>
                  <input id="ts-beams" type="number" min={1} max={8} value={form.num_beams}
                    onChange={(e) => setForm((p) => ({ ...p, num_beams: Number(e.target.value) }))} />
                </div>
                <div className="ts-field">
                  <label htmlFor="ts-chunk">Máx. palabras por fragmento</label>
                  <input id="ts-chunk" type="number" min={80} max={450} value={form.chunk_max_words}
                    onChange={(e) => setForm((p) => ({ ...p, chunk_max_words: Number(e.target.value) }))} />
                </div>
              </div>
            </details>

            <div className="ts-form-actions">
              <button type="button" className="ts-primary" onClick={handleSubmit} disabled={submitting || !form.text.trim()}>
                {submitting ? <Loader2 className="spin" size={16} aria-hidden /> : <Sparkles size={16} aria-hidden />}
                {submitting ? "Generando resumen…" : "Generar resumen"}
              </button>
              <button type="button" className="ts-secondary" onClick={loadExample}>
                <FileText size={15} aria-hidden /> Ejemplo
              </button>
              <button type="button" className="ts-secondary" onClick={clearForm}>Limpiar</button>
            </div>

            {submitError ? <p className="ts-alert" role="alert">{submitError}</p> : null}
            {!status.model_loaded ? (
              <div className="ts-callout" style={{ marginTop: 12 }}>
                <strong>Modelo bajo demanda.</strong> La primera generación puede tardar mientras se descarga/carga
                mT5 XLSum (~2.3 GB si no está en caché local de Hugging Face).
              </div>
            ) : null}
          </div>

          <div className="ts-panel" aria-live="polite">
            <h2 className="ts-section-title">Resultado</h2>
            {result ? (
              <ResultView result={result} />
            ) : (
              <div className="ts-callout">
                {submitting
                  ? "Generando resumen abstractivo. La primera ejecución puede tardar más si el modelo aún no está cargado."
                  : "Ingresa un texto y pulsa Generar resumen. Si incluyes una referencia, se calculará ROUGE."}
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}

function ResultView({ result }: { result: TextSummaryResponse }) {
  const { stats } = result;
  return (
    <>
      <div className="ts-result-box">{result.summary || "No se generó texto."}</div>

      <div className="ts-stats">
        <Stat label="Palabras origen" value={String(stats.original_words)} />
        <Stat label="Palabras resumen" value={String(stats.summary_words)} />
        <Stat label="Compresión" value={`${stats.compression_pct.toFixed(1)}%`} />
        <Stat label="Tiempo" value={`${stats.elapsed_seconds.toFixed(2)}s`} />
        <Stat label="Oraciones" value={String(stats.original_sentences)} />
        <Stat label="Fragmentos" value={String(stats.chunks)} />
        <Stat label="Modelo" value={result.model_name.split("/").pop() ?? result.model_name} />
        <Stat label="Dispositivo" value={result.device.toUpperCase()} />
      </div>

      {result.rouge ? (
        <>
          <h3 className="ts-section-title" style={{ marginTop: 16, marginBottom: 0 }}>ROUGE (referencia)</h3>
          <table className="ts-table">
            <thead>
              <tr><th>Métrica</th><th>F1</th></tr>
            </thead>
            <tbody>
              <tr><td>ROUGE-1</td><td className="ts-mono">{result.rouge.rouge1.toFixed(4)}</td></tr>
              <tr><td>ROUGE-2</td><td className="ts-mono">{result.rouge.rouge2.toFixed(4)}</td></tr>
              <tr><td>ROUGE-L</td><td className="ts-mono">{result.rouge.rougeL.toFixed(4)}</td></tr>
            </tbody>
          </table>
        </>
      ) : null}

      {result.warnings.length > 0 ? (
        <div className="ts-warnings">
          {result.warnings.map((w, i) => <div key={i} className="ts-warning">⚠ {w}</div>)}
        </div>
      ) : null}
    </>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="ts-stat">
      <div className="ts-stat-label">{label}</div>
      <div className="ts-stat-value">{value}</div>
    </div>
  );
}
