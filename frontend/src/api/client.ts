export type FeatureImportance = {
  name: string;
  importance: number;
};

export type TrainingReport = {
  r2: number;
  mae_usd: number;
  rmse_usd: number;
  mape_pct: number;
  training_time_sec: number;
  feature_importance: FeatureImportance[];
  n_estimators: number;
  test_size: number;
  rows_train: number;
  rows_test: number;
};

export type DatasetStats = {
  rows_raw: number;
  rows_clean: number;
  n_districts: number;
  n_property_types: number;
  median_price_usd: number;
  /** "fallback" = muestra sintética; "csv:<archivo>" = datos reales. */
  data_origin: string;
};

export type StatusResponse = {
  is_trained: boolean;
  trained_at: string | null;
  districts: string[];
  property_types: string[];
  dataset_stats: DatasetStats;
  training_report: TrainingReport | null;
};

export type PredictInput = {
  district: string;
  property_type: string;
  area_m2: number;
  bedrooms: number;
  bathrooms: number;
  parking: number;
  age_years: number;
};

export type PredictResponse = {
  prediction_usd: number;
  prediction_pen: number;
  price_per_m2_usd: number;
  district_median_price_m2: number;
  delta_vs_district_pct: number;
  price_range_usd: {
    min: number;
    max: number;
  };
};

export type TrainInput = {
  n_estimators: number;
  test_size: number;
};

async function errorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (Array.isArray(data.detail)) {
      const parts = data.detail
        .map((item) => {
          if (typeof item === "string") {
            return item;
          }
          if (item && typeof item === "object" && "msg" in item) {
            const message = (item as { msg?: unknown }).msg;
            return typeof message === "string" ? message : "";
          }
          return "";
        })
        .filter(Boolean);
      if (parts.length > 0) {
        return parts.join(" ");
      }
    }
  } catch {
    return `La solicitud falló (${response.status}).`;
  }
  return `La solicitud falló (${response.status}).`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    throw new Error(await errorMessage(response));
  }
  return (await response.json()) as T;
}

export function getStatus(signal?: AbortSignal): Promise<StatusResponse> {
  return request<StatusResponse>("/api/modules/lima-housing/status", { signal });
}

