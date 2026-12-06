# Evaluación técnica del bot de entrenamientos de Telegram

Informe de revisión de código · 29 de noviembre de 2026 · Código revisado: `src/` (≈3.200 líneas, Python 3.13, python-telegram-bot)

## 1. Resumen ejecutivo

El bot recibe una descripción de entrenamiento con `/entreno`, la convierte en un modelo (`Workout`), asigna a cada ejercicio una imagen de la carpeta de caché, deja que el usuario corrija las asignaciones y renderiza una ficha visual con Pillow que envía por Telegram.

La arquitectura es razonable y bastante más cuidada que la media de los bots de este tipo. Los problemas relevantes se concentran en cuatro zonas:

- **Seguridad operativa:** el token del bot se escribe en los logs.
- **Integridad de la caché de imágenes:** una acción de administración puede destruir imágenes reales y el modo `mock` ensucia la caché de forma permanente.
- **Parser:** falla con los formatos de entrenamiento más comunes (`3x30s`, `4x400m`, listas separadas por comas), incluido el ejemplo de la propia ayuda del bot.
- **Entrega de la ficha:** se envía como foto, y Telegram reduce las fotos de gran tamaño.

Hay 18 hallazgos: 4 críticos, 5 importantes y 9 menores. Los cuatro críticos se pueden resolver en una tarde. El Anexo A contiene un parche del parser ya verificado y el Anexo B una batería de 57 casos de prueba.

## 2. Alcance y método

- **Revisado:** todos los módulos de `src/` (arranque, configuración, handlers, servicios de imagen, parser, renderer, utilidades, paleta).
- **No revisado:** la carpeta real de caché de imágenes (no venía en el archivo), el `.env`, el `Dockerfile` y el despliegue, y el archivo `requirements.txt` (no está incluido en el ZIP).
- **Verificado ejecutando código:** el comportamiento del parser con entradas reales, el riesgo de sobrescritura de imágenes, la contaminación de la caché por placeholders, el tamaño de las fichas renderizadas y el parche del parser con la batería de tests.
- **Limitaciones del entorno:** `rapidfuzz` y `filelock` no estaban instalados, así que los sustituí por stubs; por tanto la puntuación difusa **no** se ha ejecutado de verdad y las conclusiones sobre ella (H-06) vienen del análisis del código. La API de Telegram tampoco se ha ejecutado: lo que se afirma sobre ella procede de lectura de código y documentación.

## 3. Valoración general

Puntos fuertes que conviene preservar:

- **Flujo de confirmación bien diseñado.** Resolver, previsualizar, corregir y confirmar, con claves estables `bloque:índice` que impiden que una corrección desalinee el render final.
- **Caché cuidadosa a nivel de archivos.** Escrituras atómicas (`tmp` + `os.replace`), un `FileLock` por ejercicio y doble comprobación dentro del bloqueo.
- **Resiliencia de la capa de Telegram.** Reintentos para `RetryAfter`, `TimedOut` y `NetworkError`, división de textos largos y respuestas tolerantes a callbacks caducados.
- **Arranque defensivo.** Validación de configuración, comprobación de directorios escribibles, cuarentena de la persistencia corrupta y heartbeat para el healthcheck.
- **Trabajo pesado fuera del bucle de eventos** (`asyncio.to_thread`) y sesiones versionadas con validación de esquema.

Puntos débiles, en orden de importancia: lo descrito en la tabla siguiente.

## 4. Tabla de hallazgos

| ID | Gravedad | Área | Resumen | Esfuerzo estimado |
| --- | --- | --- | --- | --- |
| H-01 | Crítica | Seguridad | Token de Telegram en `logs/bot.log` vía `httpx` | 5 min |
| H-02 | Crítica | Caché | "Regenerar imagen" sobrescribe imágenes reales | 1–2 h |
| H-03 | Crítica | Caché | Placeholders del modo `mock` se vuelven imágenes "reales" | 2–3 h |
| H-04 | Crítica | Parser | `3x30s`, `4x400m` y listas con comas se interpretan mal | 1–2 h |
| H-05 | Importante | Entrega | Ficha enviada como foto: Telegram la reduce | 30 min |
| H-06 | Importante | Imágenes | Coincidencias difusas devuelven variantes equivocadas sin avisar | 3–4 h |
| H-07 | Importante | Rendimiento | Cada consulta reescanea y reparsea toda la caché | 2 h |
| H-08 | Importante | Concurrencia | Procesamiento secuencial de updates | 1 h |
| H-09 | Importante | Estado | Botones huérfanos tras reiniciar | 1 h |
| H-10 | Menor | Render | Fuentes dependientes del sistema | 30 min |
| H-11 | Menor | Render | Miniaturas deformadas | 15 min |
| H-12 | Menor | Producto | Prompt crudo y título fijo en la ficha | 30 min |
| H-13 | Menor | Parser | Notas, pesos e intensidades sin soporte | 2 h |
| H-14 | Menor | Parser | Limpieza agresiva del nombre | 15 min |
| H-15 | Menor | Operación | Logs sin rotación, configuración duplicada, respuesta a desconocidos | 1 h |
| H-16 | Menor | UX | Botones del teclado interpretados como búsquedas | 15 min |
| H-17 | Menor | Mantenimiento | Código muerto y duplicado | 1 h |
| H-18 | Menor | Calidad | Sin tests, sin `requirements.txt` ni CI | 3–4 h |

## 5. Hallazgos críticos

### H-01 · El token del bot se escribe en los logs

**Dónde:** `src/config.py`, función `configurar_logging`.

**Qué ocurre.** `logging.basicConfig(level=logging.INFO, ...)` configura el logger raíz en nivel INFO. La librería HTTP que usa python-telegram-bot (`httpx`) registra en INFO cada petición saliente con su URL completa. La API de Telegram incluye el token en la ruta (`https://api.telegram.org/bot<TOKEN>/getUpdates`). Con el polling activo se hace una petición cada pocos segundos, de modo que el token queda escrito en `logs/bot.log` de forma continua y sin límite.

**Impacto.** Cualquiera con acceso de lectura a los logs (copias de seguridad, un volumen compartido en el NAS, un repositorio donde se haya subido `logs/` por error, un log pegado en un foro pidiendo ayuda) puede tomar el control del bot.

**Cómo comprobarlo.** En el servidor:

```bash
grep -rEn "bot[0-9]{6,}:[A-Za-z0-9_-]{30,}" logs/ | head -3
```

**Arreglo.** Bajar el nivel de los loggers ruidosos y, como defensa adicional, añadir un filtro que enmascare el token en cualquier mensaje:

```python
# src/config.py, al final de configurar_logging()
for nombre in ("httpx", "httpcore"):
    logging.getLogger(nombre).setLevel(logging.WARNING)


class OcultarToken(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if TOKEN and TOKEN != "PON_AQUI_TU_TOKEN":
            record.msg = record.getMessage().replace(TOKEN, "***")
            record.args = ()
        return True


for handler in logging.getLogger().handlers:
    handler.addFilter(OcultarToken())
```

**Si ya hay logs antiguos:** si el comando anterior devuelve resultados, regenera el token con @BotFather (`/revoke`), actualiza el `.env` y borra o depura los logs existentes. Añade `logs/`, `.env` y `data/` al `.gitignore`.

### H-02 · "Regenerar imagen" destruye imágenes reales

**Dónde:** `src/services/image_provider.py` (`regenerar_imagen`) y `src/handlers/admin.py` (`recibir_ejercicio`).

**Qué ocurre.** La acción de administración "Regenerar imagen" busca la imagen del ejercicio con coincidencia exacta y, si existe, calcula como destino **el mismo archivo**. Después guarda en él un placeholder generado con Pillow (`generate_mock_exercise_image`). No comprueba si el archivo existente era un placeholder o una imagen real, no pide confirmación y no guarda copia.

