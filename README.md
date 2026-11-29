# NoLimitsBot

Bot de Telegram centrado en **generar entrenamientos** a partir del nombre de un ejercicio o de una indicación libre, con texto estructurado y ficha visual generada con Pillow. Incluye un **panel de administración** restringido a `USUARIOS_ADMIN`. El proyecto ya no depende de PDFs ni de índices de entrenamientos.

<!-- STATUS:START -->
## Estado actual del bot

> Bloque generado desde el código y `scripts/status_manifest.toml`. No editar manualmente.

### Resumen por área

| Área | Archivos | Hechos | Parciales | Pendientes |
|---|---:|---:|---:|---:|
| Aplicación | 6 | 29 | 0 | 0 |
| Handlers | 4 | 45 | 6 | 0 |
| Servicios | 5 | 64 | 0 | 0 |
| Modelos | 2 | 7 | 0 | 0 |
| Utils | 3 | 12 | 0 | 0 |
| Tests | 19 | 128 | 0 | 0 |
| Infraestructura | 14 | 8 | 0 | 0 |
| Documentación | 1 | 0 | 0 | 0 |

### Hitos completados

- JobQueue y timeouts de 300 s en /admin y /entreno.
- Bot limitado a chats privados con autorización por ID.
- Error global, reintentos Telegram y helpers safe_answer y safe_edit.
- Heartbeat local, healthcheck Docker y apagado que limpia el latido.
- Paginación, asyncio.to_thread y límites de texto, botones y nombres.
- Escritura atómica, filelock y regeneración segura de imágenes.
- Validación de configuración y comprobación de directorios escribibles.
- Persistencia versionada: sesiones incompatibles se descartan y pickle corrupto se cuarentena.
- Límites de prompt, bloques y ejercicios en /entreno antes de renderizar.
- Modo ai explícito como solo caché y paleta leída desde config validado.
- Suite actual: 116 passed, 7 warnings informativos de PTB.

### Mapa por archivo

| Archivo | Área | Rol | Símbolos | Estado | Pendientes |
|---|---|---|---:|---|---:|
| `main.py` | Aplicación | Entry point que delega en src.bot y propaga el código de salida | 0 | [x] Hecho | 0 |
| `src/__init__.py` | Aplicación | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `src/bot.py` | Aplicación | Bootstrap, registro de handlers, heartbeat y apagado | 12 | [x] Hecho | 1 |
| `src/club_palette.py` | Aplicación | Paletas HEX y estilo visual del club | 13 | [x] Hecho | 0 |
| `src/config.py` | Aplicación | Variables de entorno, rutas, validación y logging | 2 | [x] Hecho | 0 |
| `src/health.py` | Aplicación | Healthcheck local basado en el heartbeat | 2 | [x] Hecho | 0 |
| `src/handlers/__init__.py` | Handlers | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `src/handlers/admin.py` | Handlers | Panel de administración, estado, listado y regeneración | 16 | [x] Hecho | 4 |
| `src/handlers/entreno.py` | Handlers | Flujo de generación, corrección y envío de entrenamientos | 31 | [x] Hecho | 4 |
| `src/handlers/start.py` | Handlers | Comandos start y help y botones del teclado principal | 4 | [x] Hecho | 0 |
| `src/services/__init__.py` | Servicios | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `src/services/image_provider.py` | Servicios | Resolución de imágenes, caché plana, fuzzy, locks y proveedores | 37 | [x] Hecho | 1 |
| `src/services/workout_images.py` | Servicios | Asignación de imágenes y alternativas a ejercicios | 11 | [x] Hecho | 0 |
| `src/services/workout_parser.py` | Servicios | Parseo del prompt en modelo Workout | 8 | [x] Hecho | 0 |
| `src/services/workout_renderer.py` | Servicios | Renderizado Pillow de previews y fichas finales | 8 | [x] Hecho | 0 |
| `src/models/__init__.py` | Modelos | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `src/models/workout.py` | Modelos | Modelos de ejercicio, bloque y entrenamiento | 7 | [x] Hecho | 0 |
| `src/utils/__init__.py` | Utils | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `src/utils/auth.py` | Utils | Autorización de usuarios y administradores | 5 | [x] Hecho | 0 |
| `src/utils/telegram.py` | Utils | Reintentos Telegram, teclados, menú y respuestas seguras | 7 | [x] Hecho | 0 |
| `tests/__init__.py` | Tests | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `tests/conftest.py` | Tests | Fábricas y fixtures compartidas de Telegram | 7 | [x] Hecho | 0 |
| `tests/test_bot.py` | Tests | Tests de handlers, escritura, heartbeat, errores y códigos de salida | 13 | [x] Hecho | 0 |
| `tests/test_config.py` | Tests | Tests de validación de configuración y logging | 9 | [x] Hecho | 0 |
| `tests/test_handlers/__init__.py` | Tests | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `tests/test_handlers/test_admin.py` | Tests | Tests del panel de administración | 18 | [x] Hecho | 0 |
| `tests/test_handlers/test_entreno.py` | Tests | Tests del flujo de entrenamientos | 14 | [x] Hecho | 0 |
| `tests/test_handlers/test_start_help.py` | Tests | Tests de start, help y teclado principal | 4 | [x] Hecho | 0 |
| `tests/test_health.py` | Tests | Tests del healthcheck | 5 | [x] Hecho | 0 |
| `tests/test_persistence.py` | Tests | Tests de versionado de sesiones, recuperación de pickle corrupto y reintento de arranque | 8 | [x] Hecho | 0 |
| `tests/test_readme_status.py` | Tests | Tests de coherencia del bloque de estado del README | 3 | [x] Hecho | 0 |
| `tests/test_services/__init__.py` | Tests | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `tests/test_services/test_image_provider.py` | Tests | Tests de caché, fuzzy, locks y regeneración de imágenes | 15 | [x] Hecho | 0 |
| `tests/test_services/test_workout_images.py` | Tests | Tests de asignación y alternativas de imágenes | 6 | [x] Hecho | 0 |
| `tests/test_services/test_workout_parser.py` | Tests | Tests del parseo de prompts | 3 | [x] Hecho | 0 |
| `tests/test_services/test_workout_renderer.py` | Tests | Tests del renderizado de imágenes | 5 | [x] Hecho | 0 |
| `tests/test_utils/__init__.py` | Tests | Paquete Python sin lógica | 0 | [x] Hecho | 0 |
| `tests/test_utils/test_auth.py` | Tests | Tests de autorización real | 3 | [x] Hecho | 0 |
| `tests/test_utils/test_telegram_retry.py` | Tests | Tests de reintentos y helpers seguros de Telegram | 15 | [x] Hecho | 0 |
| `.dockerignore` | Infraestructura | Exclusiones del contexto Docker | 0 | [x] Hecho | 0 |
| `.env.example` | Infraestructura | Plantilla de variables de entorno | 0 | [x] Hecho | 0 |
| `.gitattributes` | Infraestructura | Normalización de finales de línea y reglas binarias | 0 | [x] Hecho | 0 |
| `.github/workflows/docker.yml` | Infraestructura | Workflow de tests, build y publicación de la imagen Docker | 0 | [x] Hecho | 0 |
| `.github/workflows/docs-status.yml` | Infraestructura | Workflow de verificación del bloque de estado y tests | 0 | [x] Hecho | 0 |
| `.gitignore` | Infraestructura | Exclusiones de Git | 0 | [x] Hecho | 0 |
| `Dockerfile` | Infraestructura | Imagen Python 3.13-slim con usuario uid 1000 y healthcheck | 0 | [x] Hecho | 0 |
| `docker-compose.nas.yml` | Infraestructura | Orquestación para NAS UGREEN con imagen GHCR | 0 | [x] Hecho | 0 |
| `docker-compose.yml` | Infraestructura | Orquestación local con volumen de datos y healthcheck | 0 | [x] Hecho | 0 |
| `docker-entrypoint.sh` | Infraestructura | Ajusta propietario de data y baja privilegios | 0 | [x] Hecho | 0 |
| `pyproject.toml` | Infraestructura | Metadatos, dependencias y extras de desarrollo | 0 | [~] Parcial | 1 |
| `requirements.txt` | Infraestructura | Dependencias de ejecución fijadas | 0 | [x] Hecho | 0 |
| `scripts/generate_readme_status.py` | Infraestructura | Generador del bloque de estado del README | 8 | [x] Hecho | 0 |
| `scripts/status_manifest.toml` | Infraestructura | Fuente curada de estados, roles, hitos y pendientes | 0 | [x] Hecho | 0 |
| `README.md` | Documentación | Documentación de uso, configuración, despliegue y estado generado | 0 | [x] Hecho | 0 |

