import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api, type Overview, type ToolUse } from "./api";
import { OverviewPanel } from "./OverviewPanel";

type Msg = { role: "user" | "assistant" | "error"; content: string; tools?: ToolUse[] };

const SUGGESTIONS = [
  "Dame un resumen general de las conversaciones",
  "¿Cuáles son los principales motivos de no pago?",
  "¿Qué clientes hicieron promesa de pago y por cuánto?",
  "¿Qué citas con asesor hay agendadas para la próxima semana?",
  "Muéstrame los chats con NPS menor a 7 y explica qué pasó",
];

const SESSION_KEY = "buscador.session";

export default function App() {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(() => sessionStorage.getItem(SESSION_KEY));
  const [overview, setOverview] = useState<Overview | null>(null);
  const [loadingOverview, setLoadingOverview] = useState(true);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.overview().then(setOverview).catch(() => setOverview(null)).finally(() => setLoadingOverview(false));
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const refresh = () => {
    setLoadingOverview(true);
    api.refresh().then(setOverview).catch(() => setOverview(null)).finally(() => setLoadingOverview(false));
  };

  const send = async (text: string) => {
    const question = text.trim();
    if (!question || sending) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: question }]);
    setSending(true);
    try {
      const res = await api.chat(question, sessionId);
      setSessionId(res.session_id);
      sessionStorage.setItem(SESSION_KEY, res.session_id);
      setMessages((m) => [...m, { role: "assistant", content: res.answer, tools: res.tools_used }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "error", content: (e as Error).message }]);
    } finally {
      setSending(false);
    }
  };

  const newConversation = () => {
    if (sessionId) api.reset(sessionId).catch(() => undefined);
    sessionStorage.removeItem(SESSION_KEY);
    setSessionId(null);
    setMessages([]);
  };

  return (
    <div className="layout">
      <OverviewPanel data={overview} loading={loadingOverview} onRefresh={refresh} />
      <main className="chat">
        <header className="chat-header">
          <div>
            <h1>Buscador de conversaciones</h1>
            <p className="muted">Pregunta lo que necesites sobre los chats de AINA con clientes.</p>
          </div>
          <button className="ghost" onClick={newConversation}>+ Nueva conversación</button>
        </header>

        <section className="messages">
          {messages.length === 0 && (
            <div className="empty">
              <p>Prueba con alguna de estas preguntas:</p>
              <div className="suggestions">
                {SUGGESTIONS.map((s) => (
                  <button key={s} className="chip" onClick={() => send(s)}>{s}</button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`bubble ${m.role}`}>
              {m.role === "assistant" ? (
                <>
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown>
                  {m.tools && m.tools.length > 0 && (
                    <details className="tools">
                      <summary>Consultas realizadas ({m.tools.length})</summary>
                      <ul>
                        {m.tools.map((t, j) => (
                          <li key={j}>
                            <code>{t.herramienta}</code> {Object.keys(t.parametros).length > 0 && <span>{JSON.stringify(t.parametros)}</span>}
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </>
              ) : (
                <p>{m.content}</p>
              )}
            </div>
          ))}
          {sending && <div className="bubble assistant typing">Consultando los datos…</div>}
          <div ref={endRef} />
        </section>

        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault();
            send(input);
          }}
        >
          <textarea
            value={input}
            placeholder="Escribe tu pregunta… (Enter para enviar, Shift+Enter para nueva línea)"
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(input);
              }
            }}
            rows={2}
          />
          <button type="submit" disabled={sending || !input.trim()}>Enviar</button>
        </form>
      </main>
    </div>
  );
}
