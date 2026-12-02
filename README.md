# claud-gif

Versión orientada a **GitHub Codespaces** y ejecución remota segura del bot de stickers de WhatsApp (`#m-ga`, `#s`, `#s+a`, `#tomp4`, `#toimg`, `#s-name`, `#recortar` y comandos de dueño), con **panel web local** para vincular la cuenta mediante **código QR** o **código de vinculación por número de teléfono**, además de modo consola (`--headless`).

## Abrir y ejecutar en GitHub Codespaces

1. Sube o abre la carpeta `claud-gif` en un repositorio de GitHub y crea un Codespace (**Code → Codespaces → Create codespace**).
2. El archivo [.devcontainer/devcontainer.json](.devcontainer/devcontainer.json) ejecuta automáticamente [.devcontainer/setup.sh](.devcontainer/setup.sh), que instala `ffmpeg`/`ffprobe` y las dependencias de Python ([requirements.txt](requirements.txt)).
3. Inicia el panel web (puerto `8080` reenviado de forma **privada**):
   ```bash
   python main.py
   ```
   O en modo demostración sin WhatsApp real:
   ```bash
   python main.py --demo
   ```
4. En la consola aparecerá el **token de acceso** y la URL con `?token=...`. Abre el puerto reenviado `8080` en Codespaces e ingresa el token (se guarda en una cookie `HttpOnly`).

## Cómo vincular WhatsApp en la interfaz web

1. **Con código QR**: deja seleccionado **Código QR** y pulsa **Iniciar**. Escanea el QR en tu teléfono (*WhatsApp → Dispositivos vinculados*).
2. **Con código de vinculación**: selecciona **Código por número**, escribe tu número con código de país sin `+` ni espacios (ej. `50212345678`) y pulsa **Iniciar**. Aparecerá el código de 8 caracteres para ingresarlo en *WhatsApp → Dispositivos vinculados → Vincular con número*.

## Modo consola (`--headless`)

- Con QR en terminal:
  ```bash
  python main.py --headless
  ```
- Con código de vinculación:
  ```bash
  python main.py --headless --pairing-number 50212345678
  ```
- Detén limpiamente con `Ctrl+C`.

## Seguridad y precauciones

- **Token de acceso obligatorio**: el panel web escucha en `127.0.0.1:8080` y exige token (`CLAUD_GIF_TOKEN` o uno aleatorio por sesión). No hagas público el puerto `8080` en Codespaces.
- **Sin secretos en el repositorio**: `.gitignore` excluye `session/`, `whatsapp.db*`, `temp/`, `logs/`, `output/`, `settings.json` y `.env`.
- **Limpieza al desvincular**: el botón **Cerrar sesión** desvincula el dispositivo y elimina la base de sesión (`whatsapp.db*`) y los archivos temporales.
- **Riesgo de cuenta WhatsApp**: WhatsApp no permite oficialmente bots en cuentas normales. Usa preferiblemente un número secundario y mantén `#publico off` (por defecto solo responde a tu cuenta vinculada y dueños configurados).