### Detalle por archivo y función

### Aplicación

#### `main.py`

Rol: Entry point que delega en src.bot y propaga el código de salida

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/bot.py`

Rol: Bootstrap, registro de handlers, heartbeat y apagado

Estado: [x] Hecho

- [x] Hecho `registrar_handlers()` — Registra start, help, entreno, admin y el handler de texto privado.
- [x] Hecho `_verificar_directorio_escribible()` — Comprueba escritura con archivo temporal y error legible.
- [x] Hecho `verificar_escritura_datos()` — Valida data antes del arranque.
- [x] Hecho `verificar_escritura_assets()` — Valida la carpeta de imágenes solo en modo mock.
- [x] Hecho `construir_app()` — Construye la Application con persistencia on_flush=False.
- [x] Hecho `_cuarentenar_persistencia_corrupt()` — Mueve el pickle corrupto a un archivo .corrupt- antes de reintentar.
- [x] Hecho `escribir_latido()` — Escribe data/heartbeat para el healthcheck.
- [x] Hecho `eliminar_latido()` — Borra el heartbeat al apagar.
- [x] Hecho `actualizar_latido()` — Job que refresca el heartbeat cada 60 s.
- [x] Hecho `manejar_error()` — Error global con logging y aviso al usuario.
- [x] Hecho `arrancar_app()` — Arranca con persistencia saneada y gestiona señales y apagado.
- [x] Hecho `main()` — Devuelve 0 o 1 y captura KeyboardInterrupt.

#### `src/club_palette.py`

Rol: Paletas HEX y estilo visual del club

Estado: [x] Hecho

- [x] Hecho `hex_to_rgb()` — Convierte HEX a tupla RGB.
- [x] Hecho `ClubPalette` — Define los colores HEX de la paleta.
- [x] Hecho `ClubPalette.background_rgb()` — Expone el color de fondo en RGB.
- [x] Hecho `ClubPalette.primary_rgb()` — Expone el color primario en RGB.
- [x] Hecho `ClubPalette.secondary_rgb()` — Expone el color secundario en RGB.
- [x] Hecho `ClubPalette.text_primary_rgb()` — Expone el texto principal en RGB.
- [x] Hecho `ClubPalette.text_secondary_rgb()` — Expone el texto secundario en RGB.
- [x] Hecho `ClubPalette.text_on_primary_rgb()` — Expone el texto sobre primario en RGB.
- [x] Hecho `ClubPalette.border_rgb()` — Expone el borde en RGB.
- [x] Hecho `ClubPalette.surface_rgb()` — Expone la superficie en RGB.
- [x] Hecho `ClubPalette.warning_rgb()` — Expone el color de aviso en RGB.
- [x] Hecho `ClubStyle` — Define estilos visuales derivados de la paleta.
- [x] Hecho `get_palette()` — Resuelve la paleta desde config.CLUB_PALETTE validado.

#### `src/config.py`

Rol: Variables de entorno, rutas, validación y logging

Estado: [x] Hecho

- [x] Hecho `validar_configuracion()` — Valida listas, modos, umbral, paleta y avisa de ai sin integrar.
- [x] Hecho `configurar_logging()` — Configura StreamHandler y FileHandler tolerante.

#### `src/health.py`

Rol: Healthcheck local basado en el heartbeat

Estado: [x] Hecho

- [x] Hecho `latido_vigente()` — Comprueba existencia y antigüedad del heartbeat.
- [x] Hecho `main()` — Devuelve 0 o 1 para Docker.

### Handlers

#### `src/handlers/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/handlers/admin.py`

Rol: Panel de administración, estado, listado y regeneración

Estado: [x] Hecho

- [x] Hecho `_teclado_admin()` — Construye el teclado del panel.
- [x] Hecho `_ruta_relativa()` — Convierte rutas absolutas a relativas para mostrar.
- [x] Hecho `_nombre_para_lista()` — Recorta nombres de lista a 80 caracteres.
- [x] Hecho `_pagina_de()` — Parsea el índice de paginación del callback.
- [x] Hecho `_teclado_lista()` — Construye paginación de 30 imágenes.
- [x] Hecho `_imagenes_en_cache()` — Lista imágenes en caché fuera del bucle de eventos.
- [x] Hecho `cmd_admin()` — Abre el panel para administradores.
- [x] Hecho `admin_estado()` — Muestra estado sin secretos y etiqueta ai como no integrado.
- [x] Hecho `admin_listar()` — Lista imágenes paginadas con nombres recortados.
- [~] Parcial `volver_menu_admin()` — Implementado; sin test específico.
- [x] Hecho `pedir_regenerar()` — Pide el nombre del ejercicio a regenerar.
- [x] Hecho `recibir_ejercicio()` — Valida longitud máxima y regenera en un hilo.
- [~] Parcial `cerrar_admin()` — Implementado; sin test específico.
- [~] Parcial `cancelar_admin()` — Implementado; sin test específico.
- [x] Hecho `timeout_admin()` — Cierra la conversación por inactividad.
- [x] Hecho `construir_conversacion_admin()` — MessageHandler privado y per_message=False explícito.

#### `src/handlers/entreno.py`

Rol: Flujo de generación, corrección y envío de entrenamientos

Estado: [x] Hecho

- [x] Hecho `_chat_id()` — Obtiene el chat id de la actualización.
- [x] Hecho `_sesion_valida()` — Valida versión y campos de la sesión persistida.
- [x] Hecho `_obtener_sesiones()` — Obtiene o reinicia el mapa de sesiones del usuario.
- [x] Hecho `_obtener_sesion()` — Descarta sesiones incompatibles y devuelve la activa.
- [x] Hecho `_limpiar_sesion()` — Elimina la sesión activa.
- [x] Hecho `_indice_de()` — Parsea índices de callback con prefijo.
- [x] Hecho `_etiqueta_boton()` — Recorta etiquetas de botón a 60 caracteres.
- [x] Hecho `_rechazar_callback()` — Rechaza callbacks de usuarios no autorizados.
- [~] Parcial `_editar_o_responder()` — Fallback implementado; falta test de fragmentación de texto.
- [x] Hecho `_teclado_confirmacion()` — Construye el teclado de confirmación de la sesión.
- [x] Hecho `_total_paginas()` — Calcula páginas de ejercicios.
- [x] Hecho `_teclado_ejercicios()` — Paginación de 8 ejercicios con etiquetas limitadas.
- [x] Hecho `_teclado_opciones()` — Opciones alternativas con etiquetas limitadas.
- [x] Hecho `_texto_ejercicios()` — Renderiza el texto de la lista de ejercicios.
- [x] Hecho `_texto_opciones()` — Renderiza el texto de las alternativas.
- [x] Hecho `_asignacion_objetivo()` — Resuelve la asignación objetivo de un callback.
- [x] Hecho `_enviar_preview()` — Envía la imagen de vista previa.
- [x] Hecho `cmd_entreno()` — Valida límites, genera el entrenamiento y guarda la sesión versionada.
- [x] Hecho `_montar_y_enviar()` — Compone y envía el resultado, con reintento ante fallo.
- [x] Hecho `confirmar_entreno()` — Confirma la sesión y envía la ficha final.
- [x] Hecho `reintentar_envio()` — Reintenta el envío final tras un fallo.
- [x] Hecho `pedir_corregir()` — Inicia el flujo de corrección.
- [x] Hecho `elegir_ejercicio()` — Selecciona el ejercicio a corregir.
- [x] Hecho `cambiar_pagina_ejercicios()` — Cambia la página de ejercicios.
- [~] Parcial `solicitar_busqueda()` — Implementado; sin test específico.
- [x] Hecho `recibir_busqueda()` — Valida la longitud de la búsqueda y aplica alternativas.
- [x] Hecho `elegir_alternativa()` — Reemplaza el ejercicio por una alternativa.
- [~] Parcial `volver()` — Implementado; sin test específico.
- [x] Hecho `cancelar_entreno()` — Cancela la conversación y limpia la sesión.
- [x] Hecho `timeout_entreno()` — Cierra la conversación por inactividad.
- [x] Hecho `construir_conversacion_entreno()` — MessageHandler privado y per_message=False explícito.

#### `src/handlers/start.py`

Rol: Comandos start y help y botones del teclado principal

Estado: [x] Hecho

- [x] Hecho `_texto_acciones()` — Construye el texto de acciones disponibles.
- [x] Hecho `cmd_start()` — Muestra la bienvenida y el teclado principal.
- [x] Hecho `cmd_help()` — Muestra la ayuda.
- [x] Hecho `cmd_text_message()` — Reconoce botones y responde ante texto no reconocido.

### Servicios

#### `src/services/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/services/image_provider.py`

Rol: Resolución de imágenes, caché plana, fuzzy, locks y proveedores

Estado: [x] Hecho

- [x] Hecho `ImageProviderError` — Error específico del proveedor de imágenes.
- [x] Hecho `ImageResult` — Resultado de resolución de una imagen.
- [x] Hecho `ImageAsset` — Representa un PNG de la librería local.
- [x] Hecho `ExerciseImageProvider` — Protocolo del proveedor de imágenes.
- [x] Hecho `ExerciseImageProvider.get_image()` — Contrato para obtener una imagen por ejercicio.
- [x] Hecho `normalizar_slug()` — Normaliza texto a slug sin acentos.
- [x] Hecho `normalize_exercise_name()` — Normaliza nombres de ejercicio.
- [x] Hecho `normalizar_nombre_asset()` — Normaliza el nombre de un asset.
- [x] Hecho `asset_filename()` — Genera el nombre canónico del PNG.
- [x] Hecho `exercise_filename()` — Genera el nombre de archivo de un ejercicio.
- [x] Hecho `_ensure_dirs()` — Asegura directorios de assets y locks.
- [x] Hecho `_lock_for()` — Crea un FileLock por ejercicio.
- [x] Hecho `_atomic_save()` — Escritura atómica con limpieza del temporal.
- [x] Hecho `_parse_stem()` — Separa grupo y ejercicio del nombre del archivo.
- [x] Hecho `listar_imagenes()` — Lista PNG de la raíz e ignora entradas no archivo.
- [x] Hecho `_umbral_fuzzy()` — Lee el umbral de matching difuso.
- [x] Hecho `_dedupe()` — Elimina imágenes duplicadas.
- [x] Hecho `_extraer_grupo()` — Extrae pista de grupo del texto.
- [x] Hecho `_tokens()` — Tokeniza un slug.
- [x] Hecho `_score_keywords()` — Puntúa coincidencias por palabras clave.
- [x] Hecho `_score_fuzzy()` — Puntúa coincidencias difusas con rapidfuzz.
- [x] Hecho `_puntuar()` — Combina grupo, keywords y fuzzy.
- [x] Hecho `buscar_candidatos_imagen()` — Busca candidatos en la librería local.
- [x] Hecho `resolver_ruta_imagen()` — Resuelve exacto, sufijo, keywords y fuzzy.
- [x] Hecho `_ruta_para_nuevo_asset()` — Calcula la ruta del nuevo PNG.
- [x] Hecho `invalidar_cache_imagen()` — Invalida solo coincidencias exactas.
- [x] Hecho `regenerar_imagen()` — Conserva la original hasta guardar la nueva imagen.
- [x] Hecho `_load_font()` — Carga la fuente Pillow disponible.
- [x] Hecho `generate_mock_exercise_image()` — Genera un PNG mock con la paleta del club.
- [x] Hecho `LocalMockImageProvider` — Proveedor mock que genera imágenes locales.
- [x] Hecho `LocalMockImageProvider.get_image()` — Devuelve o genera la imagen mock.
- [x] Hecho `CacheOnlyImageProvider` — Proveedor que solo usa la caché local.
- [x] Hecho `CacheOnlyImageProvider.get_image()` — Falla si no existe imagen en caché.
- [x] Hecho `ConfiguredAIImageProvider` — Proveedor ai explícito: solo caché, sin API integrada.
- [x] Hecho `ConfiguredAIImageProvider.get_image()` — Sirve caché y lanza un error único de no integrado.
- [x] Hecho `get_image_provider()` — Selecciona el proveedor según configuración.
- [x] Hecho `resolve_exercise_image()` — Consulta siempre la caché local antes del proveedor.

#### `src/services/workout_images.py`

Rol: Asignación de imágenes y alternativas a ejercicios

Estado: [x] Hecho

- [x] Hecho `ExerciseImageAssignment` — Representa un ejercicio con su imagen asignada.
- [x] Hecho `ExerciseImageAssignment.path()` — Propiedad de ruta de la imagen.
- [x] Hecho `ExerciseImageAssignment.group()` — Propiedad de grupo muscular.
- [x] Hecho `ExerciseImageAssignment.label()` — Propiedad de etiqueta del ejercicio.
- [x] Hecho `_asset_desde_ruta()` — Construye un ImageAsset desde una ruta.
- [x] Hecho `resolve_workout_images()` — Asigna imágenes a todos los ejercicios.
- [x] Hecho `_sin_actual()` — Filtra alternativas excluyendo la imagen actual.
- [x] Hecho `buscar_alternativas()` — Busca alternativas por grupo y fuzzy.
- [x] Hecho `aplicar_reemplazo()` — Reemplaza una asignación de forma inmutable.
- [x] Hecho `rutas_confirmadas()` — Devuelve las rutas finales confirmadas.
- [x] Hecho `formatear_resumen()` — Formatea el resumen de imágenes asignadas.

#### `src/services/workout_parser.py`

Rol: Parseo del prompt en modelo Workout

Estado: [x] Hecho

- [x] Hecho `_clean_line()` — Limpia una línea del prompt.
- [x] Hecho `_split_prompt()` — Divide el prompt por bloques.
- [x] Hecho `_normalize_token()` — Normaliza tokens de series, reps y descanso.
- [x] Hecho `_extract_exercise()` — Extrae un ejercicio de una línea.
- [x] Hecho `_looks_like_rest_only()` — Detecta líneas que solo indican descanso.
- [x] Hecho `_default_block_name()` — Genera un nombre por defecto para bloques.
- [x] Hecho `parse_workout_prompt()` — Convierte el prompt en un Workout.
- [x] Hecho `format_workout_text()` — Formatea el texto del entrenamiento.

#### `src/services/workout_renderer.py`

Rol: Renderizado Pillow de previews y fichas finales

Estado: [x] Hecho

- [x] Hecho `_load_font()` — Carga la fuente Pillow disponible.
- [x] Hecho `_wrap_text()` — Ajusta texto al ancho disponible.
- [x] Hecho `_text_height()` — Calcula la altura del texto ajustado.
- [x] Hecho `_draw_wrapped()` — Dibuja texto ajustado en el canvas.
- [x] Hecho `_logo_position()` — Calcula la posición del logo.
- [x] Hecho `_paste_logo()` — Inserta el logo y avisa si falta.
- [x] Hecho `render_assignment_preview()` — Genera la vista previa de asignaciones.
- [x] Hecho `render_workout_image()` — Renderiza fichas con los límites validados en /entreno.

### Modelos

#### `src/models/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/models/workout.py`

Rol: Modelos de ejercicio, bloque y entrenamiento

Estado: [x] Hecho

- [x] Hecho `exercise_key()` — Genera la clave estable bloque e índice.
- [x] Hecho `Exercise` — Modelo de ejercicio.
- [x] Hecho `Exercise.summary_parts()` — Construye partes del resumen del ejercicio.
- [x] Hecho `Exercise.to_telegram_line()` — Formatea una línea de Telegram.
- [x] Hecho `WorkoutBlock` — Modelo de bloque de entrenamiento.
- [x] Hecho `Workout` — Modelo de entrenamiento.
- [x] Hecho `Workout.to_telegram_text()` — Formatea el entrenamiento completo para Telegram.

### Utils

#### `src/utils/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `src/utils/auth.py`

