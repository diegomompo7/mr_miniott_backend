# Arquitectura

Cómo está construido `mr_miniott_backend`: qué piezas tiene, cómo se conectan y por qué. Describe el código a 2026-12-30.

| Documento | Responde a |
|---|---|
| **ARQUITECTURA.md** (este) | ¿Qué piezas hay y cómo se conectan? |
| [LOGICA_DE_NEGOCIO.md](LOGICA_DE_NEGOCIO.md) | ¿Qué reglas se cumplen y por qué? |
| [FUNCIONALIDAD.md](FUNCIONALIDAD.md) | ¿Qué se puede hacer y con qué ruta? |
| [GUIA.md](GUIA.md) | ¿Cómo se construyó, paso a paso y línea por línea? |

## 1. El sistema de un vistazo

El backend es una API que guarda la **información** de unos vídeos de clases de baile. Los **archivos** de vídeo no pasan por él: están en Mux, una plataforma de vídeo externa.

```mermaid
flowchart LR
    admin["Navegador del administrador"]
    publico["Web pública"]
    api["Backend FastAPI (Railway)"]
    db[("PostgreSQL (Supabase)")]
    auth["Supabase Auth"]
    mux["Mux"]

    admin -->|"1. Inicia sesión"| auth
    admin -->|"2. Gestiona vídeos y catálogo, con token"| api
    admin -->|"3. Sube el archivo"| mux
    publico -->|"Consulta vídeos y catálogo"| api
    api -->|"Lee y guarda"| db
    api -->|"Descarga las claves públicas"| auth
    api -->|"Prepara, consulta, renombra y borra"| mux
    mux -->|"Avisa de los cambios (webhook)"| api
```

| Pieza | Responsabilidad | Estado |
|---|---|---|
| Backend (este repositorio) | Datos de los vídeos, catálogo, permisos y comunicación con Mux | Publicado |
| PostgreSQL en Supabase | Guardar los datos | En uso |
| Supabase Auth | Contraseña, código del móvil y emisión de tokens | En uso |
| Mux | Guardar, convertir y reproducir los vídeos | En uso |
| Zona de administración (`mr_miniott_cms`, repositorio aparte) | Pantallas del administrador | En desarrollo |
| Web pública | Pantallas para ver los vídeos | Pendiente |

## 2. Tecnologías

| Tecnología | Para qué se usa aquí |
|---|---|
| Python 3.15 y FastAPI | La API y su documentación interactiva (`/docs`) |
| Pydantic y pydantic-settings | Validar lo que entra y lo que sale, y leer la configuración |
| SQLAlchemy (asíncrono) y asyncpg | Leer y escribir en PostgreSQL |
| httpx | Llamar a la API de Mux |
| PyJWT | Comprobar los tokens de Supabase Auth |
| uv, Ruff y pytest | Dependencias, estilo y tests |

Las versiones exactas están en [uv.lock](../uv.lock).

## 3. Organización del código

El código se divide por **temas** (vídeos, catálogo, autenticación) y, dentro de cada tema, por **capas**.

```text
src/mr_miniott_backend/
├── main.py            Crea la aplicación y une todas las piezas
├── core/              Lo común: configuración, CORS y mensajes de consola
├── db/                Conexión con la base de datos
├── auth/              Comprobar que quien llama es el administrador
├── catalog/           Artistas, estilos, tipos de clase y brandings
└── videos/            Vídeos
    └── providers/     Comunicación con la plataforma de vídeo (Mux)
```

### Las cuatro capas

| Capa | Archivo | Qué hace | Qué no hace |
|---|---|---|---|
| Router | `router.py` | Recibe la petición, llama al servicio y convierte sus errores en códigos HTTP | Aplicar reglas de negocio |
| Schemas | `schemas.py` | Define y valida la forma de los datos que entran y salen | Consultar la base de datos |
| Service | `service.py` | Aplica las reglas de negocio | Conocer códigos HTTP |
| Models | `models.py` | Describe las tablas | Tomar decisiones |

