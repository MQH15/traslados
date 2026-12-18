import type { Overview } from "./api";

const money = (n: number) => `S/ ${n.toLocaleString("es-PE", { minimumFractionDigits: 2 })}`;

export function OverviewPanel({
  data,
  loading,
  onRefresh,
}: {
  data: Overview | null;
  loading: boolean;
  onRefresh: () => void;
}) {
  const cards = data
    ? [
        { label: "Conversaciones", value: data.total_chats },
        { label: "Promesas de pago", value: data.promesas_de_pago },
        { label: "Monto prometido", value: money(data.monto_total_prometido) },
        { label: "Citas con asesor", value: data.citas_agendadas },
        { label: "NPS promedio", value: data.nps_promedio ?? "–" },
        { label: "Índice NPS", value: data.indice_nps ?? "–" },
      ]
    : [];
  return (
    <aside className="overview">
      <div className="overview-header">
        <h2>Resumen</h2>
        <button className="ghost" onClick={onRefresh} disabled={loading} title="Volver a leer SharePoint">
          {loading ? "Actualizando…" : "↻ Actualizar"}
        </button>
      </div>
      {!data && !loading && <p className="muted">No se pudieron cargar los datos.</p>}
      <div className="cards">
        {cards.map((c) => (
          <div className="card" key={c.label}>
            <span className="card-value">{c.value}</span>
            <span className="card-label">{c.label}</span>
          </div>
        ))}
      </div>
      {data && (
        <p className="muted small">
          Chats del {data.periodo.desde ?? "–"} al {data.periodo.hasta ?? "–"}
          <br />
          Datos leídos: {data.datos_cargados_en ?? "–"}
        </p>
      )}
    </aside>
  );
}