Rol: Autorización de usuarios y administradores

Estado: [x] Hecho

- [x] Hecho `chat_privado()` — Comprueba que la actualización venga de un chat privado.
- [x] Hecho `usuario_autorizado()` — Comprueba chat privado y lista de autorizados.
- [x] Hecho `usuario_admin()` — Comprueba chat privado y lista de administradores.
- [x] Hecho `rechazar_si_no_autorizado()` — Rechaza y registra accesos no autorizados.
- [x] Hecho `rechazar_si_no_admin()` — Rechaza y registra accesos admin no autorizados.

#### `src/utils/telegram.py`

Rol: Reintentos Telegram, teclados, menú y respuestas seguras

Estado: [x] Hecho

- [x] Hecho `dividir_texto()` — Divide texto en fragmentos de 4000 caracteres.
- [x] Hecho `api_call_with_retry()` — Convierte RetryAfter con PTB_TIMEDELTA y reintenta sin avisos.
- [x] Hecho `safe_answer()` — Responde callbacks tolerando consultas caducadas.
- [x] Hecho `safe_edit()` — Ignora mensaje no modificado y cae a mensaje nuevo.
- [x] Hecho `construir_teclado_principal()` — Construye el teclado persistente.
- [x] Hecho `responder_con_teclado()` — Divide texto y envía con reintentos.
- [x] Hecho `configurar_menu_comandos()` — Configura comandos globales y por administrador.