**Evidencia.** Reproducido: se creó `piernas__sentadilla.png` (una imagen verde de 300×300) y se invocó `regenerar_imagen("sentadilla")`. El archivo conservó su nombre pero pasó a medir 420×420 con fondo negro (el placeholder). La imagen original se perdió.

**Impacto.** Un administrador que escriba el nombre de un ejercicio con imagen real, por curiosidad o para "refrescarla", pierde esa imagen definitiva. Si la carpeta está en un NAS sin versionado ni papelera, la pérdida es irrecuperable. Además, la función tiene un nombre que sugiere "volver a generar con IA", cuando solo puede producir un placeholder.

**Arreglo recomendado (en tres capas):**

1. **Marcar los placeholders** al generarlos, con un metadato PNG, para poder distinguirlos siempre de una imagen real:

```python
from PIL import PngImagePlugin

MARCA_PLACEHOLDER = "club-placeholder"


def _atomic_save(image, path, placeholder: bool = False) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.{os.getpid()}.tmp"
    pnginfo = None
    if placeholder:
        pnginfo = PngImagePlugin.PngInfo()
        pnginfo.add_text(MARCA_PLACEHOLDER, "1")
    try:
        image.save(tmp_path, format="PNG", pnginfo=pnginfo)
        os.replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def es_placeholder(path: str) -> bool:
    try:
        with Image.open(path) as im:
            return im.info.get(MARCA_PLACEHOLDER) == "1"
    except OSError:
        return False
```

2. **Negarse a sobrescribir una imagen real** en `regenerar_imagen`:

```python
if imagen is not None and not es_placeholder(imagen.path):
    raise ImageProviderError(
        "Esa imagen no es un placeholder. Archívala primero si quieres reemplazarla."
    )
```

3. **Archivar en lugar de borrar.** Una función `archivar_imagen(path)` que mueva el archivo a `.trash/AAAAMMDD-HHMMSS_nombre.png` (ya hay precedente: `listar_imagenes` ignora las carpetas ocultas). `invalidar_cache_imagen` debería usarla. Hoy esa función no se invoca desde ningún sitio, pero cualquier futuro botón "Eliminar" heredaría el borrado definitivo.

Además, exige una confirmación explícita ("¿Seguro? Esta imagen es real") en el panel de administración.

**Los placeholders que ya existen en la caché** no tienen la marca. Para detectarlos conviene un script de una sola vez que liste los PNG de exactamente `STYLE.exercise_image_size` (420×420) cuyo píxel en el margen interior coincida con `PALETTE.primary_rgb`, y que se revise a mano antes de marcarlos o moverlos.

### H-03 · Los placeholders del modo `mock` contaminan la caché

**Dónde:** `LocalMockImageProvider.get_image` y `resolve_exercise_image` en `image_provider.py`.

**Qué ocurre.** En modo `mock` (el valor por defecto), cuando un ejercicio no tiene imagen el sistema genera un placeholder y lo **guarda en la misma carpeta que las imágenes reales**, con nombre canónico. A partir de ese momento ese archivo es indistinguible de una imagen real para todo el resto del programa.

**Evidencia.** Reproducido con un typo: `"sentadila bulgara"` creó `sentadila_bulgara.png` y se reportó como `source="mock"`. En la segunda llamada el mismo archivo se devolvió como `source="cache"`.

**Consecuencias en cadena:**

- Cada error tipográfico y cada ejercicio nuevo deja un PNG basura permanente, que crece sin límite.
- El usuario que revisa la previsualización ve `origen: cache` y asume que es una imagen buena.
- Los placeholders participan en la búsqueda por sufijo y difusa (H-06): pueden ser devueltos como "mejor coincidencia" para consultas parecidas, incluso cuando existiría una opción real aproximada.
- Cuando más tarde añadas la imagen real de ese ejercicio con el mismo nombre, hay que sustituir a mano el placeholder, ya que `regenerar_imagen` no puede hacerlo (genera otro placeholder).
- Las estadísticas del panel de administración ("Imágenes en caché: N") incluyen basura.

**Arreglo recomendado:**

- Guardar los placeholders en una carpeta aparte (`.placeholders/`), que `listar_imagenes` ya ignora por empezar por punto. Las imágenes reales y los placeholders no se mezclan nunca.
- O, mejor aún, no persistirlos: generar el placeholder al vuelo en memoria cada vez que haga falta. Es barato (una imagen 420×420) y evita el problema por completo.
- Marcar siempre el origen como `mock` / "sin imagen real" en la previsualización y en la ficha final, con un aviso visible.
- Registrar los ejercicios sin imagen en un archivo (`data/ejercicios_sin_imagen.jsonl` con fecha, ejercicio y usuario) y mostrarlo en el panel de administración. Es la lista de tareas pendientes para completar la librería.
- Añadir una acción de administración para subir una imagen real (por ejemplo, enviar una foto al bot con el pie `grupo__ejercicio`), de modo que la librería se pueda mantener sin acceso al sistema de archivos.

### H-04 · El parser interpreta mal los formatos más habituales

**Dónde:** `src/services/workout_parser.py`.

**Qué ocurre.** Hay dos fallos de fondo, ambos reproducidos:

1. **Los números pegados a una unidad no se reconocen.** Las expresiones regulares para series×repeticiones, duración y distancia usan `\b` (límite de palabra) justo después del número. Un `\b` solo existe entre un carácter de palabra y uno que no lo es; entre `0` y `s` (en `30s`) ambos son caracteres de palabra, así que no hay límite y la expresión no casa. Para `3x30s`, además falla el `\b` anterior al `30`, porque la `x` también es carácter de palabra.
2. **Las comas solo separan ejercicios cuando hay una cabecera de bloque** en esa misma línea. Sin cabecera, o dentro de una línea de rondas, todo queda en un único ejercicio.

**Resultados reales:**

| Entrada | Resultado obtenido | Resultado esperado |
| --- | --- | --- |
| `Core: 3x30s plancha descanso 30s` | nombre `3x30s plancha`, sin series ni duración | `plancha`, 3 series, 30s, descanso 30s |
| `4x400m series cuesta` | nombre `4x400m series cuesta`, sin series ni distancia | `series cuesta`, 4 series, 400m |
| `3x10 press banca, 4x8 sentadilla con salto` | un solo ejercicio `press banca , 4x8 sentadilla salto…` | dos ejercicios |
| `Principal: 5 rondas 12 burpees, 10 dominadas` | un solo ejercicio `12 burpees, 10 dominadas` | dos ejercicios |

**Impacto.** El primer ejemplo de la tabla es literalmente el de la ayuda del bot (`/entreno` sin argumentos). Además, el nombre sucio (`3x30s plancha`) es lo que se usa para buscar la imagen, de modo que la búsqueda en caché falla y se genera un placeholder (H-03). Para un entrenador de trail y entrenamiento híbrido, las series de distancia o tiempo son de lo más frecuente.

**Arreglo.** El Anexo A contiene un parche verificado que:

- Añade una expresión específica para series × cantidad con unidad (`4x400m`, `3x30s`, `5x3min`, `2x1km`), evaluada antes que series × repeticiones.
- Sustituye `\b` por aserciones `(?<![\w.])` y `(?!\d|[A-Za-z])` más precisas.
- Divide por comas siempre que la coma vaya seguida de un número y no sea un decimal (`1,5 min` se conserva).

Un límite del diseño actual que el parche no resuelve: `5 rondas 12 burpees, 10 dominadas` se interpreta como "5 series de burpees" y "10 dominadas", sin expresar que las rondas se aplican al bloque entero. Para modelarlo bien hace falta un campo `rondas` en `WorkoutBlock` (véase H-13).

Además, `_BLOCK_HEADER_RE` y `_BLOCK_RE` repiten la misma lista de palabras clave; conviene definirla una sola vez y construir ambas expresiones a partir de ella, y `.capitalize()` en el nombre del bloque pone en minúscula el resto del texto (`Bloque AMRAP` pasa a `Bloque amrap`).