El servicio avisa de un problema con un **error con nombre propio**, y el router lo traduce. Ejemplo: al borrar el estilo Bachata mientras algún vídeo lo usa, [catalog/service.py](../src/mr_miniott_backend/catalog/service.py) lanza `CatalogItemInUseError` y [catalog/router.py](../src/mr_miniott_backend/catalog/router.py) responde `409`. Así las reglas se pueden probar sin levantar un servidor.

`auth/` no tiene `models.py`, porque el backend no guarda usuarios. Tiene en su lugar [dependencies.py](../src/mr_miniott_backend/auth/dependencies.py), con el control de acceso `require_admin`.

## 4. Arranque de la aplicación

[main.py](../src/mr_miniott_backend/main.py) prepara todo una sola vez y lo comparte entre las peticiones.

| Orden | Qué pasa | Si falla |
|---|---|---|
| 1 | Al cargar el archivo se lee `CORS_ALLOW_ORIGINS` y se activa CORS | La aplicación no arranca |
| 2 | Se lee y valida el resto de la configuración | La aplicación no arranca. El error dice qué variable falla, sin mostrar su valor |
| 3 | Se prepara la conexión con la base de datos | No falla aquí: la conexión se abre con la primera consulta |
| 4 | Se prepara el cliente de las claves públicas de Supabase | No falla aquí: las claves se descargan con el primer token |
| 5 | Se abre el cliente de Mux | No arranca si faltan `MUX_TOKEN_ID` o `MUX_TOKEN_SECRET` |

Por los puntos 3 y 4, que la aplicación arranque **no** demuestra que llegue a Supabase. Para eso existe `GET /health/db`.

CORS se configura aparte, en `CorsSettings`, porque tiene que estar listo antes de que la aplicación empiece a arrancar.

## 5. Recorrido de una petición

Ejemplo: el administrador crea el vídeo "Bachata combo".

```mermaid
sequenceDiagram
    participant A as Navegador del administrador
    participant R as Router y require_admin
    participant S as Service
    participant D as PostgreSQL
    participant M as Mux

    A->>R: POST /admin/videos con token y datos
    R->>R: Comprueba el token y valida los datos
    R->>S: create_video
    S->>D: ¿Existen artista, estilo, tipo y branding?
    S->>M: Prepara una subida
    M-->>S: Enlace de subida e identificador up1
    S->>D: Guarda el vídeo como uploading
    S-->>R: Vídeo y enlace
    R-->>A: 201 con upload_url
    A->>M: PUT del archivo al enlace
```

Después, Mux procesa el archivo y avisa al backend:

```mermaid
sequenceDiagram
    participant M as Mux
    participant W as POST /webhooks/mux
    participant S as Service
    participant D as PostgreSQL

    M->>W: Aviso firmado, por ejemplo video.asset.ready
    W->>W: Comprueba la firma
    W->>S: sync_from_webhook con up1 y as1
    S->>D: Busca el vídeo y bloquea su fila
    S->>M: ¿Cuál es su estado real?
    M-->>S: Listo, con playback_id y duración
    S->>D: Guarda ready
    W-->>M: 204
```

El contenido del aviso solo sirve para saber **de qué vídeo** habla. El estado siempre se pregunta a Mux, porque los avisos pueden llegar repetidos o desordenados.

## 6. Modelo de datos

```mermaid
erDiagram
    artists ||--o{ videos : "artist_id"
    styles ||--o{ videos : "style_id"
    class_types ||--o{ videos : "class_type_id"
    brandings ||--o{ videos : "branding_id"

    videos {
        bigint id PK
        text title
        text description "opcional"
        bigint artist_id FK
        bigint style_id FK
        bigint class_type_id FK
        bigint branding_id FK
        text provider
        text provider_upload_id "opcional, único"
        text provider_video_id "opcional, único"
        text playback_id "opcional"
        text thumbnail_url "opcional"
        boolean is_published
        text status
        integer duration_seconds "opcional"
        bigint size_bytes
        timestamptz created_at
        timestamptz updated_at
    }
```