### Tests

#### `tests/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `tests/conftest.py`

Rol: Fábricas y fixtures compartidas de Telegram

Estado: [x] Hecho

- [x] Hecho `make_fake_user()` — Cubre make fake user.
- [x] Hecho `make_fake_message()` — Cubre make fake message.
- [x] Hecho `make_fake_update()` — Cubre make fake update.
- [x] Hecho `make_fake_query()` — Cubre make fake query.
- [x] Hecho `make_fake_context()` — Cubre make fake context.
- [x] Hecho `patch_auth()` — Cubre patch auth.
- [x] Hecho `patch_usuarios()` — Cubre patch usuarios.

#### `tests/test_bot.py`

Rol: Tests de handlers, escritura, heartbeat, errores y códigos de salida

Estado: [x] Hecho

- [x] Hecho `test_bot_registra_solo_comandos_de_generacion_y_admin()` — Cubre bot registra solo comandos de generacion y admin.
- [x] Hecho `test_conversaciones_declaran_per_message_false()` — Cubre conversaciones declaran per message false.
- [x] Hecho `test_verificar_escritura_datos_falla_si_no_es_escribible()` — Cubre verificar escritura datos falla si no es escribible.
- [x] Hecho `test_verificar_escritura_assets_falla_si_no_es_escribible()` — Cubre verificar escritura assets falla si no es escribible.
- [x] Hecho `test_verificar_escritura_assets_se_omite_si_no_hay_generacion()` — Cubre verificar escritura assets se omite si no hay generacion.
- [x] Hecho `test_escribir_latido_crea_archivo()` — Cubre escribir latido crea archivo.
- [x] Hecho `test_manejar_error_avisa_al_usuario()` — Cubre manejar error avisa al usuario.
- [x] Hecho `test_manejar_error_responde_al_callback()` — Cubre manejar error responde al callback.
- [x] Hecho `test_eliminar_latido_borra_archivo()` — Cubre eliminar latido borra archivo.
- [x] Hecho `test_eliminar_latido_ignora_archivo_ausente()` — Cubre eliminar latido ignora archivo ausente.
- [x] Hecho `test_main_devuelve_cero_si_arranca_correctamente()` — Cubre main devuelve cero si arranca correctamente.
- [x] Hecho `test_main_devuelve_uno_si_falla_el_arranque()` — Cubre main devuelve uno si falla el arranque.
- [x] Hecho `test_main_devuelve_cero_si_interrumpen()` — Cubre main devuelve cero si interrumpen.

#### `tests/test_config.py`

Rol: Tests de validación de configuración y logging

Estado: [x] Hecho

- [x] Hecho `_config_valida()` — Cubre  config valida.
- [x] Hecho `test_configuracion_valida_no_falla()` — Cubre configuracion valida no falla.
- [x] Hecho `test_configuracion_sin_usuarios_falla()` — Cubre configuracion sin usuarios falla.
- [x] Hecho `test_configuracion_con_modo_desconocido_falla()` — Cubre configuracion con modo desconocido falla.
- [x] Hecho `test_configuracion_con_umbral_fuera_de_rango_falla()` — Cubre configuracion con umbral fuera de rango falla.
- [x] Hecho `test_configuracion_con_paleta_desconocida_falla()` — Cubre configuracion con paleta desconocida falla.
- [x] Hecho `test_configuracion_ai_avisa_de_solo_cache_sin_secretos()` — Cubre configuracion ai avisa de solo cache sin secretos.
- [x] Hecho `test_palette_se_resuelve_desde_config_no_desde_entorno()` — Cubre palette se resuelve desde config no desde entorno.
- [x] Hecho `test_configurar_logging_tolera_directorio_de_logs_invalido()` — Cubre configurar logging tolera directorio de logs invalido.

#### `tests/test_handlers/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `tests/test_handlers/test_admin.py`

