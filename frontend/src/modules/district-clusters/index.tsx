import { geoMercator, geoPath } from "d3-geo";
import type { Feature, FeatureCollection, Geometry } from "geojson";
import { Eraser, Loader2, Shuffle } from "lucide-react";
import { memo, useCallback, useEffect, useMemo, useRef, useState, type MouseEvent } from "react";
import {
  getClusterGeoJson,
  getClusterStatus,
  getDistricts,
  predictCluster,
  type ClusterGeoJson,
  type ClusterPredictInput,
  type ClusterPredictResponse,
  type ClusterStatus,
  type DistrictRow,
} from "../../api/client";
import "./districtClusters.css";

type Tab = "mapa" | "clusters" | "evaluar";
type ColorMode = "Cluster" | "Prioridad" | "Índice de déficit" | "Carencia específica";

const COLOR_MODES: ColorMode[] = [
  "Prioridad",
  "Índice de déficit",
  "Carencia específica",
];
const PRIORITY_COLORS: Record<string, string> = {
  Alta: "#f87171",
  Media: "#f59e0b",
  Baja: "#10b981",
};
const CLUSTER_SORT = [2, 1, 0];
const MAP_WIDTH = 860;
const MAP_HEIGHT = 620;
const MAX_ZOOM = 12;

const INITIAL_FORM: ClusterPredictInput = {
  sin_agua_red: 0,
  agua_irregular: 0,
  sin_alcantarillado: 0,
  sin_alumbrado: 0,
  cocina_contaminante: 0,
  sin_internet: 0,
  sin_celular: 0,
  piso_tierra: 0,
  paredes_no_nobles: 0,
  techo_precario: 0,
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

function grouped(value: number, digits = 1): string {
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

function lerpColor(from: string, to: string, t: number): string {
  const a = [1, 3, 5].map((i) => parseInt(from.slice(i, i + 2), 16));
  const b = [1, 3, 5].map((i) => parseInt(to.slice(i, i + 2), 16));
  const mix = a.map((value, i) => Math.round(value + (b[i] - value) * t));
  return `#${mix.map((value) => value.toString(16).padStart(2, "0")).join("")}`;
}

function heatColor(t: number): string {
  const clamped = Math.min(1, Math.max(0, t));
  if (clamped < 0.5) {
    return lerpColor("#10b981", "#f59e0b", clamped * 2);
  }
  return lerpColor("#f59e0b", "#f87171", (clamped - 0.5) * 2);
}

function colorFor(row: DistrictRow, mode: ColorMode, variable: string): string {
  if (mode === "Prioridad") {
    return PRIORITY_COLORS[row.prioridad] ?? "#9aa3b2";
  }
  if (mode === "Índice de déficit") {
    return heatColor((row.indice + 1.6) / 3.2);
  }
  return heatColor(row[variable as keyof DistrictRow] as number / 100);
}

function renderLectura(text: string) {
  return text.split("**").map((part, index) =>
    index % 2 === 1 ? <strong key={index}>{part}</strong> : <span key={index}>{part}</span>,
  );
}

type Hover = { row: DistrictRow; x: number; y: number };

// Componente aislado: el hover del mapa nunca vuelve a renderizar 1.874 filas.
const DistrictTable = memo(function DistrictTable({ rows }: { rows: DistrictRow[] }) {
  const [limit, setLimit] = useState(200);

  useEffect(() => {
    setLimit(200);
  }, [rows]);

  return (
    <>
      <div className="dc-table-wrap">
      <table className="dc-table dc-table-districts">
        <thead>
          <tr>
            <th>Ubigeo</th>
            <th>Distrito</th>
            <th>Provincia</th>
            <th>Departamento</th>
            <th>Prioridad</th>
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, limit).map((item) => (
            <tr key={item.ubigeo}>
              <td className="mono">{item.ubigeo}</td>
              <td>{item.distrito}</td>
              <td>{item.provincia}</td>
              <td>{item.departamento}</td>
              <td>
                <span style={{ color: PRIORITY_COLORS[item.prioridad] }}>
                  {item.prioridad}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
      {limit < rows.length ? (
        <button
          type="button"
          className="dc-secondary dc-table-more"
          onClick={() => setLimit((current) => Math.min(current + 200, rows.length))}
        >
          Mostrar 200 más ({rows.length - limit} restantes)
        </button>
      ) : (
        <p className="dc-caption">Mostrando los {rows.length.toLocaleString("en-US")} distritos.</p>
      )}
    </>
  );
});

export default function DistrictClusters() {
  const [tab, setTab] = useState<Tab>("mapa");
  const [status, setStatus] = useState<ClusterStatus | null>(null);
  const [districts, setDistricts] = useState<DistrictRow[]>([]);
  const [geo, setGeo] = useState<ClusterGeoJson | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [departamento, setDepartamento] = useState("Todos");
  const [provincia, setProvincia] = useState("Todas");
  const [busqueda, setBusqueda] = useState("");
  const [modo, setModo] = useState<ColorMode>("Prioridad");
  const [variable, setVariable] = useState("sin_agua_red");
  const [hover, setHover] = useState<Hover | null>(null);
  const [selectedCluster, setSelectedCluster] = useState(2);
  const [showClusterTable, setShowClusterTable] = useState(false);

  const [form, setForm] = useState<ClusterPredictInput>(INITIAL_FORM);
  const [result, setResult] = useState<ClusterPredictResponse | null>(null);
  const [predicting, setPredicting] = useState(false);
  const [predictError, setPredictError] = useState<string | null>(null);

  const [zoom, setZoom] = useState(1);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const groupRef = useRef<SVGGElement | null>(null);
  const view = useRef({ k: 1, x: 0, y: 0 });
  const drag = useRef<{ startX: number; startY: number; x: number; y: number } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    Promise.all([
      getClusterStatus(controller.signal),
      getDistricts(controller.signal),
      getClusterGeoJson(controller.signal),
    ])
      .then(([nextStatus, nextDistricts, nextGeo]) => {
        setStatus(nextStatus);
        setDistricts(nextDistricts);
        setGeo(nextGeo);
        setLoadError(null);
      })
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

  const departamentos = useMemo(() => {
    const values = new Set(districts.map((item) => item.departamento));
    return ["Todos", ...Array.from(values).sort((a, b) => a.localeCompare(b, "es"))];
  }, [districts]);

  const provincias = useMemo(() => {
    const values = new Set(
      districts
        .filter((item) => departamento === "Todos" || item.departamento === departamento)
        .map((item) => item.provincia),
    );
    return ["Todas", ...Array.from(values).sort((a, b) => a.localeCompare(b, "es"))];
  }, [districts, departamento]);

  const filtered = useMemo(() => {
    const query = busqueda.trim().toLocaleLowerCase("es");
    const selected = districts.filter((item) => {
      if (departamento !== "Todos" && item.departamento !== departamento) {
        return false;
      }
      if (provincia !== "Todas" && item.provincia !== provincia) {
        return false;
      }
      if (!query) {
        return true;
      }
      return (
        item.distrito.toLocaleLowerCase("es").includes(query) ||
        item.provincia.toLocaleLowerCase("es").includes(query) ||
        item.ubigeo.includes(query)
      );
    });
    return selected.sort((a, b) => {
      const byCluster = CLUSTER_SORT.indexOf(a.cluster) - CLUSTER_SORT.indexOf(b.cluster);
      if (byCluster !== 0) {
        return byCluster;
      }
      const byDepartamento = a.departamento.localeCompare(b.departamento, "es");
      if (byDepartamento !== 0) {
        return byDepartamento;
      }
      const byProvincia = a.provincia.localeCompare(b.provincia, "es");
      if (byProvincia !== 0) {
        return byProvincia;
      }
      return a.distrito.localeCompare(b.distrito, "es");
    });
  }, [districts, departamento, provincia, busqueda]);

  const byUbigeo = useMemo(
    () => new Map(filtered.map((item) => [item.ubigeo, item])),
    [filtered],
  );

  const projection = useMemo(() => {
    if (!geo) {
      return null;
    }
    return geoMercator().fitExtent(
      [
        [12, 12],
        [MAP_WIDTH - 12, MAP_HEIGHT - 12],
      ],
      geo as unknown as FeatureCollection,
    );
  }, [geo]);

  const pathGenerator = useMemo(() => (projection ? geoPath(projection) : null), [projection]);

  // Las coordenadas SVG se calculan una sola vez: no dependen de filtros ni del hover.
  const pathStrings = useMemo(() => {
    if (!geo || !pathGenerator) {
      return null;
    }
    return new Map(
      geo.features.map((feature) => [
        feature.properties.ubigeo,
        pathGenerator(feature as unknown as Feature<Geometry, { ubigeo: string }>) ?? "",
      ]),
    );
  }, [geo, pathGenerator]);

  // Un único handler para todo el mapa + throttle por frame: el hover no recorre 1.874 nodos.
  const frameRef = useRef<number | null>(null);
  const pendingHover = useRef<Hover | null>(null);

  const applyTransform = useCallback((next: { k: number; x: number; y: number }) => {
    const k = Math.min(MAX_ZOOM, Math.max(1, next.k));
    const x = Math.min(0, Math.max(MAP_WIDTH - MAP_WIDTH * k, next.x));
    const y = Math.min(0, Math.max(MAP_HEIGHT - MAP_HEIGHT * k, next.y));
    view.current = { k, x, y };
    groupRef.current?.setAttribute("transform", `translate(${x},${y}) scale(${k})`);
    if (svgRef.current) {
      svgRef.current.style.cursor = drag.current ? "grabbing" : k > 1 ? "grab" : "crosshair";
    }
    setZoom((current) => (Math.abs(current - k) > 0.001 ? k : current));
  }, []);

  const handleMouseDown = useCallback((event: MouseEvent<SVGSVGElement>) => {
    if (view.current.k <= 1) {
      return;
    }
    event.preventDefault();
    drag.current = {
      startX: event.clientX,
      startY: event.clientY,
      x: view.current.x,
      y: view.current.y,
    };
    if (svgRef.current) {
      svgRef.current.style.cursor = "grabbing";
    }
  }, []);

  const handleMouseUp = useCallback(() => {
    if (!drag.current) {
      return;
    }
    drag.current = null;
    if (svgRef.current) {
      svgRef.current.style.cursor = view.current.k > 1 ? "grab" : "crosshair";
    }
  }, []);

  const handleMapMove = useCallback(
    (event: MouseEvent<SVGSVGElement>) => {
      if (drag.current) {
        const rect = event.currentTarget.getBoundingClientRect();
        const dx = (event.clientX - drag.current.startX) * (MAP_WIDTH / rect.width);
        const dy = (event.clientY - drag.current.startY) * (MAP_HEIGHT / rect.height);
        applyTransform({
          k: view.current.k,
          x: drag.current.x + dx,
          y: drag.current.y + dy,
        });
        setHover(null);
        return;
      }
      const element = event.target as SVGElement;
      const ubigeo = element.getAttribute("data-ubigeo");
      const row = ubigeo ? byUbigeo.get(ubigeo) : undefined;
      if (!row) {
        pendingHover.current = null;
        return;
      }
      pendingHover.current = { row, x: event.clientX, y: event.clientY };
      if (frameRef.current !== null) {
        return;
      }
      frameRef.current = requestAnimationFrame(() => {
        frameRef.current = null;
        setHover(pendingHover.current);
      });
    },
    [byUbigeo, applyTransform],
  );

  const handleMapLeave = useCallback(() => {
    pendingHover.current = null;
    drag.current = null;
    setHover(null);
  }, []);

  function zoomBy(factor: number) {
    const current = view.current;
    const k = Math.min(MAX_ZOOM, Math.max(1, current.k * factor));
    const ratio = k / current.k;
    const box = groupRef.current?.getBBox();
    const cx = box && box.width > 0 ? box.x + box.width / 2 : MAP_WIDTH / 2;
    const cy = box && box.height > 0 ? box.y + box.height / 2 : MAP_HEIGHT / 2;
    applyTransform({
      k,
      x: cx - (cx - current.x) * ratio,
      y: cy - (cy - current.y) * ratio,
    });
  }

  function resetZoom() {
    applyTransform({ k: 1, x: 0, y: 0 });
  }

  useEffect(
    () => () => {
      if (frameRef.current !== null) {
        cancelAnimationFrame(frameRef.current);
      }
    },
    [],
  );

  const mapElement = useMemo(() => {
    if (!geo || !pathStrings) {
      return <p className="dc-loading">Cargando cartografía…</p>;
    }
    return (
      <svg
        ref={svgRef}
        className="dc-map"
        viewBox={`0 0 ${MAP_WIDTH} ${MAP_HEIGHT}`}
        role="img"
        aria-label="Mapa de distritos del Perú"
        onMouseMove={handleMapMove}
        onMouseDown={handleMouseDown}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMapLeave}
      >
        <g ref={groupRef}>
          {geo.features.map((feature) => {
            const ubigeo = feature.properties.ubigeo;
            const row = byUbigeo.get(ubigeo);
            const d = pathStrings.get(ubigeo);
            if (!row || !d) {
              return null;
            }
            return (
              <path
                key={ubigeo}
                d={d}
                data-ubigeo={ubigeo}
                fill={colorFor(row, modo, variable)}
              />
            );
          })}
        </g>
      </svg>
    );
  }, [geo, pathStrings, byUbigeo, modo, variable, handleMapMove, handleMapLeave, handleMouseDown, handleMouseUp]);

  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) {
      return;
    }
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      const rect = svg.getBoundingClientRect();
      const px = (event.clientX - rect.left) * (MAP_WIDTH / rect.width);
      const py = (event.clientY - rect.top) * (MAP_HEIGHT / rect.height);
      const current = view.current;
      const k = Math.min(MAX_ZOOM, Math.max(1, current.k * Math.exp(-event.deltaY * 0.0015)));
      const ratio = k / current.k;
      applyTransform({
        k,
        x: px - (px - current.x) * ratio,
        y: py - (py - current.y) * ratio,
      });
    };
    svg.addEventListener("wheel", onWheel, { passive: false });
    window.addEventListener("mouseup", handleMouseUp);
    return () => {
      svg.removeEventListener("wheel", onWheel);
      window.removeEventListener("mouseup", handleMouseUp);
    };
  }, [applyTransform, handleMouseUp, mapElement]);

  async function runPredict() {
    setPredicting(true);
    setPredictError(null);
    try {
      setResult(await predictCluster(form));
    } catch (error) {
      if (!isAbort(error)) {
        setPredictError(humanError(error));
      }
    } finally {
      setPredicting(false);
    }
  }

  function randomizeForm() {
    const next = {} as ClusterPredictInput;
    (Object.keys(INITIAL_FORM) as (keyof ClusterPredictInput)[]).forEach((key) => {
      next[key] = Math.round(Math.random() * 1000) / 10;
    });
    setForm(next);
    setResult(null);
    setPredictError(null);
  }

  function clearForm() {
    setForm({ ...INITIAL_FORM });
    setResult(null);
    setPredictError(null);
  }

  if (loading && !status) {
    return (
      <section className="dc">
        <p className="dc-loading">Cargando módulo de clústeres…</p>
      </section>
    );
  }

  if (!status || loadError) {
    return (
      <section className="dc">
        <h1 className="dc-title">Segmentación de distritos del Perú</h1>
        <p className="dc-alert" role="alert">
          {loadError ?? "No se pudo cargar la información del módulo."}
        </p>
      </section>
    );
  }

  const cluster = status.clusters.find((item) => item.id === selectedCluster) ?? status.clusters[0];
  const clusterDistricts = districts.filter((item) => item.cluster === cluster.id);
  const groupedVariables = Array.from(new Set(status.variables.map((item) => item.categoria))).map(
    (categoria) => ({
      categoria,
      items: status.variables.filter((item) => item.categoria === categoria),
    }),
  );

  return (
    <section className="dc">
      <header className="dc-header">
        <div>
          <h1 className="dc-title">Segmentación de distritos del Perú</h1>
          <p className="dc-subtitle">
            Carencias en vivienda, agua, saneamiento, energía y conectividad · Censo 2017
          </p>
        </div>
        <span className="dc-badge">MODELO · K-MEANS · {status.model.n_clusters} CLUSTERS</span>
      </header>

      <div className="dc-tabs" role="tablist" aria-label="Vistas del módulo">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "mapa"}
          className={tab === "mapa" ? "dc-tab is-active" : "dc-tab"}
          onClick={() => setTab("mapa")}
        >
          Mapa
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "clusters"}
          className={tab === "clusters" ? "dc-tab is-active" : "dc-tab"}
          onClick={() => setTab("clusters")}
        >
          Clusters
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "evaluar"}
          className={tab === "evaluar" ? "dc-tab is-active" : "dc-tab"}
          onClick={() => setTab("evaluar")}
        >
          Evaluar distrito
        </button>
      </div>

      {tab === "mapa" ? (
        <div className="dc-map-layout">
          <div className="dc-panel dc-map-panel">
          <div className="dc-filters">
            <label>
              Departamento
              <select
                value={departamento}
                onChange={(event) => {
                  setDepartamento(event.target.value);
                  setProvincia("Todas");
                }}
              >
                {departamentos.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Provincia
              <select value={provincia} onChange={(event) => setProvincia(event.target.value)}>
                {provincias.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Buscar distrito o ubigeo
              <input
                type="search"
                value={busqueda}
                placeholder="Ej. Yauyos, 151021"
                onChange={(event) => setBusqueda(event.target.value)}
              />
            </label>
            <label>
              Colorear por
              <select
                value={modo}
                onChange={(event) => setModo(event.target.value as ColorMode)}
              >
                {COLOR_MODES.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>
            {modo === "Carencia específica" ? (
              <label>
                Variable de carencia
                <select value={variable} onChange={(event) => setVariable(event.target.value)}>
                  {status.variables.map((item) => (
                    <option key={item.key} value={item.key}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}
          </div>

          <p className="dc-caption">
            Mostrando {grouped(filtered.length, 0)} de {grouped(status.dataset.rows, 0)} distritos.
            Pasa el cursor sobre un distrito para ver sus carencias.
          </p>

          <div className="dc-legend">
            {modo === "Prioridad"
              ? status.clusters.map((item) => (
                  <span key={item.id}>
                    <i style={{ background: item.color }} />
                    {item.prioridad}
                  </span>
                ))
              : modo === "Índice de déficit"
                ? [
                    <span key="bajo">
                      <i style={{ background: "#10b981" }} />
                      Menor déficit
                    </span>,
                    <span key="alto">
                      <i style={{ background: "#f87171" }} />
                      Mayor déficit
                    </span>,
                  ]
                : [
                    <span key="bajo">
                      <i style={{ background: "#10b981" }} />0%
                    </span>,
                    <span key="alto">
                      <i style={{ background: "#f87171" }} />100%
                    </span>,
                  ]}
          </div>

          <div className="dc-map-wrap">
            {mapElement}
            <div className="dc-zoom-controls">
              <button type="button" onClick={() => zoomBy(1.5)} aria-label="Acercar">
                +
              </button>
              <span className="mono">{zoom.toFixed(1)}×</span>
              <button
                type="button"
                onClick={() => zoomBy(1 / 1.5)}
                aria-label="Alejar"
                disabled={zoom <= 1}
              >
                −
              </button>
              <button
                type="button"
                onClick={resetZoom}
                aria-label="Restablecer vista"
                disabled={zoom <= 1}
              >
                ↺
              </button>
            </div>
            <p className="dc-map-hint">
              Rueda del ratón para acercar · arrastra para moverte · el alejamiento máximo es Perú completo
            </p>
          </div>

          {hover ? (
            <div
              className="dc-tooltip"
              style={{
                left: Math.min(hover.x + 14, window.innerWidth - 320),
                top: Math.min(hover.y + 14, window.innerHeight - 280),
              }}
            >
              <strong>
                {hover.row.distrito} · {hover.row.provincia}
              </strong>
              <span>
                {hover.row.departamento} · Ubigeo {hover.row.ubigeo}
              </span>
              <span>Cluster: {hover.row.nombre_cluster_ui}</span>
              <span>Prioridad: {hover.row.prioridad}</span>
              <div className="dc-tooltip-grid">
                {status.variables.map((item) => (
                  <span key={item.key}>
                    {item.label}: {grouped(hover.row[item.key as keyof DistrictRow] as number)}%
                  </span>
                ))}
              </div>
            </div>
          ) : null}

          </div>
          <div className="dc-panel dc-table-panel">
            <h2 className="dc-section-title">
              Distritos · {grouped(filtered.length, 0)}
            </h2>
            <DistrictTable rows={filtered} />
          </div>
        </div>
      ) : null}

      {tab === "clusters" ? (
        <div className="dc-stack">
          <div className="dc-panel">
            <h2 className="dc-section-title">Perfiles de los clusters</h2>
            <div className="dc-cards">
              {status.clusters.map((item) => (
                <article
                  key={item.id}
                  className="dc-card"
                  style={{ borderLeftColor: item.color }}
                >
                  <h3>{item.nombre_ui}</h3>
                  <span className="dc-chip" style={{ background: item.color }}>
                    {item.prioridad}
                  </span>
                  <p className="dc-card-meta">
                    {grouped(item.distritos, 0)} distritos · {grouped(item.pct_distritos)}% del total
                    <br />
                    {grouped(item.pct_viviendas)}% de las viviendas
                  </p>
                  <p className="dc-card-desc">{item.descripcion}</p>
                  <p className="dc-card-top">
                    <b>Carencias principales:</b> {item.carencias_principales.join(" · ")}
                  </p>
                </article>
              ))}
            </div>
          </div>

          <div className="dc-panel">
            <label className="dc-inline-field">
              Ver perfil de
              <select
                value={selectedCluster}
                onChange={(event) => setSelectedCluster(Number(event.target.value))}
              >
                {status.clusters.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.nombre_ui}
                  </option>
                ))}
              </select>
            </label>

            <div className="dc-two-cols">
              <div>
                <h3 className="dc-mini-title">Cluster vs. promedio nacional</h3>
                <div className="dc-bars">
                  {status.variables.map((item) => {
                    const value = cluster.perfil[item.key] ?? 0;
                    const national = status.promedio_nacional[item.key] ?? 0;
                    return (
                      <div className="dc-bar-row" key={item.key}>
                        <span className="dc-bar-label">{item.label}</span>
                        <div className="dc-bar-track">
                          <div
                            className="dc-bar-fill is-cluster"
                            style={{ width: `${Math.min(100, value)}%`, background: cluster.color }}
                          />
                          <div
                            className="dc-bar-fill is-national"
                            style={{ width: `${Math.min(100, national)}%` }}
                          />
                        </div>
                        <span className="dc-bar-value mono">
                          {grouped(value)}% / {grouped(national)}%
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
              <div>
                <h3 className="dc-mini-title">Detalle por variable</h3>
                <div className="dc-table-wrap is-short">
                  <table className="dc-table">
                    <thead>
                      <tr>
                        <th>Variable</th>
                        <th>Cluster %</th>
                        <th>Nacional %</th>
                        <th>Dif. pp</th>
                      </tr>
                    </thead>
                    <tbody>
                      {status.variables.map((item) => {
                        const value = cluster.perfil[item.key] ?? 0;
                        const national = status.promedio_nacional[item.key] ?? 0;
                        return (
                          <tr key={item.key}>
                            <td>{item.label}</td>
                            <td className="mono">{grouped(value)}</td>
                            <td className="mono">{grouped(national)}</td>
                            <td className="mono">{grouped(value - national)}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>

            <button
              type="button"
              className="dc-secondary"
              onClick={() => setShowClusterTable((value) => !value)}
            >
              {showClusterTable ? "Ocultar distritos" : `Ver distritos de ${cluster.nombre_ui}`}
            </button>
            {showClusterTable ? (
              <div className="dc-table-wrap">
                <table className="dc-table">
                  <thead>
                    <tr>
                      <th>Ubigeo</th>
                      <th>Distrito</th>
                      <th>Provincia</th>
                      <th>Departamento</th>
                      <th>Índice</th>
                    </tr>
                  </thead>
                  <tbody>
                    {clusterDistricts.map((item) => (
                      <tr key={item.ubigeo}>
                        <td className="mono">{item.ubigeo}</td>
                        <td>{item.distrito}</td>
                        <td>{item.provincia}</td>
                        <td>{item.departamento}</td>
                        <td className="mono">{grouped(item.indice, 2)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </div>
        </div>
      ) : null}

      {tab === "evaluar" ? (
        <div className="dc-stack">
          <div className="dc-panel">
            <h2 className="dc-section-title">Evaluar un distrito nuevo</h2>
            <p className="dc-caption">
              Ingresa los 10 porcentajes de carencia. El resultado se calcula con el modelo
              K-Means entrenado y no se guarda.
            </p>
            <div className="dc-form-grid">
              {groupedVariables.map((group) => (
                <div className="dc-form-group" key={group.categoria}>
                  <h3>{group.categoria}</h3>
                  {group.items.map((item) => (
                    <label key={item.key} title={item.help}>
                      {item.label}
                      <span className="dc-input-wrap">
                        <input
                          type="number"
                          min={0}
                          max={100}
                          step={0.1}
                          value={form[item.key as keyof ClusterPredictInput]}
                          onChange={(event) =>
                            setForm((current) => ({
                              ...current,
                              [item.key]: Number(event.target.value),
                            }))
                          }
                        />
                        <span>%</span>
                      </span>
                    </label>
                  ))}
                </div>
              ))}
            </div>
            <div className="dc-form-actions">
              <button
                type="button"
                className="dc-primary"
                onClick={() => void runPredict()}
                disabled={predicting}
              >
                {predicting ? <Loader2 className="spin" size={16} aria-hidden /> : null}
                {predicting ? "Clasificando…" : "Clasificar distrito"}
              </button>
              <button type="button" className="dc-secondary" onClick={randomizeForm}>
                <Shuffle size={15} aria-hidden />
                Aleatorizar valores
              </button>
              <button type="button" className="dc-secondary" onClick={clearForm}>
                <Eraser size={15} aria-hidden />
                Limpiar datos
              </button>
            </div>
            {predictError ? (
              <p className="dc-alert" role="alert">
                {predictError}
              </p>
            ) : null}
          </div>

          {result ? (
            <div className="dc-panel">
              <div
                className="dc-result-card"
                style={{ borderLeftColor: result.color }}
              >
                <span className="dc-kicker">Resultado de la clasificación</span>
                <h2>{result.nombre_cluster_ui}</h2>
                <span className="dc-chip" style={{ background: result.color }}>
                  {result.prioridad}
                </span>
                <p className="dc-result-meta">
                  Índice de déficit del cluster: {grouped(result.indice, 2)} · Distancia:{" "}
                  {grouped(result.distancia, 2)} · Percentil: {grouped(result.percentil)}%
                  {result.atipico ? " · Caso atípico" : ""}
                </p>
              </div>

              <h3 className="dc-mini-title">Comparación de carencias</h3>
              <div className="dc-bars is-wide">
                {result.comparacion.map((item) => (
                  <div className="dc-bar-row" key={item.variable}>
                    <span className="dc-bar-label">{item.etiqueta}</span>
                    <div className="dc-bar-track">
                      <div
                        className="dc-bar-fill is-district"
                        style={{ width: `${Math.min(100, item.distrito)}%` }}
                      />
                      <div
                        className="dc-bar-fill is-cluster"
                        style={{ width: `${Math.min(100, item.cluster)}%`, background: result.color }}
                      />
                      <div
                        className="dc-bar-fill is-national"
                        style={{ width: `${Math.min(100, item.nacional)}%` }}
                      />
                    </div>
                    <span className="dc-bar-value mono">
                      {grouped(item.distrito)} / {grouped(item.cluster)} / {grouped(item.nacional)}
                    </span>
                  </div>
                ))}
              </div>
              <div className="dc-legend is-inline">
                <span>
                  <i style={{ background: "#60a5fa" }} /> Distrito ingresado
                </span>
                <span>
                  <i style={{ background: result.color }} /> Promedio del cluster
                </span>
                <span>
                  <i style={{ background: "#98a2b3" }} /> Promedio nacional
                </span>
              </div>

              <div className="dc-table-wrap is-short">
                <table className="dc-table">
                  <thead>
                    <tr>
                      <th>Variable</th>
                      <th>Distrito %</th>
                      <th>Cluster %</th>
                      <th>Nacional %</th>
                      <th>Dif. pp</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.comparacion.map((item) => (
                      <tr key={item.variable}>
                        <td>{item.etiqueta}</td>
                        <td className="mono">{grouped(item.distrito)}</td>
                        <td className="mono">{grouped(item.cluster)}</td>
                        <td className="mono">{grouped(item.nacional)}</td>
                        <td className="mono">{grouped(item.brecha_cluster)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="dc-reading">
                <h3 className="dc-mini-title">Lectura del resultado</h3>
                <p>{renderLectura(result.lectura)}</p>
                <p className="dc-caption">
                  Carencias principales del grupo: {result.top_deficits.slice(0, 3).join(" · ")}.
                  Las evaluaciones no se guardan.
                </p>
              </div>
            </div>
          ) : (
            <div className="dc-panel">
              <p className="dc-callout">
                Completa los 10 valores y presiona <b>Clasificar distrito</b> para ver el grupo, su
                prioridad y la comparación de carencias.
              </p>
            </div>
          )}
        </div>
      ) : null}

      <p className="dc-footer">Fuente: INEI — Censos Nacionales 2017. Consulta local.</p>
    </section>
  );
}