Las cuatro tablas de catálogo son iguales: `id`, `name` (único) y `created_at`. En el código comparten la clase `CatalogItem` de [catalog/models.py](../src/mr_miniott_backend/catalog/models.py).

- **Cada vídeo tiene exactamente uno de cada**: un artista, un estilo, un tipo de clase y un branding. Una pareja, como "Felipe y Tiago", es un solo artista.
- **Las claves foráneas usan `RESTRICT`**: la base de datos impide borrar un elemento del catálogo que esté en uso.
- **No hay migraciones en el repositorio.** Las tablas se crean y cambian en el panel de Supabase, y [videos/models.py](../src/mr_miniott_backend/videos/models.py) se ajusta a mano. El SQL aplicado está en la sección 8.3 de la [guía](GUIA.md).
- Según esa guía, la base de datos también limita `provider` (`mux` o `vimeo`), `status` (los cuatro estados) y `size_bytes` (mayor que 0). Esas restricciones no aparecen en los modelos de Python.

## 7. La plataforma de vídeo es intercambiable

El servicio de vídeos no llama a Mux directamente. Usa un "enchufe" común, `VideoProvider`, definido en [providers/base.py](../src/mr_miniott_backend/videos/providers/base.py):

| Operación | Qué hace |
|---|---|
| `create_upload` | Prepara una subida y devuelve el enlace |
| `get_state` | Devuelve el estado actual del vídeo |
| `update_title` | Cambia el título en la plataforma |
| `delete` | Borra el vídeo de la plataforma |

[providers/mux.py](../src/mr_miniott_backend/videos/providers/mux.py) es la única implementación que existe. `VIDEO_PROVIDER` solo admite `mux`.

**Para añadir Vimeo** harían falta estos cambios:

1. Un adaptador nuevo en `videos/providers/` con las cuatro operaciones.
2. Admitir `vimeo` en `VIDEO_PROVIDER` y añadir sus credenciales en [core/config.py](../src/mr_miniott_backend/core/config.py).
3. Elegir el adaptador en [providers/factory.py](../src/mr_miniott_backend/videos/providers/factory.py), que hoy siempre abre Mux.
4. Si se quieren avisos automáticos, una ruta de webhook propia con su comprobación de firma.

Solo hay **una plataforma activa a la vez**. Cada vídeo recuerda la suya en `provider`, y con otra activa no se puede refrescar, renombrar ni borrar (respuesta `409`).

## 8. Seguridad

### Quién puede entrar

| Rutas | Protección |
|---|---|
| `/videos`, `/catalog`, `/health` | Ninguna: son públicas y de solo lectura |
| `/admin/...` | Token del administrador (`require_admin`) |
| `/webhooks/mux` | Firma de Mux |

Las rutas `/docs` y `/openapi.json`, que FastAPI activa por defecto, también son públicas. Muestran qué rutas hay, pero no permiten saltarse el token.

### Token del administrador

El login ocurre entre el navegador y Supabase Auth. El backend nunca ve la contraseña: solo comprueba el token en [auth/service.py](../src/mr_miniott_backend/auth/service.py).

| Comprobación | Si no se cumple |
|---|---|
| Firmado por nuestro proyecto de Supabase, solo con el algoritmo ES256 | `401` |
| Sin caducar, y con el emisor y el destinatario correctos | `401` |
| Pertenece al usuario `ADMIN_USER_ID` | `403` |
| Se inició sesión con el código del móvil (`aal2`), si `ADMIN_REQUIRE_MFA` está activo | `403` |
| Se han podido descargar las claves públicas de Supabase | `503` |

Las claves públicas se guardan en memoria 5 minutos, así que no se descargan en cada petición. Como el token se comprueba sin preguntar a Supabase, **cerrar sesión no lo invalida**: sigue sirviendo hasta que caduca.