Rol: Tests del panel de administración

Estado: [x] Hecho

- [x] Hecho `temp_assets()` — Cubre temp assets.
- [x] Hecho `test_cmd_admin_muestra_menu_para_admin()` — Cubre cmd admin muestra menu para admin.
- [x] Hecho `test_cmd_admin_rechaza_no_admin()` — Cubre cmd admin rechaza no admin.
- [x] Hecho `test_admin_estado_muestra_modo_sin_secretos()` — Cubre admin estado muestra modo sin secretos.
- [x] Hecho `test_admin_estado_marca_modo_ai_como_no_integrado()` — Cubre admin estado marca modo ai como no integrado.
- [x] Hecho `test_admin_estado_rechaza_callback_no_admin()` — Cubre admin estado rechaza callback no admin.
- [x] Hecho `test_admin_listar_muestra_imagenes()` — Cubre admin listar muestra imagenes.
- [x] Hecho `test_admin_regenera_imagen_existente_en_modo_mock()` — Cubre admin regenera imagen existente en modo mock.
- [x] Hecho `test_admin_no_regenera_en_cache_only()` — Cubre admin no regenera en cache only.
- [x] Hecho `test_admin_listar_muestra_nombres_planos()` — Cubre admin listar muestra nombres planos.
- [x] Hecho `test_admin_listar_pagina_resultados()` — Cubre admin listar pagina resultados.
- [x] Hecho `test_admin_estado_muestra_tamano_en_kb()` — Cubre admin estado muestra tamano en kb.
- [x] Hecho `test_timeout_admin_avisa_y_cierra()` — Cubre timeout admin avisa y cierra.
- [x] Hecho `test_timeout_admin_sin_callback_avisa()` — Cubre timeout admin sin callback avisa.
- [x] Hecho `test_conversacion_admin_incluye_timeout_y_reentrada()` — Cubre conversacion admin incluye timeout y reentrada.
- [x] Hecho `test_admin_regenera_imagen_plana()` — Cubre admin regenera imagen plana.
- [x] Hecho `test_admin_listar_recorta_nombres_largos()` — Cubre admin listar recorta nombres largos.
- [x] Hecho `test_admin_rechaza_nombre_de_ejercicio_demasiado_largo()` — Cubre admin rechaza nombre de ejercicio demasiado largo.

#### `tests/test_handlers/test_entreno.py`

Rol: Tests del flujo de entrenamientos

Estado: [x] Hecho

- [x] Hecho `test_cmd_entreno_sin_prompt_muestra_uso()` — Cubre cmd entreno sin prompt muestra uso.
- [x] Hecho `test_cmd_entreno_previsualiza_y_pide_confirmacion_sin_render_final()` — Cubre cmd entreno previsualiza y pide confirmacion sin render final.
- [x] Hecho `test_flujo_corregir_sustituye_y_confirma_con_rutas_finales()` — Cubre flujo corregir sustituye y confirma con rutas finales.
- [x] Hecho `test_confirmar_fallo_mantiene_sesion_y_reintento_usa_buffer_nuevo()` — Cubre confirmar fallo mantiene sesion y reintento usa buffer nuevo.
- [x] Hecho `test_indice_obsoleto_no_descarta_la_sesion()` — Cubre indice obsoleto no descarta la sesion.
- [x] Hecho `test_cancelarytimeout_limpian_el_estado()` — Cubre cancelarytimeout limpian el estado.
- [x] Hecho `test_timeout_entreno_sin_callback_avisa()` — Cubre timeout entreno sin callback avisa.
- [x] Hecho `test_paginacion_de_ejercicios_en_correccion()` — Cubre paginacion de ejercicios en correccion.
- [x] Hecho `test_reentrada_reemplaza_la_sesion_anterior()` — Cubre reentrada reemplaza la sesion anterior.
- [x] Hecho `test_teclado_ejercicios_recorta_etiquetas_largas()` — Cubre teclado ejercicios recorta etiquetas largas.
- [x] Hecho `test_cmd_entreno_rechaza_prompt_demasiado_largo()` — Cubre cmd entreno rechaza prompt demasiado largo.
- [x] Hecho `test_cmd_entreno_rechaza_demasiados_bloques()` — Cubre cmd entreno rechaza demasiados bloques.
- [x] Hecho `test_cmd_entreno_rechaza_demasiados_ejercicios()` — Cubre cmd entreno rechaza demasiados ejercicios.
- [x] Hecho `test_recibir_busqueda_rechaza_texto_demasiado_largo()` — Cubre recibir busqueda rechaza texto demasiado largo.

#### `tests/test_handlers/test_start_help.py`

Rol: Tests de start, help y teclado principal

Estado: [x] Hecho

- [x] Hecho `test_start_muestra_solo_generacion_y_admin()` — Cubre start muestra solo generacion y admin.
- [x] Hecho `test_help_oculta_admin_a_usuario_no_admin()` — Cubre help oculta admin a usuario no admin.
- [x] Hecho `test_boton_generar_entrenamiento_muestra_uso()` — Cubre boton generar entrenamiento muestra uso.
- [x] Hecho `test_texto_no_reconocido_muestra_ayuda()` — Cubre texto no reconocido muestra ayuda.

#### `tests/test_health.py`

Rol: Tests del healthcheck

Estado: [x] Hecho

- [x] Hecho `test_latido_reciente_es_vigente()` — Cubre latido reciente es vigente.
- [x] Hecho `test_latido_antiguo_no_es_vigente()` — Cubre latido antiguo no es vigente.
- [x] Hecho `test_latido_inexistente_no_es_vigente()` — Cubre latido inexistente no es vigente.
- [x] Hecho `test_main_usa_ruta_configurada()` — Cubre main usa ruta configurada.
- [x] Hecho `test_main_devuelve_error_si_latido_es_antiguo()` — Cubre main devuelve error si latido es antiguo.

#### `tests/test_persistence.py`

Rol: Tests de versionado de sesiones, recuperación de pickle corrupto y reintento de arranque

Estado: [x] Hecho

- [x] Hecho `_workout()` — Cubre  workout.
- [x] Hecho `_sesion()` — Cubre  sesion.
- [x] Hecho `test_sesion_actual_es_valida()` — Cubre sesion actual es valida.
- [x] Hecho `test_sesion_sin_version_se_descarta_al_recuperarla()` — Cubre sesion sin version se descarta al recuperarla.
- [x] Hecho `test_mapa_de_sesiones_con_tipo_inesperado_se_reinicia()` — Cubre mapa de sesiones con tipo inesperado se reinicia.
- [x] Hecho `test_cuarentena_pickle_corrupto()` — Cubre cuarentena pickle corrupto.
- [x] Hecho `test_construir_app_usa_persistencia_con_escrituras_periodicas()` — Cubre construir app usa persistencia con escrituras periodicas.
- [x] Hecho `test_arrancar_app_cuarentena_pickle_y_reintenta()` — Cubre arrancar app cuarentena pickle y reintenta.

#### `tests/test_readme_status.py`

Rol: Tests de coherencia del bloque de estado del README

Estado: [x] Hecho

- [x] Hecho `test_readme_status_markers()` — Cubre readme status markers.
- [x] Hecho `test_manifest_covers_all_files_and_symbols()` — Cubre manifest covers all files and symbols.
- [x] Hecho `test_readme_status_block_is_current()` — Cubre readme status block is current.

#### `tests/test_services/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `tests/test_services/test_image_provider.py`