## 6. Hallazgos importantes

### H-05 · La ficha se envía como foto y Telegram la reduce

**Dónde:** `_montar_y_enviar` en `src/handlers/entreno.py` (`send_photo`).

**Qué ocurre.** `send_photo` entrega la imagen como "foto comprimida". Según el seguimiento de errores y sugerencias de Telegram, las imágenes enviadas como foto se reducen hasta caber en 1280×1280 píxeles; algunas versiones recientes de las aplicaciones (Telegram Desktop y, desde 2026, Android) ya admiten hasta 2560, pero no puedes confiar en que todos tus usuarios las tengan. La forma fiable de entregar una imagen sin pérdida es enviarla como archivo (documento).

**Evidencia (medida).** Renderizando fichas de prueba con el propio `render_workout_image`:

| Entrenamiento | Tamaño original | Tras reducir a 1280 px | Escala |
| --- | --- | --- | --- |
| 8 ejercicios en 3 bloques | 1200 × 2150 | 714 × 1280 | 60 % |
| 20 ejercicios | 1200 × 4663 | 329 × 1280 | 27 % |

Con 20 ejercicios, el texto pequeño de la ficha (fuente de 20 px) queda con unos 5 px de altura: ilegible. Con 8 ejercicios todavía se lee, pero con mucha menos nitidez de la prevista. Las fichas se envían a un grupo de entrenamiento, así que la legibilidad en el móvil es el criterio principal.

**Arreglo.** Combinar ambos envíos:

```python
await api_call_with_retry(lambda: context.bot.send_photo(
    chat_id=chat_id, photo=io.BytesIO(image_bytes),
    caption=f"Ficha visual: {workout.title}"))
await api_call_with_retry(lambda: context.bot.send_document(
    chat_id=chat_id, document=io.BytesIO(image_bytes),
    filename="ficha.png", caption="Versión sin compresión"))
```

Cuidado: `BytesIO` se consume al enviarse; crea un `io.BytesIO(image_bytes)` nuevo en cada llamada (como arriba) y no reutilices el mismo objeto.

Para fichas largas es preferible además **paginar**: renderizar páginas de altura máxima (por ejemplo, 1200 × 1600) y repartir los bloques entre ellas, o aumentar el tamaño de fuente del cuerpo y de las notas. Una ficha que se pueda leer sin hacer zoom es más útil que una larga.

### H-06 · Las coincidencias difusas pueden devolver la variante equivocada sin avisar

**Dónde:** `_score_keywords`, `_score_fuzzy`, `_puntuar`, `resolver_ruta_imagen`, `buscar_candidatos_imagen`.

**Nota de método:** este hallazgo procede del análisis del código; no pude ejecutar `rapidfuzz` en mi entorno.

**Qué ocurre.** Tres mecanismos se combinan para producir aciertos falsos:

- `_score_keywords` mide qué porcentaje de las palabras **de la consulta** aparece en el candidato, sin penalizar las palabras extra del candidato. Para la consulta `plancha`, tanto `plancha` como `plancha_lateral` y `plancha_con_toque_de_hombro` puntúan 100.
- `fuzz.WRatio` incorpora internamente una comparación parcial (`partial_ratio`), que puntúa muy alto cuando una cadena está contenida en otra. Es útil para texto libre, pero aquí favorece nombres más largos que contienen a la consulta.
- El desempate es por orden alfabético del nombre del ejercicio. No hay criterio de calidad: `remo` puede resolver a `remo_con_barra` solo porque va antes que `remo_en_maquina`.

La búsqueda exacta y por sufijo ocurren antes y evitan muchos casos, pero basta con que la imagen exacta no exista (o sea un placeholder, H-03) para que la difusa decida. El resultado se presenta como `origen: cache`, idéntico a un acierto exacto.

**Impacto.** Un entrenamiento puede salir con la imagen de "sentadilla búlgara" para una "sentadilla" sin que nadie lo note, porque el usuario confía en la etiqueta. La corrección manual existe, pero depende de revisar con atención cada línea.

**Arreglo.**

- **Distinguir niveles de confianza** y mostrarlos: `exacta`, `alias`, `aproximada (92 %)`, `sin imagen`. Resaltar las aproximadas en la previsualización y pedir confirmación explícita para ellas.
- **Puntuación simétrica.** Sustituir la métrica de palabras clave por una medida que penalice las palabras sobrantes, por ejemplo la media armónica de precisión y cobertura de los tokens:

```python
def _score_keywords(consulta_slug: str, imagen: ImageAsset) -> float:
    q, c = _tokens(consulta_slug), _tokens(imagen.slug)
    if not q or not c:
        return 0.0
    comunes = len(q & c)
    if comunes == 0:
        return 0.0
    precision, cobertura = comunes / len(c), comunes / len(q)
    return 100.0 * 2 * precision * cobertura / (precision + cobertura)
```

- **Desempate por cercanía:** a igual puntuación, elegir la diferencia de longitud de slug más pequeña antes que el orden alfabético.
- **Archivo de alias** (`aliases.json`), editable por el entrenador, para sinónimos y variantes: `{"back squat": "sentadilla", "burpee": "burpees"}`. Es más fiable y más fácil de mantener que subir el umbral difuso.
- **Normalizar singular y plural** y artículos antes de comparar (`dominadas` ↔ `dominada`).
- Ajustar `IMAGE_FUZZY_MIN_SCORE` con datos reales: registrar en un log cada resolución aproximada (consulta, candidato, puntuación) durante unas semanas y revisarlo.

### H-07 · Cada consulta reescanea y reparsea toda la caché

**Dónde:** `listar_imagenes`, `resolver_ruta_imagen`, `_ruta_para_nuevo_asset`, `LocalMockImageProvider`.

**Qué ocurre.** `listar_imagenes()` recorre el directorio con `os.scandir`, hace `stat` por archivo, parsea cada nombre y ordena. Se llama desde casi todas las rutas, sin ninguna memoria intermedia. Siguiendo el código, un ejercicio sin imagen en modo `mock` provoca hasta **cuatro** recorridos completos (`resolve_exercise_image`, `get_image`, `_ruta_para_nuevo_asset` y la comprobación dentro del bloqueo), y cada uno vuelve a ejecutar `os.makedirs` dos veces (`_ensure_dirs`). A eso se suma el cálculo difuso contra cada imagen. Para un entrenamiento de 20 ejercicios son decenas de recorridos.

**Impacto.** Con unos cientos de imágenes en disco local no se nota. Con miles, o con la carpeta en un NAS por red (el pie del placeholder habla de "caché NAS"), cada `scandir` y `stat` tiene latencia de red y la generación de una ficha puede tardar segundos.

**Arreglo.** Mantener un índice en memoria que se reconstruya solo cuando cambie el directorio:

```python
_INDICE: tuple[int, float, list[ImageAsset]] | None = None
_TTL_SEGUNDOS = 30


def listar_imagenes(grupo: str | None = None) -> list[ImageAsset]:
    global _INDICE
    root = _ensure_dirs_una_vez()
    firma = os.stat(root).st_mtime_ns
    ahora = time.monotonic()
    if _INDICE is None or _INDICE[0] != firma or ahora - _INDICE[1] > _TTL_SEGUNDOS:
        _INDICE = (firma, ahora, _escanear(root))   # el scandir actual
    imagenes = _INDICE[2]
    if grupo and grupo.strip():
        g = normalizar_slug(grupo)
        return [i for i in imagenes if i.group == g]
    return list(imagenes)
```

Dos precisiones: el `mtime` del directorio cambia al crear, borrar o renombrar archivos, pero algunos sistemas de red lo cachean, así que el TTL de respaldo es importante; y hay que invalidar el índice explícitamente (`_INDICE = None`) tras escribir o borrar en el propio bot. Además, `_ensure_dirs` debería ejecutar `makedirs` una sola vez al arrancar.

