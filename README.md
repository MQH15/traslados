# Buscador de conversaciones

Agente conversacional para que el equipo consulte, en lenguaje natural, las conversaciones
que el asistente virtual **AINA** tuvo con clientes y la información relacionada
(citas, promesas de pago, NPS y base de gestión de clientes).

- **Backend:** Python 3.10+ con FastAPI, arquitectura hexagonal (puertos y adaptadores).
- **IA:** modelo desplegado en Azure AI Foundry, con *tool calling* (el modelo decide qué consulta hacer).
- **Datos:** biblioteca de SharePoint (Microsoft Graph). También puede leer la carpeta local `data/` o MongoDB.
- **Chat:** un solo archivo `index.html` (HTML + JavaScript). Sin login.

## Estructura del proyecto

```
traslados/
├── index.html                      Chat (se abre con doble clic o en http://localhost:8000)
├── requirements.txt / requirements-dev.txt
├── .env.example                    Plantilla de configuración (copiar como .env)
├── data/                           Copia local de las colecciones (no se sube a git)
├── tests/
└── src/
    ├── domain/                     NÚCLEO: entidades y reglas de negocio puras
    │   ├── models.py               Chat, Message, Customer, Appointment, PaymentPromise, NpsResponse
    │   └── nps.py                  Cálculo del índice NPS
    ├── application/                NÚCLEO: casos de uso y contratos
    │   ├── ports/
    │   │   ├── inbound/            Puertos de entrada (lo que la app ofrece)
    │   │   │   └── use_cases.py    AskAgentUseCase, DashboardUseCase
    │   │   └── outbound/           Puertos de salida (lo que la app necesita)
    │   │       ├── repository.py   ConversationDataRepository, RawDocumentReader
    │   │       ├── llm.py          LLMPort
    │   │       └── session_store.py SessionStore
    │   └── services/               Implementan los puertos de entrada
    │       ├── agent_service.py    Bucle del agente: pregunta → herramientas → respuesta
    │       ├── agent_tools.py      Herramientas que el modelo puede invocar
    │       ├── query_service.py    Consultas de negocio sobre las colecciones
    │       └── dashboard_service.py Indicadores del panel
    ├── adapters/
    │   ├── inbound/http/routes.py  Adaptador de entrada: API REST (FastAPI)
    │   └── outbound/               Adaptadores de salida (implementan los puertos de salida)
    │       ├── persistence/        SharePoint (Graph), carpeta local, MongoDB, mapeo y caché
    │       ├── llm/aifoundry_llm.py Azure AI Foundry
    │       └── session/            Historial de sesiones en memoria
    ├── config.py                   Lectura de variables de entorno
    ├── bootstrap.py                Raíz de composición: conecta puertos con adaptadores
    └── main.py                     Crea la aplicación FastAPI
```

### Reglas de dependencia

```
adapters/inbound  ──►  application/ports/inbound  ◄──  application/services  ──►  application/ports/outbound  ◄──  adapters/outbound
                                                              │
                                                              ▼
                                                           domain
```

- `domain` no importa nada del proyecto ni de frameworks.
- `application` solo importa `domain` y sus propios puertos. No conoce FastAPI, OpenAI, httpx, SharePoint ni Mongo.
- Los adaptadores implementan un puerto (heredan de la clase abstracta) y solo se instancian en `bootstrap.py`.
- El adaptador HTTP solo ve los puertos de entrada (`AskAgentUseCase`, `DashboardUseCase`), no los servicios concretos.
- Para cambiar de fuente de datos o de modelo se crea un adaptador nuevo y se registra en `bootstrap.py`;
  el núcleo no cambia. `tests/test_agent.py` verifica estas reglas automáticamente.

### Herramientas del agente

| Herramienta | Para qué sirve |
|---|---|
| `resumen_general` | Totales de chats, promesas, citas, NPS, nodos finales |
| `buscar_clientes` | Filtra la base `du_customer_proc` (riesgo, producto, mora, prioridad) |
| `ficha_cliente` | Todo sobre un cliente por CIC o DNI |
| `listar_chats` | Chats por fecha, estado, nodo final, resultado o NPS |
| `ver_conversacion` | Transcripción completa de un chat |
| `buscar_en_mensajes` | Búsqueda de texto en todos los mensajes |
| `motivos_no_pago` | Motivos de no pago declarados |
| `listar_citas` | Citas con asesor |
| `listar_promesas_pago` | Promesas de pago con montos y cuotas |
| `estadisticas_nps` | Promedio, índice NPS y distribución |

## Estructura esperada en SharePoint

En la biblioteca de documentos, la misma estructura que la carpeta `data/`
(un archivo JSON por documento; también acepta un JSON con un arreglo o JSON Lines por archivo):

```
<SHAREPOINT_ROOT_FOLDER>/
├── chats/
├── appointments/
├── payments/
├── nps/
└── du_customer_proc/
```

### Permisos en Microsoft Entra ID

1. Entra ID → **Registros de aplicaciones** → Nuevo registro.
2. **Permisos de API** → Microsoft Graph → *Permisos de aplicación* → `Sites.Read.All`
   (o `Sites.Selected` y dar acceso solo a ese sitio) → **Conceder consentimiento de administrador**.
3. **Certificados y secretos** → nuevo secreto de cliente.
4. Copia *Id. de directorio (inquilino)*, *Id. de aplicación (cliente)* y el secreto en `.env`.

`SHAREPOINT_HOSTNAME` y `SHAREPOINT_SITE_PATH` salen de la URL del sitio:
`https://empresa.sharepoint.com/sites/Cobranzas` → `empresa.sharepoint.com` y `sites/Cobranzas`.

## Instalación

Todos los comandos se ejecutan en PowerShell desde la raíz del proyecto (`D:\traslados`).

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
```

Luego completa `.env` con `AIFOUNDRY_ENDPOINT`, `AIFOUNDRY_API_KEY` y `AIFOUNDRY_MODEL`
(y las variables de SharePoint si usas `DATA_SOURCE=sharepoint`).

## Ejecución

```powershell
.venv\Scripts\activate
uvicorn src.main:create_app --factory --host 0.0.0.0 --port 8000
```

Deja esa ventana abierta y abre el chat de cualquiera de estas dos formas:

- Doble clic en **`index.html`** (se conecta a `http://localhost:8000`).
- En el navegador, http://localhost:8000. Tu equipo entra con `http://<IP-de-tu-equipo>:8000`
  (la IP la ves con `ipconfig`).

Si alguien abre `index.html` desde **otro** equipo, debe cambiar la línea
`const API_URL = "http://localhost:8000";` al inicio del `<script>` por la IP del equipo donde corre el backend.

Durante el desarrollo puedes agregar `--reload` para que se reinicie al guardar cambios.

Si tus compañeros no pueden entrar, abre el puerto en el Firewall de Windows (PowerShell como administrador):

```powershell
New-NetFirewallRule -DisplayName "Buscador" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
```

## Pruebas

```powershell
.venv\Scripts\activate
pytest
```

Las pruebas usan la carpeta `data/` y un modelo falso, así que no consumen Azure.

## Notas

- El HTML no guarda claves: la API key de Foundry y las credenciales de SharePoint solo viven en `.env`.
- Los datos se leen de SharePoint y se guardan en caché `CACHE_TTL_SECONDS` (10 min por defecto).
  El botón **Actualizar** del panel fuerza la recarga.
- Con `MASK_PII=true` el agente no recibe DNI ni teléfonos completos.
- Las fechas `created_at`/`updated_at` vienen en UTC y se muestran en hora de Lima (`TIMEZONE`).
- No hay login: publícalo solo en la red interna.
