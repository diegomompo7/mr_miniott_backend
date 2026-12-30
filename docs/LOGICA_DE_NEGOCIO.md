# Lógica de negocio

Las reglas que cumple `mr_miniott_backend`, con ejemplos. Describe el código a 2026-12-30.

Las rutas están en [FUNCIONALIDAD.md](FUNCIONALIDAD.md), y las piezas técnicas en [ARQUITECTURA.md](ARQUITECTURA.md).

Todos los ejemplos usan el mismo vídeo:

| Dato | Valor |
|---|---|
| Identificador | `7` |
| Título | `Bachata combo` |
| Subida en Mux | `up1` |
| Vídeo en Mux (*asset*) | `as1` |
| Código de reproducción (`playback_id`) | `pb1` |

## 1. Conceptos

| Concepto | Qué es |
|---|---|
| **Vídeo** | Una clase de baile: su información está en la base de datos y su archivo, en Mux |
| **Catálogo** | Las cuatro listas con las que se clasifica cada vídeo |
| **Artista** | Quien da la clase. Una pareja, como "Felipe y Tiago", cuenta como un solo artista |
| **Estilo** | Bachata, Salsa, Kizomba, Zouk… |
| **Tipo de clase** | Combo, Styling, Stretching, Technique… |
| **Branding** | Rolerotation, High Technic… |
| **Administrador** | La única persona que puede crear, cambiar y borrar |
| **Público** | Cualquiera, sin iniciar sesión. Solo puede consultar |

## 2. Quién ve cada vídeo

Un vídeo es público solo si cumple **las dos condiciones**: está listo (`status = ready`) y está publicado (`is_published = true`).

| `status` | `is_published` | ¿Lo ve el público? | ¿Lo ve el administrador? |
|---|---|---|---|
| `ready` | `true` | **Sí** | Sí |
| `ready` | `false` | No | Sí |
| `uploading`, `processing` o `error` | cualquiera | No | Sí |

- **Publicar es automático.** `is_published` vale `true` si no se indica otra cosa, así que el vídeo aparece al público en cuanto Mux termina de procesarlo. Para revisarlo antes, hay que crearlo con `is_published: false`.
- **Un vídeo oculto responde `404`**, igual que uno que no existe. Así no se revela que está ahí.
- **Ocultar no bloquea la reproducción.** Los vídeos se crean en Mux con reproducción pública. Quien ya tenga el `playback_id` puede seguir viendo el vídeo aunque se despublique. Para retirarlo del todo hay que borrarlo.

## 3. Estados de un vídeo

```mermaid
stateDiagram-v2
    [*] --> uploading: Se crea el vídeo
    uploading --> processing: Mux ha recibido el archivo
    processing --> ready: Mux ha terminado
    uploading --> error: Subida fallida, cancelada o caducada
    processing --> error: Mux no puede procesarlo
    ready --> error: El vídeo se ha borrado en Mux
```

El diagrama muestra el camino habitual. El backend no obliga a seguirlo: guarda lo que Mux responda en cada momento, así que un vídeo corto puede pasar de `uploading` a `ready` directamente.

| Estado | Qué significa | Qué dice Mux |
|---|---|---|
| `uploading` | Se espera el archivo | La subida existe, pero todavía no hay vídeo |
| `processing` | Mux lo está convirtiendo | El vídeo existe y aún no está listo |
| `ready` | Se puede reproducir | `ready` |
| `error` | No se puede reproducir | Subida con error, cancelada o caducada, vídeo con error, o vídeo que ya no existe |

Al pasar a `ready` se guardan el `playback_id`, la duración redondeada a segundos y la dirección de la miniatura. Si más tarde pasa a `error`, esos datos se conservan.

### Cómo se actualiza el estado

| Vía | Cuándo ocurre | Qué vídeos actualiza |
|---|---|---|
| **Aviso de Mux** (webhook) | Solo, en cuanto algo cambia | El del aviso, **en cualquier estado** |
| **Lista del administrador** | Al abrir `GET /admin/videos` | Todos los que están en `uploading` o `processing` |
| **Refresco manual** | Al llamar a `refresh-status` | Ese vídeo, si está en `uploading` o `processing` |