Para la parte difusa, `rapidfuzz.process.extract` calcula contra todos los candidatos en código nativo y es mucho más rápido que un bucle de Python con tres scorers por candidato.

### H-08 · Procesamiento secuencial de todos los mensajes

**Dónde:** `construir_app`, `.concurrent_updates(1)`.

**Qué ocurre.** Con `concurrent_updates(1)` solo se procesa un update a la vez: es el comportamiento por defecto de la librería, escrito de forma explícita. Mientras un usuario espera a que se renderice y suba su ficha (con reintentos de hasta varios segundos si hay red lenta o `RetryAfter`), los demás usuarios del grupo no reciben respuesta.

**Matiz de gravedad.** Este es un compromiso razonable para un grupo pequeño: la ejecución secuencial elimina por completo las condiciones de carrera sobre `user_data` y sobre los `ConversationHandler`, y el trabajo costoso ya está en hilos. Lo califico como "importante" solo porque el coste crece con el tamaño del grupo y porque el cuello de botella real son las subidas de imágenes.

**Arreglo, de menor a mayor esfuerzo:**

- Ajustar los tiempos de espera del cliente HTTP para que una subida lenta falle pronto (`Application.builder().read_timeout(...).write_timeout(...)`).
- Subir la concurrencia (`concurrent_updates(8)`) y proteger las secciones críticas con un `asyncio.Lock` por usuario. La documentación de la librería advierte de que hay que analizar las condiciones de carrera al activar la concurrencia, en particular con conversaciones.
- Mover el envío de la ficha final a una tarea en segundo plano (`application.create_task`) que no bloquee el procesamiento del siguiente update.

### H-09 · Botones huérfanos tras un reinicio

**Dónde:** `construir_app` (persistencia), `construir_conversacion_entreno`, `arrancar_app` (`drop_pending_updates`).

**Qué ocurre.** La persistencia guarda `user_data`, donde viven las sesiones de `/entreno`, pero el `ConversationHandler` se crea sin `persistent=True`, así que su estado se pierde al reiniciar. Los callbacks `ent::*` solo están registrados dentro de los estados de la conversación. Tras un reinicio, un usuario que pulse "Confirmar y montar" en un mensaje anterior no obtiene respuesta: el botón queda en "cargando" y nada lo gestiona. Además, el arranque descarta los updates pendientes (`drop_pending_updates=True`), lo que elimina también los comandos enviados mientras el bot estaba caído.

**Impacto.** Cada despliegue o reinicio deja mensajes con botones muertos y usuarios que no saben qué ha pasado. Sin trazas de error, porque no hay excepción.

**Arreglo.** Añadir, después de registrar las conversaciones, un manejador de reserva para callbacks que ya no pertenecen a ninguna conversación:

```python
async def callback_huerfano(update, context):
    query = update.callback_query
    await safe_answer(query, "Esa sesión ya no está activa. Usa /entreno de nuevo.",
                      show_alert=True)
    # Opcional: quitar el teclado del mensaje antiguo
    try:
        await query.edit_message_reply_markup(reply_markup=None)
    except Exception:
        pass

app.add_handler(CallbackQueryHandler(callback_huerfano, pattern=r"^ent::"))
```

Colócalo **después** de `construir_conversacion_entreno()` para que la conversación tenga prioridad. Como alternativa más ambiciosa se puede usar `persistent=True`, pero entonces hay que garantizar que el contenido pickleado de la sesión sigue siendo válido (véase la nota siguiente). Valora también no descartar los updates pendientes al arrancar: con el manejador de reserva ya no hay riesgo de ejecutar acciones obsoletas.

**Nota sobre el formato de persistencia.** La sesión guarda instancias de `Workout` y `ExerciseImageAssignment` (con rutas absolutas del sistema de archivos) en un pickle. Si renombras o mueves esas clases, la deserialización falla y el arranque pone en cuarentena **todo** el archivo. Es un riesgo menor porque `user_data` solo contiene sesiones, pero guardar un diccionario simple (JSON-serializable) en lugar de objetos evita el problema de raíz.

## 7. Hallazgos menores

### H-10 · Fuentes dependientes del sistema

**Dónde:** `_load_font` en `workout_renderer.py` y en `image_provider.py` (duplicada).

**Qué ocurre.** La función intenta cargar `DejaVuSans.ttf`, `arial.ttf` o `Arial.ttf` por nombre, es decir, busca en las fuentes instaladas en el sistema, y si ninguna existe recurre a `ImageFont.load_default()`. En una imagen Docker mínima (`python:slim`) no hay fuentes TTF instaladas. En versiones antiguas de Pillow, la fuente por defecto es un mapa de bits diminuto que ignora el tamaño solicitado. El resultado sería una ficha con texto minúsculo sin ningún error en los logs. Además, se vuelve a abrir el archivo de fuente cada vez que se renderiza algo.

**Arreglo.** Incluir la tipografía del club (o DejaVu) en `assets/fonts/`, centralizar la carga en un solo módulo y cachearla:

```python
# src/utils/fonts.py
import os
from functools import lru_cache
from PIL import ImageFont
from src import config

_FUENTES = (
    os.path.join(config.BASE_DIR, "assets", "fonts", "club-regular.ttf"),
    "DejaVuSans.ttf",
)


@lru_cache(maxsize=32)
def cargar_fuente(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for ruta in _FUENTES:
        try:
            return ImageFont.truetype(ruta, size=size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)   # Pillow >= 10.1
```

Si la fuente del club no se encuentra, conviene además registrar un aviso al arrancar (en `validar_configuracion`), como ya se hace con el logo.

### H-11 · Miniaturas deformadas en la ficha

**Dónde:** `render_workout_image`, línea `ex_img.convert("RGB").resize((thumb_w, thumb_h))`.

**Qué ocurre.** `resize` fuerza el tamaño exacto y estira cualquier imagen que no sea cuadrada. La previsualización usa `thumbnail` (que respeta la proporción), así que la previsualización y la ficha final no se ven igual. Las imágenes de placeholder son cuadradas (420×420), pero las imágenes reales de la librería pueden tener cualquier proporción.

**Arreglo.** Recortar o encajar con proporción:

```python
from PIL import ImageOps

ex_thumb = ImageOps.fit(ex_img.convert("RGB"), (thumb_w, thumb_h), Image.LANCZOS)
```

`fit` recorta el sobrante centrado y llena el recuadro; si prefieres no recortar nada, usa `ImageOps.contain` y centra la imagen sobre un fondo del color de la superficie.

### H-12 · Prompt crudo y título fijo en la ficha

**Dónde:** `parse_workout_prompt` (título por defecto) y `render_workout_image` (línea `Prompt: ...`).

**Qué ocurre.** El título es siempre "Entrenamiento generado" y la ficha imprime debajo el texto original que escribió el usuario, con el prefijo "Prompt:". Para una ficha que se reparte al grupo, ese texto crudo (con abreviaturas, errores y el formato de entrada) rara vez es lo que se quiere mostrar, y la ficha ya contiene toda la información estructurada. Además, el usuario no tiene forma de poner un título ("Pierna martes", "Rodaje largo").

**Arreglo.**

- Quitar la línea del prompt de la ficha, o dejarla detrás de una opción (`MOSTRAR_PROMPT_EN_FICHA=false`).
- Permitir un título en la propia entrada, por ejemplo una primera línea `Título: Pierna martes`:

```python
_TITULO_RE = re.compile(r"^\s*(?:t[ií]tulo|title)\s*:\s*([^;\n|]+)[;\n|]\s*(.*)$", re.I | re.S)

def _extraer_titulo(prompt: str) -> tuple[str | None, str]:
    m = _TITULO_RE.match(prompt)
    return (m.group(1).strip(), m.group(2)) if m else (None, prompt)
```

