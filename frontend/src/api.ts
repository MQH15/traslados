export type ToolUse = { herramienta: string; parametros: Record<string, unknown> };
export type ChatResponse = { session_id: string; answer: string; tools_used: ToolUse[] };
export type Overview = {
  periodo: { desde: string | null; hasta: string | null };
  total_chats: number;
  promesas_de_pago: number;
  monto_total_prometido: number;
  citas_agendadas: number;
  respuestas_nps: number;
  nps_promedio: number | null;
  indice_nps: number | null;
  motivos_no_pago_registrados: number;
  datos_cargados_en: string | null;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Error ${res.status}`);
  }
  return res.json();
}

export const api = {
  chat: (message: string, sessionId: string | null) =>
    request<ChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify({ message, session_id: sessionId }),
    }),
  reset: (sessionId: string) => request(`/sessions/${sessionId}`, { method: "DELETE" }),
  overview: () => request<Overview>("/overview"),
  refresh: () => request<Overview>("/refresh", { method: "POST" }),
};