`ready` y `error` son estados **finales** para las dos últimas vías: no vuelven a preguntar a Mux. Solo un aviso de Mux puede cambiarlos. Por eso, si se pierde el aviso de que `as1` se ha borrado en Mux, el vídeo 7 seguirá en `ready`.

Las lecturas públicas y `GET /admin/videos/{video_id}` nunca preguntan a Mux: devuelven lo guardado.

## 4. Reglas de los vídeos

### Crear

1. El título es obligatorio: de 1 a 255 caracteres, sin contar los espacios de los extremos, que se quitan.
2. Artista, estilo, tipo de clase y branding son obligatorios y **tienen que existir**.
3. El tamaño (`size_bytes`) es obligatorio y mayor que 0. Se guarda el valor que envía el navegador, sin compararlo con el archivo real.
4. La descripción es opcional.

El orden importa: **primero se comprueba el catálogo y después se llama a Mux**. Si el artista 99 no existe, la respuesta es `422 artist_id does not exist` y en Mux no queda ninguna subida a medias.

### Editar

- Solo cambian los campos enviados. `{"is_published": false}` oculta el vídeo y no toca nada más.
- La descripción se puede vaciar con `{"description": null}`. Los demás campos no admiten `null`.
- El archivo y el tamaño no se pueden cambiar. Para sustituir el archivo hay que crear otro vídeo.
- Si cambia el título, también se cambia en Mux, y **Mux va primero**. Si Mux falla, no se guarda ningún cambio de esa petición.

| Petición sobre el vídeo 7 | ¿Se llama a Mux? |
|---|---|
| `{"title": "Bachata combo 2"}` | Sí |
| `{"title": "Bachata combo"}` (el mismo título) | No |
| `{"style_id": 2}` | No |
| `{"title": "Otro"}` cuando el vídeo aún no existe en Mux | No |

### Borrar

El borrado es definitivo: no hay papelera. **Primero se borra en Mux y después en la base de datos.** Al revés, un fallo dejaría en Mux un vídeo del que ya no sabríamos nada.

| Situación | Resultado |
|---|---|
| Mux borra el vídeo | Se borra la fila: `204` |
| El vídeo ya no existía en Mux | Se borra la fila: `204` |
| Mux falla | **No se borra nada**: `502`. Se puede reintentar |
| Todavía no se había subido el archivo | Se borra solo la fila: `204` |

### Listar

- El orden es siempre del más nuevo al más antiguo.
- Los filtros del público se **suman**: `?artist_id=1&style_id=2` devuelve los vídeos que cumplen las dos cosas.
- Un filtro con un identificador que no existe devuelve una lista vacía, no un error.
- No hay paginación: se devuelven todos.
- Si Mux falla mientras se abre la lista del administrador, **la lista se muestra igual** con el último estado conocido, y el fallo queda en la consola.

## 5. Reglas del catálogo

1. El nombre es obligatorio: de 1 a 255 caracteres, sin contar los espacios de los extremos.
2. **No se repite dentro de la misma lista**, sin distinguir mayúsculas. Con `Salsa` creada, `salsa` se rechaza con `409`. Los acentos sí cuentan.
3. El mismo nombre sí puede estar en dos listas distintas, por ejemplo como estilo y como branding.
4. Se puede cambiar solo las mayúsculas de un elemento, de `salsa` a `Salsa`: no choca consigo mismo.
5. **No se puede borrar un elemento que use algún vídeo**, aunque ese vídeo esté oculto o en `error`. La respuesta es `409`. Antes hay que cambiar o borrar esos vídeos.
6. Renombrar un elemento afecta a todos sus vídeos, porque los vídeos guardan el identificador y no el nombre.

Las listas salen en orden alfabético.

## 6. Reglas de acceso