- Mostrar la fecha de la sesión si se indica (`Fecha: 02/12`).

### H-13 · Notas, pesos e intensidades sin soporte

**Dónde:** `workout_parser.py` y `models/workout.py`.

**Qué ocurre.**

- `Workout.notes` y `WorkoutBlock.notes` casi nunca se rellenan: una línea solo se trata como nota si no produce un ejercicio (nombre de menos de 2 caracteres), lo que ocurre muy rara vez. Por eso las líneas explicativas ("mantener técnica", "cambiar si hay molestias") acaban como ejercicios con su propia imagen.
- El peso (`80kg`) no se extrae; el parche del Anexo A lo guarda en `notes` del ejercicio, pero el modelo no tiene un campo propio.
- No hay soporte para intensidades (`@RPE 8`, `al 75%`, `zona 2`, `ritmo 5:00/km`) ni para formatos de bloque (`AMRAP 12 min`, `EMOM 10`, `For time`, rondas del bloque).

**Propuesta de modelo** (pequeña y compatible hacia atrás):

```python
@dataclass
class Exercise:
    ...
    load: Optional[str] = None        # "80kg", "24kg"
    intensity: Optional[str] = None   # "RPE 8", "75%", "Z2", "5:00/km"

@dataclass
class WorkoutBlock:
    ...
    format: Optional[str] = None      # "AMRAP", "EMOM", "For time"
    rounds: Optional[str] = None      # "5" (rondas del bloque completo)
    time_cap: Optional[str] = None    # "12 min"
```

Con `rounds` a nivel de bloque, `5 rondas 12 burpees, 10 dominadas` se modela correctamente: 5 rondas del bloque con dos ejercicios. Convención útil para las notas: una línea entre paréntesis o que empiece por `nota:` / `n:` pasa a nota del bloque.

### H-14 · Limpieza agresiva del nombre del ejercicio

**Dónde:** `_extract_exercise`, línea `re.sub(r"\b(de|con|a|por)\b", " ", work)`.

**Qué ocurre.** Se eliminan las palabras `de`, `con`, `a` y `por` **en cualquier posición**, no solo sobrantes. `sentadilla con salto` pasa a `sentadilla salto`; `press a una mano` pasa a `press una mano`; `zancada por detrás` pasa a `zancada detrás`. El nombre resultante deja de coincidir con la imagen correcta (que probablemente se llama `sentadilla_con_salto`) y cae en la búsqueda difusa (H-06) con más posibilidades de acierto falso.

**Arreglo.** Eliminar esas palabras solo cuando aparecen al principio o al final del texto restante (el parche del Anexo A lo hace, con un test: `test_no_se_pierden_preposiciones_significativas`). La normalización del slug en `image_provider` ya ignora mayúsculas y acentos, así que no hace falta limpiar más.

### H-15 · Logs sin rotación, configuración duplicada y respuesta a desconocidos

Tres mejoras operativas pequeñas, todas en `config.py` y `utils/auth.py`:

**1. Rotación de logs.** `logging.FileHandler` escribe en `bot.log` sin límite. Con INFO y polling continuo (más aún antes de arreglar H-01) crece indefinidamente:

```python
from logging.handlers import RotatingFileHandler

handlers.insert(0, RotatingFileHandler(
    os.path.join(LOG_DIR, "bot.log"),
    maxBytes=2_000_000, backupCount=5, encoding="utf-8"))
```

**2. Código duplicado.** La lectura de `USUARIOS_AUTORIZADOS` y `USUARIOS_ADMIN` repite el mismo bucle dos veces. Una función auxiliar lo unifica y permite testearlo:

```python
def _ids_desde_entorno(nombre: str) -> list[int]:
    ids = []
    for valor in os.getenv(nombre, "").split(","):
        valor = valor.strip()
        if not valor:
            continue
        try:
            ids.append(int(valor))
        except ValueError:
            logging.getLogger(__name__).warning("ID inválido en %s: %s", nombre, valor)
    return ids

USUARIOS_AUTORIZADOS = _ids_desde_entorno("USUARIOS_AUTORIZADOS")
USUARIOS_ADMIN = _ids_desde_entorno("USUARIOS_ADMIN")
```

**3. Respuesta a usuarios no autorizados.** Hoy el bot responde "Acceso denegado" a cualquier mensaje de cualquier desconocido, lo que confirma que el bot existe y está activo y permite generar tráfico. Opciones: no responder (solo registrar), o responder como máximo una vez por hora y usuario con un diccionario en memoria. La opción de no responder es la más segura; la de responder una vez ayuda a un usuario legítimo al que se olvidó dar de alta.

Otros puntos operativos de menor importancia:

- El heartbeat prueba que el bucle de eventos está vivo, pero no que haya conectividad con Telegram. Si el polling se queda sin conexión pero el proceso sigue activo, el healthcheck seguirá en verde. Un `get_me()` periódico (cada 5 minutos) en el mismo job y escribir el latido solo si responde mejora la señal.
- Si el arranque pone en cuarentena la persistencia y reconstruye la aplicación (`construir_app()` por segunda vez), la primera instancia no se apaga explícitamente.
- `drop_pending_updates=True` aparece tanto en `delete_webhook` como en `start_polling` (véase H-09).

### H-16 · Los botones del teclado se interpretan como búsquedas

**Dónde:** `construir_conversacion_entreno`, estado `BUSCAR_ALTERNATIVAS`, y `cmd_text_message`.

**Qué ocurre.**

- Mientras el usuario está en el estado de búsqueda de alternativas, el manejador de texto captura **cualquier** texto no comando. Si pulsa el botón del teclado "❓ Ayuda", se lanza una búsqueda de `❓ Ayuda` en la caché.
- El botón "🤖 Generar entrenamiento" llama a `cmd_entreno` sin argumentos, así que solo muestra el mensaje de uso y no inicia ningún flujo; además, `cmd_entreno` se invoca fuera del `ConversationHandler`, de modo que aunque tuviera un prompt la conversación no quedaría en el estado correcto.

**Arreglo.**

```python
BOTONES_TECLADO = filters.Regex(r"^(🤖 Generar entrenamiento|❓ Ayuda)$")

MessageHandler(
    filters.TEXT & ~filters.COMMAND & ~BOTONES_TECLADO & filters.ChatType.PRIVATE,
    recibir_busqueda,
)
```

Para que el botón de generar funcione de verdad, añade al `ConversationHandler` un segundo punto de entrada que pida la descripción (un estado `ESPERANDO_PROMPT`) y la procese con la misma lógica que `/entreno`.

### H-17 · Código muerto y duplicado

Resultado de buscar cada símbolo en todo `src/`:

| Símbolo | Archivo | Referencias encontradas | Comentario |
| --- | --- | --- | --- |
| `normalize_exercise_name` | `image_provider.py` | solo su definición | alias sin uso |
| `exercise_filename`, `asset_filename` | `image_provider.py` | `asset_filename` solo la usa `exercise_filename`, que no se usa | eliminar ambas |
| `invalidar_cache_imagen` | `image_provider.py` | solo su definición | peligrosa si se conecta (H-02) |
| `format_workout_text` | `workout_parser.py` | solo su definición | duplica `Workout.to_telegram_text` |
| `_asset_desde_ruta` | `workout_images.py` | usada | duplica `_parse_stem` de `image_provider.py` |
| `ConfiguredAIImageProvider`, `IMAGE_API_URL/KEY/MODEL` | `image_provider.py`, `config.py` | se registra aviso y lanza error | modo sin integrar; el código solo sirve caché |

Recomendación: eliminar los símbolos sin uso, hacer pública `_parse_stem` y reutilizarla desde `workout_images.py`, y decidir sobre el modo `ai`: o se implementa de verdad o se elimina de la configuración, porque hoy un valor válido de `IMAGE_PROVIDER_MODE` solo produce errores en tiempo de ejecución y un aviso al arrancar.

