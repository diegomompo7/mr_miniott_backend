# Funcionalidad

Qué se puede hacer con la API de `mr_miniott_backend` y con qué ruta. Describe el código a 2026-12-30.

El porqué de cada regla está en [LOGICA_DE_NEGOCIO.md](LOGICA_DE_NEGOCIO.md), y las piezas técnicas en [ARQUITECTURA.md](ARQUITECTURA.md).

| Entorno | Dirección base |
|---|---|
| Local | `http://127.0.0.1:8000` |
| Publicado | `https://mr-miniott-backend-production.up.railway.app` (siempre con `https://`) |

La documentación interactiva está en `/docs`. Los identificadores y fechas de los ejemplos son inventados.

## 1. Resumen

| Quién | Qué puede hacer | Ruta |
|---|---|---|
| Público | Ver los vídeos disponibles y filtrarlos | `GET /videos` |
| Público | Ver un vídeo | `GET /videos/{video_id}` |
| Público | Ver el catálogo | `GET /catalog` |
| Administrador | Comprobar su sesión | `GET /admin/me` |
| Administrador | Ver todos los vídeos | `GET /admin/videos` |
| Administrador | Ver un vídeo en cualquier estado | `GET /admin/videos/{video_id}` |
| Administrador | Crear un vídeo y obtener el enlace de subida | `POST /admin/videos` |
| Administrador | Actualizar el estado de un vídeo | `POST /admin/videos/{video_id}/refresh-status` |
| Administrador | Editar un vídeo | `PATCH /admin/videos/{video_id}` |
| Administrador | Borrar un vídeo | `DELETE /admin/videos/{video_id}` |
| Administrador | Añadir un elemento al catálogo | `POST /admin/catalog/{kind}` |
| Administrador | Renombrar un elemento del catálogo | `PATCH /admin/catalog/{kind}/{item_id}` |
| Administrador | Borrar un elemento del catálogo | `DELETE /admin/catalog/{kind}/{item_id}` |
| Mux | Avisar de un cambio | `POST /webhooks/mux` |
| Railway y desarrolladores | Comprobar que la API funciona | `GET /health`, `GET /health/db` |

## 2. Respuestas comunes

Todas las rutas `/admin/...` necesitan esta cabecera, con el token que da Supabase Auth al iniciar sesión:

```http
Authorization: Bearer <token>
```

| Código | Cuándo | `detail` |
|---|---|---|
| `401` | No hay token | `Not authenticated` |
| `401` | Token no válido o caducado | `Invalid or expired access token` |
| `403` | El token es de otro usuario | `Admin access required` |
| `403` | Falta el código del móvil | `Two-step verification required` |
| `503` | No se pueden descargar las claves de Supabase | `Could not load the Supabase Auth public keys` |

Los errores tienen siempre la misma forma:

```json
{"detail": "Video not found"}
```

La excepción es el `422` por datos mal formados, donde `detail` es una **lista** con cada campo erróneo. El frontend tiene que admitir las dos formas, porque también hay un `422` con texto (ver "Crear un vídeo").

## 3. Público

### Ver el catálogo — `GET /catalog`

Devuelve las cuatro listas en orden alfabético.

```json
{
  "artists": [{"id": 1, "name": "Felipe y Tiago"}, {"id": 2, "name": "Jessica"}],
  "styles": [{"id": 1, "name": "Bachata"}],
  "class_types": [{"id": 1, "name": "Combo"}],
  "brandings": [{"id": 1, "name": "Rolerotation"}]
}
```

### Ver los vídeos — `GET /videos`

Devuelve los vídeos listos y publicados, del más nuevo al más antiguo. Los filtros son opcionales y se pueden combinar: `artist_id`, `style_id`, `class_type_id` y `branding_id`.

Ejemplo: `GET /videos?artist_id=2&style_id=1`

