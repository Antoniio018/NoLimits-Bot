# NoLimitsBot

Bot de Telegram centrado en **generar entrenamientos** a partir del nombre de un ejercicio o de una indicación libre, con texto estructurado y ficha visual generada con Pillow. Incluye un **panel de administración** restringido a `USUARIOS_ADMIN`. El proyecto ya no depende de PDFs ni de índices de entrenamientos.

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

### Tests

```bash
.venv\Scripts\python -m pytest tests/ -v
```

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