### Otras medidas

- **Webhook:** firma HMAC-SHA256 calculada con un secreto compartido. Se rechazan los avisos con más de 5 minutos de diferencia. Sin secreto configurado, o con uno vacío, se rechazan todos.
- **CORS:** los navegadores solo pueden llamar a la API desde las webs de `CORS_ALLOW_ORIGINS`. Si está vacía, desde ninguna. CORS solo afecta a navegadores: no sustituye al token.
- **Base de datos:** según la guía, RLS está activo sin reglas y la Data API de Supabase está apagada. Solo se llega a los datos a través del backend.
- **Secretos:** van en variables de entorno, y `.env` no se sube a git.

## 9. Configuración

| Variable | Obligatoria | Por defecto | Para qué sirve |
|---|---|---|---|
| `DATABASE_URL` | Sí | — | Conexión con PostgreSQL |
| `SUPABASE_URL` | Sí | — | Comprobar los tokens. Con `https://` y sin barra final |
| `ADMIN_USER_ID` | Sí | — | UUID del único administrador |
| `MUX_TOKEN_ID`, `MUX_TOKEN_SECRET` | Sí | — | Credenciales de Mux |
| `ADMIN_REQUIRE_MFA` | No | `true` | Exigir el código del móvil |
| `MUX_WEBHOOK_SECRET` | No | — | Comprobar los avisos de Mux. Sin él, `/webhooks/mux` responde `503` |
| `MUX_TEST_MODE` | No | `false` | Vídeos de prueba gratuitos: 10 s como máximo y borrados a las 24 h |
| `CORS_ALLOW_ORIGINS` | No | vacía | Webs que pueden llamar a **esta API**, separadas por comas |
| `VIDEO_UPLOAD_CORS_ORIGIN` | No | `*` | Web que puede subir archivos **a Mux** |
| `VIDEO_PROVIDER` | No | `mux` | Plataforma activa |
| `LOG_LEVEL` | No | `INFO` | Nivel mínimo de los mensajes de consola |

Hay una plantilla en [.env.example](../.env.example).

## 10. Publicación

```mermaid
flowchart LR
    pr["Pull request"] --> ci1["CI: Ruff y pytest"]
    ci1 --> merge["Fusión en master"]
    merge --> ci2["CI en master"]
    ci2 -->|"verde"| railway["Railway despliega"]
    ci2 -->|"rojo"| stop["Sigue la versión anterior"]
```

- El CI está en [.github/workflows/ci.yml](../.github/workflows/ci.yml). No necesita secretos: los tests no usan la base de datos ni Mux.
- Railway se configura en su panel, no en el repositorio. Ejecuta `fastapi run src/mr_miniott_backend/main.py` y usa `/health` para saber si el despliegue ha ido bien.
- Los valores actuales de cada variable hay que consultarlos en el panel de Railway.

## 11. Decisiones principales

| Decisión | Motivo | Coste |
|---|---|---|
| El archivo va directo del navegador a Mux | El servidor no carga con archivos de varios GB | El vídeo existe en la base de datos antes de tener contenido |
| Login con Supabase Auth | No guardar contraseñas ni programar la verificación en dos pasos | Dependencia de Supabase |
| Un solo administrador, por configuración | Es lo que el proyecto necesita y evita una tabla de usuarios | Añadir otro obliga a cambiar el código |
| Adaptador de plataforma de vídeo | Poder pasar de Mux a Vimeo sin tocar las reglas | Una capa más |
| Preguntar siempre el estado a Mux | Los avisos repetidos o desordenados no causan errores | Una llamada extra por aviso |
| `httpx` en lugar de librerías oficiales | Todas las plataformas se llaman igual y de forma asíncrona | Las respuestas se interpretan a mano |

Los límites conocidos del sistema están en la sección 7 de [LOGICA_DE_NEGOCIO.md](LOGICA_DE_NEGOCIO.md).