export function trainModel(body: TrainInput, signal?: AbortSignal): Promise<StatusResponse> {
  return request<StatusResponse>("/api/modules/lima-housing/train", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

export function predictPrice(body: PredictInput, signal?: AbortSignal): Promise<PredictResponse> {
  return request<PredictResponse>("/api/modules/lima-housing/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

// ---------------------------------------------------------------------------
// Módulo 04 · Clústeres de Distritos
// ---------------------------------------------------------------------------

export type ClusterVariable = {
  key: string;
  label: string;
  categoria: string;
  help: string;
};

export type ClusterInfo = {
  id: number;
  nombre: string;
  nombre_ui: string;
  prioridad: string;
  color: string;
  indice: number;
  descripcion: string;
  carencias_principales: string[];
  distritos: number;
  pct_distritos: number;
  viviendas: number;
  pct_viviendas: number;
  perfil: Record<string, number>;
};

export type ClusterStatus = {
  module: string;
  dataset: {
    rows: number;
    ubigeos: number;
    departamentos: number;
    provincias: number;
    viviendas: number;
    source: string;
  };
  model: {
    algoritmo: string;
    version: string;
    n_clusters: number;
    variables: number;
    p95: number;
    metricas: Record<string, unknown>;
  };
  variables: ClusterVariable[];
  clusters: ClusterInfo[];
  promedio_nacional: Record<string, number>;
};

export type DistrictRow = {
  ubigeo: string;
  departamento: string;
  provincia: string;
  distrito: string;
  cluster: number;
  nombre_cluster_ui: string;
  prioridad: string;
  indice: number;
  sin_agua_red: number;
  agua_irregular: number;
  sin_alcantarillado: number;
  sin_alumbrado: number;
  cocina_contaminante: number;
  sin_internet: number;
  sin_celular: number;
  piso_tierra: number;
  paredes_no_nobles: number;
  techo_precario: number;
};

export type ClusterGeoJson = {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    properties: { ubigeo: string };
    geometry: { type: string; coordinates: unknown };
  }>;
};

export type ClusterPredictInput = {
  sin_agua_red: number;
  agua_irregular: number;
  sin_alcantarillado: number;
  sin_alumbrado: number;
  cocina_contaminante: number;
  sin_internet: number;
  sin_celular: number;
  piso_tierra: number;
  paredes_no_nobles: number;
  techo_precario: number;
};

export type ClusterComparisonRow = {
  variable: string;
  etiqueta: string;
  distrito: number;
  cluster: number;
  nacional: number;
  brecha_cluster: number;
};

export type ClusterPredictResponse = {
  cluster: number;
  nombre_cluster: string;
  nombre_cluster_ui: string;
  prioridad: string;
  color: string;
  indice: number;
  descripcion: string;
  top_deficits: string[];
  distancia: number;
  percentil: number;
  atipico: boolean;
  p95: number;
  comparacion: ClusterComparisonRow[];
  lectura: string;
};

export function getClusterStatus(signal?: AbortSignal): Promise<ClusterStatus> {
  return request<ClusterStatus>("/api/modules/district-clusters/status", { signal });
}

export function getDistricts(signal?: AbortSignal): Promise<DistrictRow[]> {
  return request<DistrictRow[]>("/api/modules/district-clusters/districts", { signal });
}

export function getClusterGeoJson(signal?: AbortSignal): Promise<ClusterGeoJson> {
  return request<ClusterGeoJson>("/api/modules/district-clusters/geojson", { signal });
}

export function predictCluster(
  body: ClusterPredictInput,
  signal?: AbortSignal,
): Promise<ClusterPredictResponse> {
  return request<ClusterPredictResponse>("/api/modules/district-clusters/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

// ---------------------------------------------------------------------------
// Módulo 03 · Clasificación de billetes
// ---------------------------------------------------------------------------

export type BanknoteMetrics = {
  accuracy: number;
  macro_f1: number;
  confusion_matrix: number[][];
  classes: string[];
  num_test_images: number;
};

export type BanknoteStatus = {
  model_loaded: boolean;
  classes: string[];
  metrics: BanknoteMetrics | null;
  confidence_threshold: number;
};

export type BanknoteLabel = {
  denomination: number;
  side: string;
  series: string;
};

export type BanknoteProbability = BanknoteLabel & {
  class_name: string;
  probability: number;
};

export type BanknotePrediction = BanknoteLabel & {
  predicted_class: string;
  confidence: number;
  top5: BanknoteProbability[];
  low_confidence: boolean;
};

export function getBanknoteStatus(signal?: AbortSignal): Promise<BanknoteStatus> {
  return request<BanknoteStatus>("/api/modules/image-classification/status", { signal });
}

export function classifyBanknote(file: File, signal?: AbortSignal): Promise<BanknotePrediction> {
  // Sin Content-Type: el navegador añade el boundary de multipart/form-data.
  const body = new FormData();
  body.append("file", file);
  return request<BanknotePrediction>("/api/modules/image-classification/predict", {
    method: "POST",
    body,
    signal,
  });
}

// ---------------------------------------------------------------------------
// Módulo 05 · Resumen abstractivo
// ---------------------------------------------------------------------------

export type TextSummaryDefaults = {
  max_length: number;
  min_length: number;
  num_beams: number;
  chunk_max_words: number;
};

export type TextSummaryStatus = {
  module: string;
  model_name: string;
  model_loaded: boolean;
  device: string;
  supports_reference_rouge: boolean;
  max_input_chars: number;
  max_input_words: number;
  defaults: TextSummaryDefaults;
};

export type TextSummaryInput = {
  text: string;
  reference_summary?: string;
  max_length: number;
  min_length: number;
  num_beams: number;
  chunk_max_words: number;
};

export type TextSummaryStats = {
  original_chars: number;
  original_words: number;
  original_sentences: number;
  summary_words: number;
  compression_pct: number;
  chunks: number;
  elapsed_seconds: number;
};

export type RougeScores = {
  rouge1: number;
  rouge2: number;
  rougeL: number;
};

export type TextSummaryResponse = {
  summary: string;
  model_name: string;
  device: string;
  stats: TextSummaryStats;
  rouge: RougeScores | null;
  warnings: string[];
};

export function getTextSummaryStatus(signal?: AbortSignal): Promise<TextSummaryStatus> {
  return request<TextSummaryStatus>("/api/modules/text-summarization/status", { signal });
}

export function summarizeText(
  body: TextSummaryInput,
  signal?: AbortSignal,
): Promise<TextSummaryResponse> {
  return request<TextSummaryResponse>("/api/modules/text-summarization/summarize", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

// ---------------------------------------------------------------------------
// Módulo 02 · Portafolio de concursos públicos (OECE)
// ---------------------------------------------------------------------------

export type TenderCategory = "goods" | "services" | "works";

export type TenderProfile = {
  rubro_keywords: string[];
  categorias: TenderCategory[];
  capacidad_financiera: number;
  monto_minimo_interes: number;
  presupuesto_postulaciones: number;
  experiencia_anios: number;
  personal_disponible: number;
  capacidad_operativa: number;
  departamento_base: string;
  cobertura: "nacional" | "regional";
  departamentos_cobertura: string[];
  ventana_disponible: [string, string];
};

export type TenderParams = {
  lambda_riesgo: number;
  forma: "descuento" | "resta";
  penalidades: boolean;
  umbral: number;
  top_n: number;
  poblacion: number;
  generaciones: number;
};

export type FuzzyVariable = {
  nombre: string;
  descripcion: string;
  universo: [number, number];
  terminos: Record<string, [number, number, number]>;
};

export type FuzzySystem = {
  variables: FuzzyVariable[];
  salida: Record<string, [number, number, number]>;
  reglas: string[];
};

export type TenderStatus = {
  loaded: boolean;
  error: string | null;
  dataset: {
    fuente: string;
    procesos: number;
    vigentes: number;
    fecha_referencia: string;
    fecha_corte: string;
  } | null;
  empresas: Array<{ nombre: string; ficha: TenderProfile }>;
  categorias: Record<TenderCategory, string>;
  departamentos: string[];
  compatibilidad: FuzzySystem;
  riesgo: FuzzySystem;
};

export type FiredRule = { texto: string; activacion: number } | null;

export type TenderCandidate = {
  id: string;
  ocid: string;
  descripcion: string;
  entidad: string;
  departamento: string;
  categoria: TenderCategory;
  metodo: string;
  monto_pen: number;
  monto_estimado: boolean;
  cierre_est: string | null;
  personal_req: number;
  score: number;
  lectura: string;
  entradas: Record<string, number>;
  regla_dominante: FiredRule;
  seleccionado: boolean;
};

export type TenderOptimizeResponse = {
  ok: boolean;
  mensaje?: string;
  fecha_referencia?: string;
  embudo: Array<{ etapa: string; quedan: number }>;
  factibles: number;
  aviso_umbral?: boolean;
  candidatos?: TenderCandidate[];
  portafolio?: {
    seleccion: string[];
    n_licitaciones: number;
    suma_compatibilidad: number;
    monto_total: number;
    costo_postulacion: number;
    personal_total: number;
    fitness: number;
    riesgo: number;
    nivel_riesgo: string;
    entradas_riesgo: Record<string, number>;
    reglas_riesgo: FiredRule[];
    descomposicion: Record<string, number>;
  };
  ag?: {
    generaciones: number;
    evaluaciones: number;
    espacio_busqueda: number;
    historial: { mejor: number[]; media: number[]; k_mejor: number[] };
    ranking: Array<{ seleccion: string[]; fitness: number; riesgo: number }>;
  };
  exhaustivo?: {
    fitness: number;
    evaluados: number;
    seleccion: string[];
    coincide_con_ag: boolean;
    tiempo_s: number;
  } | null;
  barrido_lambda?: Array<{
    lambda: number;
    n_licitaciones: number;
    suma_compatibilidad: number;
    riesgo: number;
    fitness: number;
  }>;
  curva_riesgo?: Array<{ k: number; riesgo: number }>;
  explicacion?: string;
  tiempo_s?: number;
};

export function getTenderStatus(signal?: AbortSignal): Promise<TenderStatus> {
  return request<TenderStatus>("/api/modules/tender-portfolio/status", { signal });
}

export function optimizeTenders(
  body: { ficha: TenderProfile; params: TenderParams },
  signal?: AbortSignal,
): Promise<TenderOptimizeResponse> {
  return request<TenderOptimizeResponse>("/api/modules/tender-portfolio/optimize", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}