### H-18 · Sin tests, sin `requirements.txt` ni integración continua

**Qué ocurre.** El proyecto no incluye ningún test, ni archivo de dependencias, ni configuración de CI. El ZIP contiene además `__pycache__/` con bytecode de Python 3.13, que no debe versionarse ni copiarse a una imagen.

**Por qué importa.** El parser y la resolución de imágenes son funciones puras y deterministas, muy fáciles de probar, y concentran los hallazgos críticos. Una batería de tests habría detectado H-04 y habría protegido el comportamiento deseado de H-02 y H-03.

**Mínimo recomendado:**

- `requirements.txt` con versiones fijadas (`python-telegram-bot[job-queue]`, `Pillow`, `rapidfuzz`, `filelock`, `python-dotenv`) y un `requirements-dev.txt` con `pytest`.
- `pyproject.toml` (o `pytest.ini`) con `pythonpath = .` y `testpaths = tests`.
- `.gitignore` y `.dockerignore` con `__pycache__/`, `*.pyc`, `.env`, `logs/`, `data/`.
- Un flujo de CI sencillo que ejecute `pytest` en cada subida de código.
- Primera batería de tests (Anexo B) para el parser. Segunda, para la caché de imágenes, usando `tmp_path` y `monkeypatch`:

```python
def test_regenerar_no_pisa_una_imagen_real(tmp_path, monkeypatch):
    # Debe pasar una vez aplicado H-02 (hoy falla: sobrescribe).
    monkeypatch.setattr(config, "RUTA_EJERCICIOS_ASSETS", str(tmp_path))
    Image.new("RGB", (300, 300), (0, 200, 0)).save(tmp_path / "piernas__sentadilla.png")
    with pytest.raises(ImageProviderError):
        regenerar_imagen("sentadilla")
    assert Image.open(tmp_path / "piernas__sentadilla.png").size == (300, 300)
```

Casos a cubrir en esa segunda batería: resolución exacta, por sufijo y difusa; preferencia por el grupo indicado; desempates; que los placeholders no entren en el índice (H-03); `dividir_texto` en los límites de 4000 caracteres; `_sesion_valida` con sesiones corruptas; y un test de humo del renderer con 0, 1 y 20 ejercicios y con una imagen que falta.

## 8. Plan de acción propuesto

El orden tiene en cuenta dependencias: H-03 debe ir antes que H-06 (los placeholders contaminan la búsqueda difusa) y H-04 antes que H-06 (nombres limpios mejoran los aciertos); la marca de placeholder de H-02 sirve también para H-03.

| Fase | Cuándo | Hallazgos | Resultado |
| --- | --- | --- | --- |
| 0 | Hoy | H-01 (y regenerar el token si hay rastros) | Sin secretos en disco |
| 1 | Esta semana | H-02, H-03, H-04 (parche + tests del Anexo A y B), H-05 | Cachés a salvo, parser fiable, fichas legibles |
| 2 | En 2 semanas | H-06, H-07, H-09, H-16, H-18 | Búsquedas fiables y rápidas, sin botones muertos, base de tests |
| 3 | Cuando haya tiempo | H-08, H-10 a H-15, H-17 | Pulido, mantenimiento y nuevas funciones del parser |

## 9. Confianza de las conclusiones y limitaciones

**Verificado ejecutando código (alta confianza):** los resultados del parser (H-04), la sobrescritura de imágenes reales (H-02), el comportamiento del placeholder en la caché (H-03), las dimensiones de las fichas (H-05) y el parche con sus 57 tests (Anexo A y B).

**Derivado de leer el código (confianza media-alta):** el número de recorridos de la caché (H-07), la combinación de puntuaciones difusas (H-06, sin ejecutar `rapidfuzz`), y el estado de las conversaciones y la concurrencia (H-08, H-09), que dependen además del comportamiento de python-telegram-bot, del que no tengo la versión exacta en uso.

**Procedente de documentación externa (confianza media):** el reescalado de fotos de Telegram (H-05). El tope de 1280 px lo recoge el seguimiento de errores y sugerencias de Telegram, pero varía según el cliente y puede haber cambiado; medirlo con una ficha real enviada a un móvil es la comprobación definitiva.

**Fragmentos de código:** todos los fragmentos de los hallazgos son propuestas orientativas que **no he ejecutado**, con la excepción del Anexo A, que sí se ejecutó y pasa los 57 tests. Conviene probarlos en tu entorno antes de desplegarlos.

**No revisado:** la carpeta de imágenes real, el `.env`, el `Dockerfile` y el servidor, así que no sé si H-01 ya ha dejado rastros ni cuántas imágenes placeholder hay hoy en tu caché.

## Anexo A · Parche verificado del parser (H-04, H-13 parcial y H-14)

Cambios sobre `src/services/workout_parser.py`. Se ejecutó sobre una copia del código y, con ellos, la batería del Anexo B pasa los 57 casos. Cada bloque indica qué sustituye; las líneas con `-` se eliminan y las líneas con `+` se añaden.

**1. Expresiones regulares.** Sustituye la línea de `_SETS_REPS_RE` (y añade las demás justo debajo):

```diff
-_SETS_REPS_RE = re.compile(r"\b(\d+)\s*[xX×]\s*(\d+(?:-\d+)?)\b")
+_UNIDAD = r"(?:km|kil[oó]metros?|metros?|min(?:utos?)?|seg(?:undos?)?|m|s)"
+# 4x400m, 3x30s, 5x3min, 2x1km: series x cantidad con unidad pegada al número
+_SETS_QTY_RE = re.compile(
+    rf"(?<![\w.])(\d+)\s*[xX×]\s*(\d+(?:[\.,]\d+)?{_UNIDAD})(?![A-Za-z])", re.I
+)
+_SETS_REPS_RE = re.compile(r"(?<![\w.])(\d+)\s*[xX×]\s*(\d+(?:-\d+)?)(?!\d|[A-Za-z])")
+_WEIGHT_RE = re.compile(r"(?<![\w.])(\d+(?:[\.,]\d+)?\s*(?:kg|lbs?))\b", re.I)
+# Coma que separa ejercicios: va seguida de un número y no es un decimal (1,5)
+_SPLIT_COMMA_RE = re.compile(r"(?:(?<!\d),\s*|(?<=\d),\s+)(?=\d)")
```

**2. Función `_split_prompt` completa** (ahora divide por comas siempre, no solo tras una cabecera de bloque):

```python
def _split_prompt(prompt: str) -> List[str]:
    parts: List[str] = []
    for part in re.split(r"[\n;]+", prompt):
        cleaned = _clean_line(part)
        if not cleaned:
            continue
        match = _BLOCK_HEADER_RE.match(cleaned)
        if match and match.group(2).strip():
            parts.append(f"{match.group(1).strip()}:")
            cleaned = match.group(2).strip()
        parts.extend(
            _clean_line(p) for p in _SPLIT_COMMA_RE.split(cleaned) if _clean_line(p)
        )
    return parts
```

**3. En `_extract_exercise`**, sustituye el inicio del bloque de series y repeticiones:

```diff
-    sets = reps = duration = distance = None
-    sets_reps = _SETS_REPS_RE.search(work)
+    sets = reps = duration = distance = notes = None
+    weight_match = _WEIGHT_RE.search(work)
+    if weight_match:
+        notes = _normalize_token(weight_match.group(1)).replace(" ", "")
+        work = (work[: weight_match.start()] + " " + work[weight_match.end() :]).strip(" ,-")
+
+    sets_qty = _SETS_QTY_RE.search(work)
+    if sets_qty:
+        sets = sets_qty.group(1)
+        cantidad = _normalize_token(sets_qty.group(2)).replace(" ", "")
+        if re.search(r"(?:km|m)$", cantidad) and not cantidad.endswith("min"):
+            distance = cantidad
+        else:
+            duration = cantidad
+        work = (work[: sets_qty.start()] + " " + work[sets_qty.end() :]).strip(" ,-")
+    sets_reps = None if sets_qty else _SETS_REPS_RE.search(work)
     if sets_reps:
```