Rol: Tests de caché, fuzzy, locks y regeneración de imágenes

Estado: [x] Hecho

- [x] Hecho `test_normaliza_nombres_y_archivos()` — Cubre normaliza nombres y archivos.
- [x] Hecho `test_resolve_uses_local_cache_before_provider()` — Cubre resolve uses local cache before provider.
- [x] Hecho `test_mock_provider_generates_and_caches()` — Cubre mock provider generates and caches.
- [x] Hecho `test_cache_only_missing_raises()` — Cubre cache only missing raises.
- [x] Hecho `test_ai_provider_sirve_cache_y_rechaza_generacion()` — Cubre ai provider sirve cache y rechaza generacion.
- [x] Hecho `test_concurrent_mock_generation_creates_single_file()` — Cubre concurrent mock generation creates single file.
- [x] Hecho `test_invalidar_cache_imagen()` — Cubre invalidar cache imagen.
- [x] Hecho `test_resuelve_grupo_en_carpeta_plana()` — Cubre resuelve grupo en carpeta plana.
- [x] Hecho `test_listar_imagenes_filtra_por_grupo_y_ignora_webp()` — Cubre listar imagenes filtra por grupo y ignora webp.
- [x] Hecho `test_busca_por_palabras_clave_y_fuzzy()` — Cubre busca por palabras clave y fuzzy.
- [x] Hecho `test_invalidar_cache_imagen_solo_exacto()` — Cubre invalidar cache imagen solo exacto.
- [x] Hecho `test_regenerar_imagen_mantiene_nombre_plano()` — Cubre regenerar imagen mantiene nombre plano.
- [x] Hecho `test_regenerar_imagen_fallida_conserva_la_original()` — Cubre regenerar imagen fallida conserva la original.
- [x] Hecho `test_atomic_save_limpia_temporal_si_falla()` — Cubre atomic save limpia temporal si falla.
- [x] Hecho `test_listar_imagenes_ignora_entradas_inaccesibles()` — Cubre listar imagenes ignora entradas inaccesibles.

#### `tests/test_services/test_workout_images.py`

Rol: Tests de asignación y alternativas de imágenes

Estado: [x] Hecho

- [x] Hecho `_crear_assets()` — Cubre  crear assets.
- [x] Hecho `test_resolve_workout_images_mantiene_orden_y_origen()` — Cubre resolve workout images mantiene orden y origen.
- [x] Hecho `test_resolve_workout_images_marca_sin_imagen_en_cache_only()` — Cubre resolve workout images marca sin imagen en cache only.
- [x] Hecho `test_buscar_alternativas_usa_grupo_y_excluye_actual()` — Cubre buscar alternativas usa grupo y excluye actual.
- [x] Hecho `test_buscar_alternativas_con_texto_libre()` — Cubre buscar alternativas con texto libre.
- [x] Hecho `test_aplicar_reemplazo_solo_cambia_la_asignacion_elegida()` — Cubre aplicar reemplazo solo cambia la asignacion elegida.

#### `tests/test_services/test_workout_parser.py`

Rol: Tests del parseo de prompts

Estado: [x] Hecho

- [x] Hecho `test_parse_workout_prompt_extracts_sets_reps_distance_rest()` — Cubre parse workout prompt extracts sets reps distance rest.
- [x] Hecho `test_parse_workout_prompt_fallback_single_exercise()` — Cubre parse workout prompt fallback single exercise.
- [x] Hecho `test_workout_to_telegram_text_contains_structure()` — Cubre workout to telegram text contains structure.

#### `tests/test_services/test_workout_renderer.py`

Rol: Tests del renderizado de imágenes

Estado: [x] Hecho

- [x] Hecho `test_render_workout_image_smoke()` — Cubre render workout image smoke.
- [x] Hecho `test_render_workout_image_includes_logo()` — Cubre render workout image includes logo.
- [x] Hecho `test_render_workout_image_without_logo()` — Cubre render workout image without logo.
- [x] Hecho `test_render_assignment_preview_genera_png()` — Cubre render assignment preview genera png.
- [x] Hecho `test_render_workout_image_usa_rutas_confirmadas()` — Cubre render workout image usa rutas confirmadas.

#### `tests/test_utils/__init__.py`

Rol: Paquete Python sin lógica

Estado: [x] Hecho

- Sin símbolos Python.

#### `tests/test_utils/test_auth.py`

Rol: Tests de autorización real

Estado: [x] Hecho

- [x] Hecho `test_chat_privado_solo_acepta_privados()` — Cubre chat privado solo acepta privados.
- [x] Hecho `test_usuario_autorizado_requiere_chat_privado()` — Cubre usuario autorizado requiere chat privado.
- [x] Hecho `test_usuario_admin_requiere_privado_y_lista_admin()` — Cubre usuario admin requiere privado y lista admin.

#### `tests/test_utils/test_telegram_retry.py`

Rol: Tests de reintentos y helpers seguros de Telegram

Estado: [x] Hecho

- [x] Hecho `test_retry_after_espera_y_reintenta()` — Cubre retry after espera y reintenta.
- [x] Hecho `test_retry_after_timedelta_espera_y_reintenta()` — Cubre retry after timedelta espera y reintenta.
- [x] Hecho `test_network_error_retries_con_backoff()` — Cubre network error retries con backoff.
- [x] Hecho `test_agota_reintentos_y_relanza()` — Cubre agota reintentos y relanza.
- [x] Hecho `test_devuelve_primera_respuesta_exitosa()` — Cubre devuelve primera respuesta exitosa.
- [x] Hecho `test_bad_request_no_se_reintenta()` — Cubre bad request no se reintenta.
- [x] Hecho `test_forbidden_no_se_reintenta()` — Cubre forbidden no se reintenta.
- [x] Hecho `test_max_retries_invalido()` — Cubre max retries invalido.
- [x] Hecho `test_dividir_texto_corto_no_cambia()` — Cubre dividir texto corto no cambia.
- [x] Hecho `test_dividir_texto_largo_por_lineas()` — Cubre dividir texto largo por lineas.
- [x] Hecho `test_dividir_texto_linea_unica_gigante()` — Cubre dividir texto linea unica gigante.
- [x] Hecho `test_safe_answer_ignora_query_caducada()` — Cubre safe answer ignora query caducada.
- [x] Hecho `test_safe_edit_cae_a_mensaje_nuevo_si_no_puede_editar()` — Cubre safe edit cae a mensaje nuevo si no puede editar.
- [x] Hecho `test_safe_edit_no_envia_mensaje_si_no_hay_cambios()` — Cubre safe edit no envia mensaje si no hay cambios.
- [x] Hecho `test_menu_global_y_admin_solo_con_generacion_y_admin()` — Cubre menu global y admin solo con generacion y admin.

### Infraestructura

#### `.dockerignore`

Rol: Exclusiones del contexto Docker

Estado: [x] Hecho

- Sin símbolos Python.

#### `.env.example`

Rol: Plantilla de variables de entorno

Estado: [x] Hecho

- Sin símbolos Python.

#### `.gitattributes`

Rol: Normalización de finales de línea y reglas binarias

Estado: [x] Hecho

- Sin símbolos Python.

#### `.github/workflows/docker.yml`

Rol: Workflow de tests, build y publicación de la imagen Docker

Estado: [x] Hecho

- Sin símbolos Python.

#### `.github/workflows/docs-status.yml`

Rol: Workflow de verificación del bloque de estado y tests

Estado: [x] Hecho

- Sin símbolos Python.

#### `.gitignore`