```json
[
  {
    "id": 7,
    "title": "Bachata combo",
    "description": null,
    "artist_id": 2,
    "style_id": 1,
    "class_type_id": 1,
    "branding_id": 1,
    "provider": "mux",
    "playback_id": "pb1",
    "thumbnail_url": "https://image.mux.com/pb1/thumbnail.jpg",
    "duration_seconds": 185,
    "created_at": "2026-12-30T10:00:00Z"
  }
]
```

- Los vídeos traen los **identificadores** del catálogo. Para mostrar los nombres hay que cruzarlos con `GET /catalog`.
- No se devuelve una dirección de reproducción, sino el `playback_id` que usa el reproductor de Mux.
- Un filtro que no sea un número responde `422`.

### Ver un vídeo — `GET /videos/{video_id}`

Devuelve un solo vídeo con los mismos campos. Responde `404 Video not found` si no existe, no está listo o está oculto.

## 4. Administrador: vídeos

### Comprobar la sesión — `GET /admin/me`

```json
{"user_id": "3f6c1d2e-8a4b-4c5d-9e7f-0a1b2c3d4e5f", "aal": "aal2"}
```

`aal2` significa que se entró con contraseña y código del móvil. `aal1`, solo con contraseña.

### Crear un vídeo — `POST /admin/videos`

| Campo | Obligatorio | Reglas |
|---|---|---|
| `title` | Sí | De 1 a 255 caracteres |
| `description` | No | Texto o `null` |
| `artist_id`, `style_id`, `class_type_id`, `branding_id` | Sí | Tienen que existir en el catálogo |
| `size_bytes` | Sí | Tamaño del archivo, mayor que 0 |
| `is_published` | No | `true` si no se indica |

Petición:

```json
{
  "title": "Bachata combo",
  "artist_id": 2,
  "style_id": 1,
  "class_type_id": 1,
  "branding_id": 1,
  "size_bytes": 52428800
}
```

Respuesta `201`:

```json
{
  "video": {
    "id": 7,
    "title": "Bachata combo",
    "description": null,
    "artist_id": 2,
    "style_id": 1,
    "class_type_id": 1,
    "branding_id": 1,
    "provider": "mux",
    "status": "uploading",
    "is_published": true,
    "playback_id": null,
    "thumbnail_url": null,
    "duration_seconds": null,
    "size_bytes": 52428800,
    "created_at": "2026-12-30T10:00:00Z",
    "updated_at": "2026-12-30T10:00:00Z"
  },
  "upload_url": "https://..."
}
```

| Error | Cuándo |
|---|---|
| `422` con una lista | Falta un campo o no es válido |
| `422` `artist_id does not exist` | Ese elemento del catálogo no existe. El texto nombra el campo |
| `502` `Video platform is not available` | Mux ha fallado. No se guarda nada |

> `upload_url` **solo se devuelve aquí**. Ninguna otra ruta lo vuelve a dar. Si se pierde antes de subir el archivo, hay que borrar el vídeo y crearlo de nuevo.

### Subir el archivo

Se hace directamente contra Mux, no contra esta API: una petición `PUT` a `upload_url` con el archivo como cuerpo. No lleva el token del administrador.

El recorrido completo:

1. `POST /admin/videos` crea el vídeo 7 y devuelve `upload_url`.
2. El navegador envía el archivo con `PUT` a `upload_url`.
3. Mux procesa el vídeo y avisa al backend, que actualiza el estado.
4. Al llegar a `ready`, el vídeo aparece en `GET /videos` si está publicado.

En local, Mux no puede llegar a `127.0.0.1`. El paso 3 se sustituye por abrir la lista del administrador o refrescar el estado.

### Ver todos los vídeos — `GET /admin/videos`

Devuelve todos los vídeos, en cualquier estado, con los mismos campos que `video` en la respuesta anterior. Antes de responder actualiza los que siguen en `uploading` o `processing`. Si Mux falla, la lista se devuelve igual.

### Ver un vídeo — `GET /admin/videos/{video_id}`

Devuelve lo guardado, sin preguntar a Mux. Responde `404` si no existe.

### Actualizar el estado — `POST /admin/videos/{video_id}/refresh-status`