**4. Limpieza del nombre** (solo se quitan conectores sobrantes al principio o al final):

```diff
-    name = re.sub(r"\b(de|con|a|por)\b", " ", work, flags=re.I)
+    name = re.sub(r"^(?:de|con|a|por)\s+|\s+(?:de|con|a|por)$", " ", work, flags=re.I)
```

**5. Pasar el peso al ejercicio**, al final de `_extract_exercise`:

```diff
         distance=distance,
         rest=rest,
+        notes=notes,
     )
```

**Efecto sobre los ejemplos del hallazgo H-04:**

| Entrada | Antes | Después |
| --- | --- | --- |
| `3x30s plancha descanso 30s` | `3x30s plancha`, sin datos | `plancha`, 3 series, `30s`, descanso `30s` |
| `4x400m series cuesta` | `4x400m series cuesta` | `series cuesta`, 4 series, `400m` |
| `3x10 press banca, 4x8 sentadilla con salto` | 1 ejercicio mezclado | 2 ejercicios; el segundo se llama `sentadilla con salto` |
| `4x8 sentadilla 80kg` | nombre `sentadilla 80kg` | nombre `sentadilla`, nota `80kg` |

**Límites conocidos del parche:** no modela rondas a nivel de bloque (H-13), no interpreta intensidades ni formatos como AMRAP o EMOM, y asume que una coma seguida de un número separa ejercicios; `3x10, 4x8` se divide, `1,5 min` no. Un ejercicio cuyo nombre contenga un número precedido de coma (`press banca, 2 agarres`) se dividiría mal.

## Anexo B · Batería de tests del parser

Archivo `tests/test_workout_parser.py`. Son 57 casos (contando cada combinación de los tests parametrizados), organizados en 13 grupos. Usa solo `pytest` y no requiere Telegram, Pillow ni acceso a archivos.

### Cómo ejecutarla

```bash
pip install pytest
```

Crea `tests/__init__.py` vacío y un `pytest.ini` en la raíz del proyecto:

```ini
[pytest]
pythonpath = .
testpaths = tests
```

Ejecuta:

```bash
pytest -v
```

### Resultados obtenidos

`pytest` no estaba instalado ni se podía instalar en mi entorno sin red, así que ejecuté la batería con un mini-ejecutor propio que implementa solo `parametrize` y `raises`. La batería está escrita con la API estándar de `pytest`, pero **no la he ejecutado con pytest real**; conviene lanzarla en tu entorno para confirmar que se comporta igual.

| Versión del parser | Casos correctos | Casos fallidos |
| --- | --- | --- |
| Original (sin parche) | 48 | 9 |
| Con el parche del Anexo A | 57 | 0 |

Los 9 tests que fallan con el parser original y su relación con los hallazgos:

| Test | Hallazgo |
| --- | --- |
| `test_series_por_segundos_pegado` | H-04 |
| `test_series_por_metros_pegado` | H-04 |
| `test_series_por_minutos_pegado` | H-04 |
| `test_series_por_kilometros` | H-04 |
| `test_varios_ejercicios_separados_por_coma_sin_cabecera` | H-04 |
| `test_rondas_con_varios_ejercicios` | H-04 / H-13 |
| `test_ejemplo_de_la_ayuda_del_bot` | H-04 |
| `test_no_se_pierden_preposiciones_significativas` | H-14 |
| `test_peso_no_contamina_el_nombre` | H-13 |

Los otros 48 casos pasan con ambas versiones: sirven para garantizar que el parche no rompe nada de lo que ya funcionaba.

### Código completo