Rol: Exclusiones de Git

Estado: [x] Hecho

- Sin símbolos Python.

#### `Dockerfile`

Rol: Imagen Python 3.13-slim con usuario uid 1000 y healthcheck

Estado: [x] Hecho

- Sin símbolos Python.

#### `docker-compose.nas.yml`

Rol: Orquestación para NAS UGREEN con imagen GHCR

Estado: [x] Hecho

- Sin símbolos Python.

#### `docker-compose.yml`

Rol: Orquestación local con volumen de datos y healthcheck

Estado: [x] Hecho

- Sin símbolos Python.

#### `docker-entrypoint.sh`

Rol: Ajusta propietario de data y baja privilegios

Estado: [x] Hecho

- Sin símbolos Python.

#### `pyproject.toml`

Rol: Metadatos, dependencias y extras de desarrollo

Estado: [~] Parcial

- Sin símbolos Python.

#### `requirements.txt`

Rol: Dependencias de ejecución fijadas

Estado: [x] Hecho

- Sin símbolos Python.

#### `scripts/generate_readme_status.py`

Rol: Generador del bloque de estado del README

Estado: [x] Hecho

- [x] Hecho `read_manifest()` — Carga el manifiesto TOML de estado.
- [x] Hecho `discover_python_symbols()` — Inventa funciones y clases mediante AST.
- [x] Hecho `discover_files()` — Descubre los archivos Python y de infraestructura incluidos.
- [x] Hecho `validate_manifest()` — Detecta entradas faltantes, obsoletas o con estado inválido.
- [x] Hecho `build_report()` — Genera el bloque Markdown de estado.
- [x] Hecho `extract_block()` — Extrae el contenido actual entre marcadores.
- [x] Hecho `replace_block()` — Reemplaza solo el contenido entre marcadores.
- [x] Hecho `main()` — Implementa los modos write y check del generador.

#### `scripts/status_manifest.toml`

Rol: Fuente curada de estados, roles, hitos y pendientes

Estado: [x] Hecho

- Sin símbolos Python.

### Documentación

#### `README.md`

Rol: Documentación de uso, configuración, despliegue y estado generado

Estado: [x] Hecho

- Sin símbolos Python.


### Pendientes agregados

- Global — Implementar proveedor AI real; ConfiguredAIImageProvider sigue sin API integrada.
- Global — Añadir lint y type-check a CI cuando existan herramientas configuradas.
- Global — Renormalizar finales de línea existentes con git add --renormalize . si se autoriza.
- Global — Ampliar tests: arrancar_app completo, volver, cerrar, cancelar y volver_menu, y fragmentación de texto.
- `pyproject.toml` — Añadir configuración de lint y type-check.
- `pyproject.toml` — estado [~] Parcial
- `src/bot.py` — Añadir test de ciclo completo de arrancar_app.
- `src/handlers/admin.py::volver_menu_admin` — Implementado; sin test específico.
- `src/handlers/admin.py::cerrar_admin` — Implementado; sin test específico.
- `src/handlers/admin.py::cancelar_admin` — Implementado; sin test específico.
- `src/handlers/admin.py` — Añadir tests de volver_menu_admin, cerrar_admin y cancelar_admin.
- `src/handlers/entreno.py::_editar_o_responder` — Fallback implementado; falta test de fragmentación de texto.
- `src/handlers/entreno.py::solicitar_busqueda` — Implementado; sin test específico.
- `src/handlers/entreno.py::volver` — Implementado; sin test específico.
- `src/handlers/entreno.py` — Añadir tests de solicitar_busqueda y volver.
- `src/services/image_provider.py` — Implementar API real en ConfiguredAIImageProvider.
<!-- STATUS:END -->

> El bloque anterior describe el estado real del bot archivo a archivo y función a función. Se genera desde el código y `scripts/status_manifest.toml`; no se edita a mano.

## Comandos

| Comando | Acceso | Descripción |
|---|---|---|
| `/start` | Usuarios autorizados | Bienvenida y lista de acciones disponibles |
| `/help` | Usuarios autorizados | Muestra la ayuda con las acciones disponibles |
| `/entreno <prompt>` | Usuarios autorizados | Genera el entrenamiento y envía su ficha visual |
| `/admin` | Solo administradores | Estado del bot, listado de imágenes y regeneración de la caché de ejercicios |

> El menú de comandos global (`start`, `help`, `entreno`) se configura con `BotCommandScopeAllPrivateChats`. Los administradores ven además `/admin` mediante `BotCommandScopeChat`.
>
> **El bot solo opera en chats privados.** Los comandos, botones y callbacks se ignoran fuera de un chat privado, aunque el usuario esté autorizado. Esto evita que los entrenamientos y el panel de administración se usen en grupos o supergrupos.

## Uso

Ejemplo de prompt:

```
/entreno Calentamiento: 10 min bici; Principal: 4x8 sentadilla descanso 90s, 3x10 press banca descanso 60s; Core: 3x30s plancha descanso 30s
```

El bot responde con el entrenamiento estructurado y una imagen PNG con una tarjeta por bloque. Cada ejercicio usa su imagen de la librería local si existe, con normalización de mayúsculas/acentos y matching difuso; si no, se genera una imagen mock con la paleta del club (modo `mock`). Los botones persistentes son **🤖 Generar entrenamiento** y **❓ Ayuda**.

### Panel de administración

`/admin` abre un menú inline con:

- **📊 Estado**: proveedor de imágenes configurado, número y tamaño de imágenes en caché, paleta, logo, persistencia y número de usuarios. No muestra tokens ni claves de API.
- **🖼️ Listar imágenes**: nombres de archivo de la librería local, todos en una carpeta plana.
- **🔄 Regenerar imagen**: pide el nombre de un ejercicio, elimina su imagen exacta bajo `filelock` y genera un PNG con nombre normalizado. Acepta pistas de grupo, por ejemplo `pecho press banca`. Solo disponible con `IMAGE_PROVIDER_MODE=mock`; en `cache_only` se rechaza para no borrar imágenes aportadas manualmente.
- **Cerrar** o `/cancel`: termina el panel.

## Estructura del proyecto

```
NoLimitsBot/
├── main.py                     # Entry point (delega en src/bot.py)
├── pyproject.toml              # Dependencias y metadatos
├── Dockerfile                  # Imagen Docker
├── docker-compose.yml          # Orquestación local
├── docker-compose.nas.yml      # Orquestación para NAS UGREEN
├── .env.example                # Plantilla de variables de entorno
│
├── src/
│   ├── config.py               # Token, usuarios, rutas y variables de imágenes
│   ├── club_palette.py         # Paleta HEX y estilo de renderizado
│   ├── bot.py                  # Bootstrap, registro de handlers y polling
│   ├── health.py               # Healthcheck local basado en el heartbeat
│   ├── models/
│   │   └── workout.py          # Workout / WorkoutBlock / Exercise
│   ├── handlers/
│   │   ├── start.py            # /start, /help y botones del teclado
│   │   ├── entreno.py          # /entreno -> texto + imagen
│   │   └── admin.py            # /admin -> estado, imágenes y regeneración
│   ├── services/
│   │   ├── workout_parser.py   # Prompt -> modelo Workout
│   │   ├── workout_renderer.py # Workout -> PNG con Pillow
│   │   └── image_provider.py   # Búsqueda plana/fuzzy + filelock + mock/AI
│   └── utils/
│       ├── auth.py             # Autorización de usuarios y administradores
│       └── telegram.py         # Reintentos, menú de comandos y respuestas
│
├── tests/                      # Tests (pytest + pytest-asyncio)
├── assets/branding/            # Logo del club
└── data/                       # Estado persistente (volumen en Docker/NAS)
    ├── bot_data.pickle         # Estado de usuarios (PicklePersistence)
    └── assets/exercises/       # Librería plana solo PNG: <grupo>__<ejercicio>.png | <ejercicio>.png
        └── webp/               # Archivo histórico de WebP (no se lee)
```

