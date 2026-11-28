import "./slotPlaceholder.css";

type SlotPlaceholderProps = {
  title: string;
  ownerHint: string;
};

export default function SlotPlaceholder({ title, ownerHint }: SlotPlaceholderProps) {
  return (
    <section className="sp">
      <p className="sp-kicker">SLOT LIBRE</p>
      <h1>{title}</h1>
      <p className="sp-lead">
        Este espacio está libre para {ownerHint}. El módulo todavía no tiene vista ni modelo.
      </p>
      <ol>
        <li>
          Crea la carpeta del módulo en <code>src/modules/&lt;nombre&gt;/</code> con su vista en React.
        </li>
        <li>
          Registra la entrada en <code>src/registry/modulesRegistry.tsx</code> con id, etiqueta y badge.
        </li>
        <li>
          Monta el router en <code>backend/app/main.py</code> con el prefijo{" "}
          <code>/api/modules/&lt;id&gt;</code>.
        </li>
      </ol>
      <p className="sp-note">
        El punto de partida del backend es <code>backend/app/modules/template_module</code>.
      </p>
    </section>
  );
}
