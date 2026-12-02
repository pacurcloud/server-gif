# BotStickers en (Python + PyQt6) esta basado en ese proyecto 

Bot de WhatsApp para crear stickers (estáticos, animados, con texto y con audio `#s+a`), convertir entre medios y generar paquetes GIF + audio (`#m-ga`), con interfaz gráfica en PyQt6 y modo consola (`--headless`).

## Avisos importantes

- **Riesgo de bloqueo**: WhatsApp no permite oficialmente bots ni automatización en cuentas normales. Existe riesgo de suspensión temporal o permanente; se recomienda usar un **número secundario** si te preocupa tu cuenta principal.
- **Acceso restringido por defecto**: recién instalado, el bot **solo responde a tu propia cuenta vinculada** (y a los números extra que agregues en Ajustes). Si quieres abrirlo a otros contactos o grupos, usa `#publico on` o la pestaña **Ajustes**.
- **Privacidad**: la sesión se guarda localmente en tu equipo (carpeta de datos de usuario, no se envía a servidores externos) y no se registran números de teléfono en los logs.

## Requisitos

- **Python 3.10 – 3.12**
- **FFmpeg** (incluyendo `ffprobe`) disponible en el `PATH` del sistema, o configurado en la pestaña **Ajustes** (`Carpeta de FFmpeg`) / variable de entorno `FFMPEG_PATH`.

## Instalación

```bash
cd botstickers-py
pip install -r requirements.txt
```

Para ejecutar las pruebas unitarias e integración:

```bash
pip install -r requirements-dev.txt
python -m pytest tests
```

## Uso

- **Interfaz gráfica (PyQt6)**:
  ```bash
  python main.py
  ```
- **Modo sin ventana (terminal, QR ASCII)**:
  ```bash
  python main.py --headless
  ```
- **Modo demo (sin WhatsApp, usando `FakeBackend`)**:
  ```bash
  python main.py --demo
  python main.py --headless --demo
  ```

## Comandos principales

### Para usuarios
- `#s [texto]` — Crea un sticker a partir de una imagen, GIF o video (propio o citado), con texto opcional.
- `#s+a` — Sticker con audio (experimental nativo; si no es soportado, envía sticker + audio por separado).
- `#s-name "paquete" ["autor"]` — Cambia nombre/autor del sticker citado.
- `#toimg` — Convierte un sticker en imagen PNG.
- `#tomp4` — Convierte un sticker animado en video MP4.
- `#recortar` — Recorta/ajusta el medio a formato cuadrado.
- `#m-ga [video|gif]` — Convierte un video en paquete GIF en bucle + audio Opus `.ogg` (o un MP4 con sonido en modo `video`).
- `#ayuda` / `#menu` / `#help` — Muestra la lista de comandos disponibles.

### Solo dueño
- `#grupos on|off` — Activa o desactiva respuestas en grupos.
- `#privado on|off` — Activa o desactiva respuestas en chats privados.
- `#limite on|off` — Activa o desactiva límites de uso para todos.
- `#publico on|off` — Permite o bloquea que otros contactos usen el bot.
- `#listagrupos` — Lista los grupos donde está el bot (marcando con ✅ los permitidos).
- `#permitir [número]` / `#quitar [número]` — Restringe o quita grupos de la lista permitida.
- `#paquete "nombre" ["autor"] | reset` — Configura el paquete de stickers por defecto.
- `#duracion [5-30 | todos on|off]` — Ajusta la duración máxima de stickers animados.

## Notas técnicas

- La conexión real con WhatsApp usa `neonize` en `botstickers/bot/neonize_backend.py`.
- Los archivos generados y la sesión se almacenan en la carpeta de datos de la aplicación (`%LOCALAPPDATA%\BotStickers` en Windows, `~/.local/share/BotStickers` en Linux, o la ruta indicada en `BOTSTICKERS_HOME`).
- **Módulo opcional en Rust (`botstickers_rs`)**: en `rust/` se incluye un crate PyO3/maturin para acelerar el cálculo de hashes SHA-256 y la prevalidación de cabeceras multimedia antes de invocar FFmpeg. Es completamente opcional; si no está compilado, `botstickers.media.fast_core` usa automáticamente la implementación equivalente en Python puro. Para compilarlo localmente:
  ```bash
  pip install maturin
  cd rust && maturin develop --release
  ```
