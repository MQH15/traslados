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
├── data/                           Copia local de las colecciones, una carpeta por día (no se sube a git)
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

## Estructura de los datos

La carpeta `data/` y la biblioteca de SharePoint usan la misma estructura: una carpeta por día
de carga y, dentro, una carpeta por colección (un archivo JSON por documento; también acepta
un JSON con un arreglo o JSON Lines):

```
data/                               (o <SHAREPOINT_ROOT_FOLDER>/ en SharePoint)
├── 2026-12-17/
│   ├── appointments/
│   ├── chats/
│   ├── du_customer_proc/
│   ├── nps/
│   └── payments/
└── 2026-12-18/
    └── ...
```

- Solo se leen carpetas con nombre `AAAA-MM-DD`; cualquier otra carpeta se ignora.
- Se leen **todos** los días y se conservan todos los registros. Cada documento queda marcado con
  su día de carga.
- Un cliente puede aparecer en varios días de `du_customer_proc`: el agente ve su historial completo
  (cómo cambiaron su mora, clasificación, deudas y declaraciones) y la ficha muestra la situación
  más reciente junto con el detalle día por día. Las búsquedas de clientes revisan todos los días
  y agrupan por cliente.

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
python -m venv venv
venv\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
```

Luego completa `.env` con `AIFOUNDRY_ENDPOINT`, `AIFOUNDRY_API_KEY` y `AIFOUNDRY_MODEL`
(y las variables de SharePoint si usas `DATA_SOURCE=sharepoint`).

## Ejecución

El chat (`index.html`) no trabaja solo: necesita que el backend esté corriendo en algún equipo,
porque ahí viven la API key de Foundry y el acceso a SharePoint. Para levantarlo:

```powershell
venv\Scripts\activate
uvicorn src.main:create_app --factory --host 0.0.0.0 --port 8000
```

Deja esa ventana abierta y abre el chat con doble clic en `index.html` o en http://localhost:8000.
Durante el desarrollo puedes agregar `--reload` para que se reinicie al guardar cambios.

## Uso por el equipo

Hay dos formas. La recomendada es la primera.

### Opción A: un servidor compartido (recomendada)

Una sola persona (o una PC/VM que siempre esté encendida) levanta el backend y el resto
**no instala nada**: solo abre el navegador.

1. En el equipo servidor, sigue *Instalación* y *Ejecución*.
2. Averigua su IP con `ipconfig` (por ejemplo `10.20.30.40`).
3. Abre el puerto en el Firewall de Windows (PowerShell como administrador):

   ```powershell
   New-NetFirewallRule -DisplayName "Buscador" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
   ```
4. Comparte el enlace `http://10.20.30.40:8000` con el equipo.

Para no tener que ejecutar `uvicorn` a mano cada vez, crea una tarea en el **Programador de tareas**
de Windows en ese equipo: desencadenador *Al iniciar el sistema*, programa `D:\traslados\venv\Scripts\python.exe`,
argumentos `-m uvicorn src.main:create_app --factory --host 0.0.0.0 --port 8000`, iniciar en `D:\traslados`,
y marca *Ejecutar tanto si el usuario inició sesión como si no*.

Si más adelante quieren que funcione fuera de la red interna, el mismo comando sirve para publicarlo
en Azure App Service (comando de inicio: `uvicorn src.main:create_app --factory --host 0.0.0.0 --port 8000`),
con las variables de `.env` cargadas como *configuración de la aplicación*.

### Opción B: cada persona lo ejecuta en su PC

Cada miembro del equipo:

1. Clona el repositorio (`git clone <url>`) y entra a la carpeta.
2. Sigue *Instalación*: crea su propio `venv` y su propio `.env` con las claves
   (el `.env` no se sube a git; compártelo por un canal seguro, no por correo ni chat abierto).
3. Ejecuta `uvicorn` y abre `index.html`.

Con `DATA_SOURCE=sharepoint` todos ven los mismos datos. Con `DATA_SOURCE=local` cada uno necesita
su propia copia de `data/`.

## Pruebas

```powershell
venv\Scripts\activate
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