- Hay **un único administrador**, definido por `ADMIN_USER_ID`. Cualquier otro usuario de Supabase recibe `403`, aunque su token sea válido.
- El administrador necesita contraseña **y** código del móvil, salvo que `ADMIN_REQUIRE_MFA` sea `false` (pensado solo para pruebas locales).
- Los avisos de Mux no usan token, sino firma. Si la firma no es válida, no se toca nada.

Qué se responde a Mux depende de si sirve de algo que lo reintente. Mux repite durante 24 horas los avisos que no reciben una respuesta 2xx:

| Caso | Respuesta | ¿Interesa que lo repita? |
|---|---|---|
| Vídeo actualizado | `204` | No |
| Evento que no usamos, o vídeo que no es nuestro | `204` | No: repetirlo no cambiaría nada |
| Mux no contesta al preguntarle el estado | `502` | Sí: es un fallo pasajero |
| Falta configurar el secreto | `503` | Sí: funcionará cuando se configure |
| Firma no válida | `400` | No viene de Mux, o ha caducado |

## 7. Límites conocidos

Comportamientos del código actual que conviene conocer. Algunos son decisiones y otros son mejoras posibles.

| # | Situación | Qué pasa hoy |
|---|---|---|
| 1 | Se cambia el título de un vídeo en `error` porque ya no existe en Mux | Responde `502` siempre y no guarda ningún cambio de esa petición. Los demás campos sí se pueden editar si no se envía un título nuevo |
| 2 | Dos peticiones crean **a la vez** el mismo nombre de catálogo | Si es idéntico, la base de datos rechaza la segunda, que responde `500` en lugar de `409`. Si solo cambian las mayúsculas, pueden guardarse las dos, porque la base de datos sí las distingue |
| 3 | La base de datos falla justo después de llamar a Mux | Responde `500`. Al crear, queda en Mux una subida sin usar. Al renombrar, Mux se queda con el título nuevo y la base de datos con el antiguo |
| 4 | Se borra un vídeo cuyo archivo aún se está subiendo | Se borra la fila, pero no se cancela la subida. Si termina, el vídeo queda en Mux sin estar en nuestra lista |
| 5 | Una subida caduca sin que llegue el archivo | El webhook no trata ese caso. Pasa a `error` al abrir la lista del administrador o al refrescar |
| 6 | Hay muchos vídeos pendientes | La lista del administrador pregunta a Mux por ellos de uno en uno, así que tarda más |
| 7 | Hay muchos vídeos en total | Las listas los devuelven todos, sin paginar |
| 8 | El administrador cierra sesión | Su token sigue sirviendo hasta que caduca |
| 9 | Se despublica un vídeo | Deja de salir en la API, pero sigue siendo reproducible con su `playback_id` |

## 8. Dónde está cada regla

| Regla | Código | Tests |
|---|---|---|
| Visibilidad, estados, crear, editar y borrar | [videos/service.py](../src/mr_miniott_backend/videos/service.py) | [test_video_service.py](../tests/test_video_service.py) |
| Validación de los datos de un vídeo | [videos/schemas.py](../src/mr_miniott_backend/videos/schemas.py) | [test_videos.py](../tests/test_videos.py) |
| Traducción de los estados de Mux | [providers/mux.py](../src/mr_miniott_backend/videos/providers/mux.py) | [test_mux_provider.py](../tests/test_mux_provider.py) |
| Firma y eventos de Mux | [providers/mux_webhook.py](../src/mr_miniott_backend/videos/providers/mux_webhook.py) | [test_mux_webhook.py](../tests/test_mux_webhook.py) |
| Catálogo | [catalog/service.py](../src/mr_miniott_backend/catalog/service.py) | [test_catalog.py](../tests/test_catalog.py) (solo las rutas: el servicio se sustituye por uno falso) |
| Acceso del administrador | [auth/service.py](../src/mr_miniott_backend/auth/service.py) | [test_auth.py](../tests/test_auth.py) |
