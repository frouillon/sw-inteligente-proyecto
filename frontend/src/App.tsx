import { useState } from "react";
import { modules } from "./registry/modulesRegistry";

export default function App() {
  // permite abrir un módulo directo con #<id> (ej. /#tourism-forecast)
  const [activeId, setActiveId] = useState(() => window.location.hash.slice(1) || modules[0]?.id || "lima-housing");
  const active = modules.find((item) => item.id === activeId) ?? modules[0];

  if (!active) {
    return <p className="main">No hay módulos registrados.</p>;
  }

  const ActiveModule = active.Component;

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-title">
            <span className="brand-mark">ML-LAB</span>
            <span> // UNMSM</span>
          </div>
          <p className="brand-sub">Laboratorio modular</p>
        </div>
        <p className="nav-kicker">Módulos</p>
        <nav className="nav-list" aria-label="Módulos del laboratorio">
          {modules.map((item) => {
            const Icon = item.icon;
            const isActive = item.id === active.id;
            return (
              <button
                key={item.id}
                type="button"
                className={isActive ? "nav-item is-active" : "nav-item"}
                aria-current={isActive ? "page" : undefined}
                onClick={() => setActiveId(item.id)}
              >
                <Icon size={16} aria-hidden />
                <span className="nav-label">{item.label}</span>
                <span className={item.badge === "READY" ? "nav-badge is-ready" : "nav-badge"}>
                  {item.badge}
                </span>
              </button>
            );
          })}
        </nav>
      </aside>
      <main className="main">
        <ActiveModule />
      </main>
    </div>
  );
}