## Arquitectura por capas

```
[ Handlers ]  →  [ Services ]  →  [ Utils / Config ]
     │                 │
     │  mensajes       │  lógica sin telegram
     ▼                 ▼
 cmd_entreno()     workout_parser.parse_workout_prompt()
 cmd_admin()       workout_renderer.render_workout_image()
                   image_provider.resolve_exercise_image()
```

- **Handlers**: reciben y responden mensajes de Telegram; delegan la lógica a servicios.
- **Services**: lógica de negocio sin imports de `telegram`; se testean sin mocks de la biblioteca.
- **Utils/Config**: autorización, reintentos, construcción de teclados y configuración centralizada.

## Configuración

Copia `.env.example` a `.env` y completa:

```env
TELEGRAM_BOT_TOKEN=123456789:ABCDEF1234567890
USUARIOS_AUTORIZADOS=123456789,987654321
USUARIOS_ADMIN=987654321

IMAGE_PROVIDER_MODE=mock        # mock | cache_only | ai (futuro)
IMAGE_FUZZY_MIN_SCORE=85        # Umbral 0-100 del matching difuso
IMAGE_API_URL=
IMAGE_API_KEY=
IMAGE_MODEL=
EXERCISE_ASSETS_DIR=data/assets/exercises

CLUB_PALETTE=yellow_accent      # yellow_accent | black_dominant | yellow_black_blocks
CLUB_LOGO_PATH=assets/branding/icono.png
```

`USUARIOS_ADMIN` controla quién puede usar `/admin`; esos IDs también están autorizados para `/entreno`. El bot valida la configuración al arrancar (listas no vacías, modo de imágenes, umbral y paleta), comprueba que `data/` sea escribible y que la carpeta de imágenes también lo sea cuando se usa `mock`; aborta con un error legible si algo falla.

Los timeouts de las conversaciones requieren `python-telegram-bot[job-queue]`; la dependencia ya está fijada en `requirements.txt` y `pyproject.toml`.

### Paleta y logo del club

- Paletas en `src/club_palette.py`: `yellow_accent`, `black_dominant`, `yellow_black_blocks`. Se seleccionan con `CLUB_PALETTE` al arrancar.
- El logo (`CLUB_LOGO_PATH`, por defecto `assets/branding/icono.png`) se inserta en cada ficha. Si no existe, se registra un warning y la ficha se genera igual.

### Imágenes de ejercicios (NAS-first)

- La librería es una **carpeta plana y solo PNG**: `EXERCISE_ASSETS_DIR` (por defecto `data/assets/exercises`). No hay subcarpetas por músculo y solo se lee el directorio raíz; `.locks/`, los archivos ocultos y la carpeta `webp/` se ignoran.
- Convención de nombres: `<grupo>__<ejercicio>.png` cuando aplica un grupo muscular (`pecho__press_banca.png`) o `<ejercicio>.png` para ejercicios genéricos/multi-grupo (`sled_push.png`). Se eliminan tildes, pasa a minúsculas y los separadores se unifican con `_`; `__` separa grupo y ejercicio.
- Los `.webp` se archivan en `exercises/webp/` como copia histórica: **no se leen** ni se usan para resolver ejercicios. Si se mueve esa carpeta, el bot sigue funcionando igual porque solo consume los PNG de la raíz.
- La caché plana se consulta **antes** de cualquier proveedor (`mock`, `ai` o `cache_only`) y las escrituras/regeneraciones siempre generan `.png` canónico.
- Resolución: coincidencia exacta por nombre completo o por ejercicio (ignorando el prefijo `<grupo>__`) → palabras clave → fuzzy con `rapidfuzz` y `IMAGE_FUZZY_MIN_SCORE` (por defecto `85`). Si el texto empieza por un grupo conocido, se prefiere ese prefijo.
- A igualdad de coincidencia se prefiere el archivo genérico sobre el prefijado por grupo. `/admin` y la invalidación solo borran coincidencias exactas.
- Con `mock`, si falta la imagen se genera una local con Pillow y la paleta del club; con `cache_only` solo se usan las ya presentes; con `ai` el punto de extensión está preparado pero sin API integrada.
- Escrituras, regeneraciones e invalidaciones usan `filelock` por ejercicio y escritura atómica (`.tmp` + `os.replace`) para evitar carreras en NAS.
- Para poblar la librería manualmente, copia el PNG directamente en la carpeta con el nombre normalizado. `/admin` permite regenerar una imagen concreta sin borrar el resto.

## Desarrollo

```bash
pip install -e ".[dev]"
python main.py
```

En Windows PowerShell, crea y usa el entorno virtual del proyecto para que la
instalación y el arranque utilicen el mismo intérprete:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m src.bot
```

### Tests

```bash
.venv\Scripts\python -m pytest tests/ -v
```

### Mantener el estado documentado

```bash
python scripts/generate_readme_status.py --write
python scripts/generate_readme_status.py --check
```

El generador descubre archivos, funciones, clases y métodos con `ast`; `scripts/status_manifest.toml` aporta el rol, el estado y las notas. Si se añade o elimina un símbolo de `src/` o `scripts/`, actualiza el manifest y vuelve a generar el bloque. El workflow `.github/workflows/docs-status.yml` verifica que el bloque esté alineado y ejecuta la suite de tests.

## Docker

```bash
docker compose up --build
```

> El entrypoint ajusta el propietario de `data/` al usuario del bot (uid 1000) y baja privilegios antes de ejecutar la aplicación. Si el NAS no permite `chown` (por ejemplo, un volumen SMB/CIFS), ejecuta una vez en el host `mkdir -p data && chown -R 1000:1000 data`.
>
> Para usar una librería externa de imágenes, monta el volumen sobre `/app/data/assets/exercises` (o configura `EXERCISE_ASSETS_DIR`).

### Despliegue en NAS UGREEN (UGOS Pro)

El flujo recomendado es usar la imagen precompilada que publica `.github/workflows/docker.yml` en `ghcr.io/antoniio018/nolimits-bot:latest` en cada `git push` a `main`.

1. En la app **Docker** del NAS: **Proyecto → Crear** → nombre `nolimits-bot`.
2. Pega el contenido de `docker-compose.nas.yml` y pulsa **Implementar**.
3. En esa carpeta añade `.env` con token e IDs, y crea `data/` (puede estar vacía; el bot crea lo necesario).
4. Si no arranca, vuelve a pulsar **Implementar**.

Para actualizar: haz `git push` y después **Docker → Proyecto → `nolimits-bot` → ··· → Actualizar**. El estado en `data/` se conserva porque es un volumen.

> El bot solo hace llamadas salientes a Telegram (no abre puertos), por lo que no hace falta exponer red ni mapear puertos en el NAS.
>
> El healthcheck de Docker usa un **heartbeat local** (`data/heartbeat`, actualizado cada 60 s por el bot): `python -m src.health` devuelve error si el archivo no existe o tiene más de 120 s. Así se detecta un polling colgado, no solo que la API de Telegram responda.
