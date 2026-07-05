# FoxVoice - TTS Overlay para League of Legends

FoxVoice es una herramienta de accesibilidad desarrollada en Python que proporciona un overlay in-game de Text-to-Speech (TTS) diseñado para jugadores de League of Legends. Permite introducir texto rápidamente durante la partida y replicar la salida de voz generada tanto en tu audio local como hacia plataformas de comunicación como Discord (mediante enrutamiento por cable virtual).
---

## 🧰 Prerrequisitos (Muy Importante)

Para que el sistema de enrutamiento de audio hacia Discord funcione correctamente, **es obligatorio** instalar un cable de audio virtual antes de usar el programa:
1. Descarga e instala el **[VB-Audio Virtual Cable](https://vb-audio.com/Cable/)**.
2. Una vez instalado, asegúrate de seleccionar `CABLE Output` como tu dispositivo de entrada (micrófono) dentro de las opciones de voz y video de Discord para que tus compañeros puedan escuchar el TTS.

---

## Características Principales en esta Versión (v1.0.0)

* **Interfaz Gráfica Moderna:** UI limpia, fluida y oscura impulsada por `customtkinter`.
* **Motor de Voz ElevenLabs:** Integración directa con la API de ElevenLabs para voces hiperrealistas de ultra baja latencia, con un sistema de respaldo (fallback) automático a gTTS si falla la conexión. *(Nota: En esta versión inicial no se incluye soporte para Hugging Face).*
* **Overlay Reactivo:** Captura de teclado global (ej. tecla `F8`) para superponerse al juego sin perder el foco de la partida.
* **Modo Silencioso:** Minimización directa a la bandeja del sistema (System Tray) para no estorbar en la barra de tareas.
---
### Personalización de Iconos
Permite modificar los recursos visuales base reemplazando los archivos en el directorio raíz:
* `app_icon.ico`: Modifica el icono de la ventana principal.
* `tray_icon.png`: Modifica el icono que se muestra abajo a la derecha en la bandeja de notificaciones. Si no se detecta, el programa generará un fondo neutro automáticamente para evitar errores.

> **💡 Tip de diseño para la UI:** La caja de los iconos suele verse cuadrada si cambias al tema redondeado, hazla del mismo color que el borde y no pasara nada.

---

## 🛠️ Instalación y Uso Rápido

1. Dirígete a la pestaña de **Releases** a la derecha de este repositorio.
2. Descarga el ejecutable `app.exe` de la última versión.
3. Pon el archivo en una carpeta dedicada. Al abrirlo por primera vez, generará automáticamente un archivo `config.json` donde se guardarán todas tus configuraciones.
4. **⚠️ IMPORTANTE:** Para que la librería de teclado detecte tus pulsaciones (como abrir el overlay) mientras el cliente de League of Legends está en pantalla completa, debes hacer clic derecho sobre la aplicación y seleccionar **Ejecutar como Administrador**.

---