```python
"""Batería de tests del parser de entrenamientos (src/services/workout_parser.py)."""
import pytest

from src.services.workout_parser import parse_workout_prompt


def ejercicios(workout):
    """Aplana todos los ejercicios del Workout."""
    return [e for b in workout.blocks for e in b.exercises]


def uno(prompt):
    exs = ejercicios(parse_workout_prompt(prompt))
    assert len(exs) == 1, f"se esperaba 1 ejercicio, hay {len(exs)}: {[e.name for e in exs]}"
    return exs[0]


# --------------------------------------------------------------------------
# 1. Entradas inválidas
# --------------------------------------------------------------------------
@pytest.mark.parametrize("vacio", ["", "   ", "\n\n", None])
def test_prompt_vacio_lanza_valueerror(vacio):
    with pytest.raises(ValueError):
        parse_workout_prompt(vacio)


def test_texto_sin_estructura_se_trata_como_un_ejercicio():
    w = parse_workout_prompt("movilidad de cadera")
    assert len(ejercicios(w)) == 1


# --------------------------------------------------------------------------
# 2. Series x repeticiones
# --------------------------------------------------------------------------
@pytest.mark.parametrize("texto,sets,reps,nombre", [
    ("4x8 sentadilla", "4", "8", "sentadilla"),
    ("4X8 sentadilla", "4", "8", "sentadilla"),
    ("4×8 sentadilla", "4", "8", "sentadilla"),
    ("4 x 8 sentadilla", "4", "8", "sentadilla"),
    ("sentadilla 4x8", "4", "8", "sentadilla"),
    ("3x8-10 press banca", "3", "8-10", "press banca"),
])
def test_series_por_repeticiones(texto, sets, reps, nombre):
    e = uno(texto)
    assert (e.sets, e.reps, e.name) == (sets, reps, nombre)


# --------------------------------------------------------------------------
# 3. Series x duración / distancia pegadas (BUG conocido: \b tras el número)
# --------------------------------------------------------------------------
def test_series_por_segundos_pegado():
    e = uno("3x30s plancha")
    assert e.sets == "3"
    assert e.duration == "30s"
    assert e.name == "plancha"


def test_series_por_metros_pegado():
    e = uno("4x400m series cuesta")
    assert e.sets == "4"
    assert e.distance == "400m"
    assert "4x400m" not in e.name


def test_series_por_minutos_pegado():
    e = uno("5x3min umbral")
    assert e.sets == "5"
    assert e.duration == "3min"
    assert e.name == "umbral"


def test_series_por_kilometros():
    e = uno("2x1km tempo")
    assert e.sets == "2"
    assert e.distance == "1km"


# --------------------------------------------------------------------------
# 4. Series / rondas / reps por separado
# --------------------------------------------------------------------------
def test_series_solo():
    e = uno("3 series dominadas")
    assert e.sets == "3" and e.name == "dominadas"


def test_rondas():
    e = uno("5 rondas burpees")
    assert e.sets == "5" and e.name == "burpees"


def test_reps_solo():
    e = uno("12 reps flexiones")
    assert e.reps == "12" and e.name == "flexiones"


# --------------------------------------------------------------------------
# 5. Descansos
# --------------------------------------------------------------------------
@pytest.mark.parametrize("texto,descanso", [
    ("4x8 sentadilla descanso 90s", "90s"),
    ("4x8 sentadilla descanso de 90s", "90s"),
    ("4x8 sentadilla descanso 90 seg", "90 s"),
    ("4x8 sentadilla descanso 2min", "2min"),
    ("4x8 sentadilla rest 60s", "60s"),
])
def test_descansos(texto, descanso):
    assert uno(texto).rest == descanso


def test_el_descanso_no_se_confunde_con_duracion():
    e = uno("4x8 sentadilla descanso 90s")
    assert e.duration is None
    assert e.rest == "90s"


# --------------------------------------------------------------------------
# 6. Duración y distancia sueltas
# --------------------------------------------------------------------------
def test_duracion_suelta():
    e = uno("10 min bici")
    assert e.duration == "10 min" and e.name == "bici"


def test_duracion_con_decimal_y_coma():
    assert uno("1,5 min saltos").duration == "1.5 min"


def test_distancia_suelta():
    e = uno("5 km rodaje")
    assert e.distance == "5 km" and e.name == "rodaje"


def test_distancia_en_metros():
    assert uno("800 m remo").distance == "800 m"


# --------------------------------------------------------------------------
# 7. Bloques
# --------------------------------------------------------------------------
def test_bloques_con_cabecera():
    w = parse_workout_prompt(
        "Calentamiento: 10 min bici; Principal: 4x8 sentadilla; Core: 3x30 plancha"
    )
    assert [b.name for b in w.blocks] == ["Calentamiento", "Principal", "Core"]
    assert [len(b.exercises) for b in w.blocks] == [1, 1, 1]


def test_bloques_en_lineas_separadas():
    w = parse_workout_prompt("Calentamiento:\n10 min bici\nPrincipal:\n4x8 sentadilla")
    assert [b.name for b in w.blocks] == ["Calentamiento", "Principal"]


def test_cabecera_en_ingles():
    w = parse_workout_prompt("Warm up: 5 min row; Cool down: 5 min walk")
    assert [b.name.lower() for b in w.blocks] == ["warm up", "cool down"]


def test_sin_cabecera_un_solo_bloque_por_defecto():
    w = parse_workout_prompt("4x8 sentadilla\n3x10 press banca")
    assert len(w.blocks) == 1 and w.blocks[0].name == "Bloque principal"


def test_bloque_vacio_no_se_genera():
    w = parse_workout_prompt("Calentamiento:\nPrincipal: 4x8 sentadilla")
    assert all(b.exercises or b.notes for b in w.blocks)


# --------------------------------------------------------------------------
# 8. Varios ejercicios en una misma línea (BUG conocido: comas sin cabecera)
# --------------------------------------------------------------------------
def test_varios_ejercicios_separados_por_coma_sin_cabecera():
    nombres = [e.name for e in ejercicios(
        parse_workout_prompt("3x10 press banca, 4x8 sentadilla"))]
    assert nombres == ["press banca", "sentadilla"]


def test_varios_ejercicios_separados_por_coma_con_cabecera():
    w = parse_workout_prompt("Principal: 4x8 sentadilla, 3x10 press banca, 3x12 remo")
    assert [e.name for e in ejercicios(w)] == ["sentadilla", "press banca", "remo"]


def test_varios_ejercicios_con_punto_y_coma_y_saltos_de_linea():
    w = parse_workout_prompt("4x8 sentadilla; 3x10 press banca\n3x12 remo")
    assert len(ejercicios(w)) == 3


def test_comas_dentro_del_nombre_no_parten_el_ejercicio():
    e = uno("3x10 press banca, agarre estrecho")
    assert "press banca" in e.name


# --------------------------------------------------------------------------
# 9. Rondas con lista de ejercicios (BUG conocido)
# --------------------------------------------------------------------------
def test_rondas_con_varios_ejercicios():
    w = parse_workout_prompt("Metcon: 5 rondas 12 burpees, 10 dominadas")
    nombres = [e.name for e in ejercicios(w)]
    assert any("burpees" in n for n in nombres)
    assert any("dominadas" in n for n in nombres)
    assert len(nombres) == 2


# --------------------------------------------------------------------------
# 10. Normalización del nombre
# --------------------------------------------------------------------------
def test_no_se_pierden_preposiciones_significativas():
    # "sentadilla con salto" es otro ejercicio que "sentadilla salto"
    assert uno("4x8 sentadilla con salto").name == "sentadilla con salto"


def test_peso_no_contamina_el_nombre():
    e = uno("4x8 sentadilla 80kg")
    assert e.name == "sentadilla"


def test_numeracion_de_lista_se_elimina():
    assert uno("1. 4x8 sentadilla").name == "sentadilla"
    assert uno("- 4x8 sentadilla").name == "sentadilla"
    assert uno("• 4x8 sentadilla").name == "sentadilla"


def test_el_numero_inicial_de_las_series_no_se_confunde_con_lista():
    e = uno("4x8 sentadilla")
    assert e.sets == "4"


def test_acentos_y_mayusculas_se_conservan():
    assert uno("3x10 Elevación de talones").name.lower().startswith("elevación")


def test_espacios_y_tabuladores_extra():
    e = uno("   4x8      sentadilla   \t")
    assert e.name == "sentadilla"


# --------------------------------------------------------------------------
# 11. Robustez
# --------------------------------------------------------------------------
@pytest.mark.parametrize("hostil", [
    "x" * 5000,
    "4x8 " * 300,
    ";;;;;;;;;;",
    ":::::",
    "descanso descanso descanso",
    "4x4x4x4x4",
    "999999999999x999999999999 sentadilla",
    "<b>negrita</b> 4x8 sentadilla",
])
def test_entradas_hostiles_no_rompen_ni_cuelgan(hostil):
    w = parse_workout_prompt(hostil)
    assert w.blocks


def test_prompt_largo_termina_en_tiempo_razonable():
    import time
    t0 = time.perf_counter()
    parse_workout_prompt(("4x8 sentadilla descanso 90s; " * 200))
    assert time.perf_counter() - t0 < 2.0


# --------------------------------------------------------------------------
# 12. Metadatos del Workout
# --------------------------------------------------------------------------
def test_titulo_por_defecto_y_personalizado():
    assert parse_workout_prompt("4x8 sentadilla").title == "Entrenamiento generado"
    assert parse_workout_prompt("4x8 sentadilla", title="Pierna").title == "Pierna"


def test_se_conserva_el_prompt_original():
    assert parse_workout_prompt("  4x8 sentadilla  ").source_prompt == "4x8 sentadilla"


# --------------------------------------------------------------------------
# 13. Caso completo (el ejemplo de la ayuda del bot)
# --------------------------------------------------------------------------
def test_ejemplo_de_la_ayuda_del_bot():
    w = parse_workout_prompt(
        "Calentamiento: 10 min bici; Principal: 4x8 sentadilla descanso 90s, "
        "3x10 press banca descanso 60s; Core: 3x30s plancha descanso 30s"
    )
    assert [b.name for b in w.blocks] == ["Calentamiento", "Principal", "Core"]
    cal, ppal, core = (b.exercises for b in w.blocks)
    assert (cal[0].name, cal[0].duration) == ("bici", "10 min")
    assert [(e.name, e.sets, e.reps, e.rest) for e in ppal] == [
        ("sentadilla", "4", "8", "90s"),
        ("press banca", "3", "10", "60s"),
    ]
    assert (core[0].name, core[0].sets, core[0].duration, core[0].rest) == (
        "plancha", "3", "30s", "30s")


def test_to_telegram_text_incluye_todos_los_ejercicios():
    w = parse_workout_prompt("Principal: 4x8 sentadilla; Core: 3x30s plancha")
    texto = w.to_telegram_text()
    assert "sentadilla" in texto and "plancha" in texto
```

### Cómo ampliar la batería

- **Cuando aparezca un fallo real en producción**, añade primero el prompt exacto que lo provocó como test (idealmente con `parametrize`) y después corrige el parser. Así la batería crece con los casos reales de tu grupo.
- **Al implementar H-13** (rondas, intensidades, AMRAP/EMOM), añade tests como `Metcon: AMRAP 12 min: 10 burpees, 15 wall balls` (formato y límite de tiempo) o `4x8 sentadilla @RPE 8` (intensidad).
- **Tests de propiedad** con la librería `hypothesis`: para cualquier texto, `parse_workout_prompt` o lanza `ValueError` por vacío, o devuelve al menos un bloque con al menos un ejercicio, y nunca lanza otra excepción.
- **Pruebas de caracterización:** guarda en un archivo una veintena de prompts reales del grupo con su resultado esperado, revisado a mano, y compáralos tras cada cambio del parser.
