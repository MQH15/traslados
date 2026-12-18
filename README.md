# Buscador de conversaciones

Agente conversacional para que el equipo consulte, en lenguaje natural, las conversaciones
que el asistente virtual **AINA** tuvo con clientes y la información relacionada
(citas, promesas de pago, NPS y base de gestión de clientes).

- **Backend:** Python 3.11+ con FastAPI, arquitectura hexagonal.
- **IA:** modelo desplegado en Azure AI Foundry, con *tool calling* (el modelo decide qué consulta hacer).
- **Datos:** biblioteca de SharePoint (Microsoft Graph). También puede leer la carpeta local `data/` o MongoDB.
- **Frontend:** React + Vite. Sin login.

## Arquitectura

```
backend/app
├── domain/                     Entidades y reglas de negocio puras (Chat, Customer, NPS...)
├── application/
│   ├── ports/                  Interfaces (puertos)
│   │   ├── inbound.py          Lo que la app ofrece: preguntar al agente, ver resumen
│   │   ├── repository.py       Acceso a datos (ConversationDataRepository, RawDocumentReader)
│   │   ├── llm.py              Modelo de lenguaje (LLMPort)
│   │   └── sessions.py         Memoria de las conversaciones con el equipo
│   └── use_cases/
│       ├── queries.py          Consultas de negocio sobre las colecciones
│       ├── tools.py            Herramientas que el modelo puede invocar
│       ├── agent.py            Bucle del agente (pregunta → herramientas → respuesta)
│       └── dashboard.py        Resumen para el panel lateral
├── infrastructure/             Adaptadores de salida
│   ├── data_sources/           SharePoint (Graph), carpeta local, MongoDB, mapeo + caché
│   ├── llm/aifoundry.py        Azure AI Foundry (API v1 compatible con OpenAI)
│   └── memory/                 Sesiones en memoria
├── api/routes.py               Adaptador de entrada HTTP (FastAPI)
├── bootstrap.py                Une puertos y adaptadores según la configuración
└── config.py                   Variables de entorno
```

El dominio y los casos de uso no conocen SharePoint, Mongo ni Azure: para cambiar de fuente
o de modelo solo se agrega un adaptador y se registra en `bootstrap.py`.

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
4. Copia *Id. de directorio (inquilino)*, *Id. de aplicación (cliente)* y el secreto en `backend/.env`.

`SHAREPOINT_HOSTNAME` y `SHAREPOINT_SITE_PATH` salen de la URL del sitio:
`https://empresa.sharepoint.com/sites/Cobranzas` → `empresa.sharepoint.com` y `sites/Cobranzas`.

## Instalar y ejecutar (Windows, sin Docker)

Requisitos: **Python 3.10+** y **Node.js 20+** (solo para compilar el frontend).

1. Doble clic en **`instalar.bat`** (o `powershell -ExecutionPolicy Bypass -File .\instalar.ps1`).
   Crea el entorno virtual, instala dependencias, compila el frontend y crea `backend\.env`.
2. Completa `backend\.env` con `AIFOUNDRY_ENDPOINT`, `AIFOUNDRY_API_KEY` y `AIFOUNDRY_MODEL`
   (y las variables de SharePoint si usas `DATA_SOURCE=sharepoint`).
3. Doble clic en **`iniciar.bat`**. El agente queda en http://localhost:8000 y el script muestra
   la dirección `http://<IP-del-equipo>:8000` que puede usar tu equipo en la red interna.

Un solo proceso sirve la API y el frontend. Para cambiar el puerto: `.\iniciar.ps1 -Port 9000`.
Si tus compañeros no pueden entrar, abre el puerto en el Firewall de Windows (como administrador):

```powershell
New-NetFirewallRule -DisplayName "Buscador" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
```

### Dejarlo corriendo siempre (opcional)

Para que arranque solo al encender el servidor, crea una tarea en el **Programador de tareas**
de Windows: desencadenador "Al iniciar el sistema", acción `iniciar.bat`, y marca
"Ejecutar tanto si el usuario inició sesión como si no".

### Modo desarrollo

```powershell
# Terminal 1
cd backend; .\.venv\Scripts\activate
uvicorn app.main:create_app --factory --reload --port 8000
# Terminal 2
cd frontend; npm run dev        # http://localhost:5173 con recarga en caliente
```

### Pruebas

```powershell
cd backend; .\.venv\Scripts\activate; pytest
```

Las pruebas usan la carpeta `data/` y un modelo falso, así que no consumen Azure.

## Notas

- Los datos se leen de SharePoint y se guardan en caché `CACHE_TTL_SECONDS` (10 min por defecto).
  El botón **Actualizar** del panel fuerza la recarga.
- Con `MASK_PII=true` el agente no recibe DNI ni teléfonos completos.
- Las fechas `created_at`/`updated_at` vienen en UTC y se muestran en hora de Lima (`TIMEZONE`).
- No hay login: publícalo solo en la red interna o detrás de un proxy con acceso restringido.