Pregunta a Mux y devuelve el vídeo actualizado. No lleva cuerpo. Si el vídeo ya está en `ready` o `error`, lo devuelve sin preguntar.

### Editar — `PATCH /admin/videos/{video_id}`

Se envían solo los campos que cambian: `title`, `description`, los cuatro del catálogo o `is_published`.

| Quiero… | Cuerpo |
|---|---|
| Ocultar el vídeo | `{"is_published": false}` |
| Cambiar el título, también en Mux | `{"title": "Bachata combo 2"}` |
| Vaciar la descripción | `{"description": null}` |

Los campos que no se pueden editar, como `size_bytes`, **se ignoran sin dar error**.

### Borrar — `DELETE /admin/videos/{video_id}`

Borra el vídeo de Mux y de la base de datos. Responde `204`, sin cuerpo. No se puede deshacer.

### Errores de estas rutas

| Código | `detail` | Ver uno | Refrescar | Editar | Borrar |
|---|---|---|---|---|---|
| `404` | `Video not found` | Sí | Sí | Sí | Sí |
| `409` | `Video belongs to another platform` | — | Sí | Solo si cambia el título | Sí |
| `422` | Lista, o `<campo> does not exist` | Lista | Lista | Los dos | Lista |
| `502` | `Video platform is not available` | — | Sí | Solo si cambia el título | Sí |

## 5. Administrador: catálogo

`{kind}` indica la lista, siempre en singular:

| `kind` | Lista |
|---|---|
| `artist` | Artistas |
| `style` | Estilos |
| `class_type` | Tipos de clase |
| `branding` | Brandings |

| Acción | Petición | Respuesta correcta |
|---|---|---|
| Añadir | `POST /admin/catalog/style` con `{"name": "Zouk"}` | `201` `{"id": 4, "name": "Zouk"}` |
| Renombrar | `PATCH /admin/catalog/style/4` con `{"name": "Zouk Lambada"}` | `200` `{"id": 4, "name": "Zouk Lambada"}` |
| Borrar | `DELETE /admin/catalog/style/4` | `204` sin cuerpo |

| Código | `detail` | Cuándo |
|---|---|---|
| `404` | `Item not found` | Renombrar o borrar algo que no existe |
| `409` | `Name already exists` | El nombre ya está en esa lista, aunque cambien las mayúsculas |
| `409` | `Item is used by one or more videos` | Borrar algo que usa algún vídeo |
| `422` | Lista | Nombre vacío o demasiado largo, o `kind` desconocido (por ejemplo `styles`) |

Para **leer** el catálogo, el administrador usa la ruta pública `GET /catalog`.

## 6. Avisos de Mux — `POST /webhooks/mux`

La usa Mux, no las personas. Necesita la cabecera `Mux-Signature`.

| Código | Cuándo |
|---|---|
| `204` | Aviso procesado, o ignorado porque no afecta a ningún vídeo nuestro |
| `400` `Invalid webhook signature` | Firma ausente, incorrecta o con más de 5 minutos de diferencia |
| `502` `Video platform is not available` | Mux no responde al preguntarle el estado |
| `503` `Webhook is not configured` | `MUX_WEBHOOK_SECRET` no existe o está vacía |

Eventos que se tienen en cuenta:

- `video.upload.asset_created`, `video.upload.errored` y `video.upload.cancelled`
- `video.asset.created`, `video.asset.ready`, `video.asset.errored` y `video.asset.deleted`

## 7. Comprobaciones de salud

| Ruta | Qué demuestra un `200` con `{"status": "ok"}` |
|---|---|
| `GET /health` | La aplicación está en marcha. No comprueba nada más |
| `GET /health/db` | La aplicación llega a la base de datos |

## 8. Lo que todavía no hace

- Vídeos en Vimeo: solo funciona Mux.
- Más de un administrador, o cuentas para el público.
- Paginación y búsqueda por texto.
- Sustituir el archivo de un vídeo que ya existe.
- Volver a obtener el enlace de subida de un vídeo ya creado.
