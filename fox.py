import sys
import os
import time
import random
import threading
import keyboard
import numpy as np
import customtkinter as ctk
from PIL import Image
import pystray
from pystray import MenuItem as item
from gtts import gTTS
import sounddevice as sd
import soundfile as sf
import win32gui
import win32con
from tkinter import filedialog, colorchooser
import json

# --- IMPORTACIÓN SEGURA DE ELEVENLABS ---
try:
    from elevenlabs.client import ElevenLabs
    ELEVENLABS_AVAILABLE = True
except ImportError:
    ELEVENLABS_AVAILABLE = False

try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(2) 
except Exception as e:
    print(f"No se pudo activar DPI Awareness: {e}")

CONFIG_FILE = "config.json"

# --- CONFIGURACIÓN POR DEFECTO ---
CONFIG = {
    "tema_visual": "Dark",
    "motor_voz": "gtts",  # Opciones: "gtts" o "elevenlabs"
    "elevenlabs": {
        "api_key": "",
        "voice_id": "cgSgspJ2msm6clMCwBBb", 
        "model_id": "eleven_flash_v2_5"     
    },
    "ui": {
        "overlay": {
            "opacity": 0.95, 
            "color": "#18181c", 
            "entry_color": "#22222a",
            "text_color": "#ffffff", 
            "font": "Segoe UI",
            "size_w": 480, 
            "size_h": 48,
            "corner_radius": 12,
            "icon_color": "#ffffff",
            "icon_size": 15
        },
        "app": {"opacity": 1.0, "color": "#2b2b2b"}
    },
    "audio": {
        "volumen_local": 0.5,
        "servicio": "gTTS",
        "lang": "es",
        "tld": "com.mx"
    },
    "hotkeys": {
        "abrir_overlay": "F8"
    },
    "atajos": {
        "/nochat": {"tecla": "F7", "tipo": "sistema", "accion": "toggle_nochat"},
        "/mute": {"tecla": "F4", "tipo": "sistema", "accion": "toggle_mute"}
    },
    "estados": {
        "enviar_lol": True,
        "audio_local": True
    },
    "dispositivos": {"cable_virtual": "CABLE Input"},
    "lol": {"titulo_ventana": "League of Legends (TM) Client"},
    "macros_texto": [],
    "macros_audio": [],
    "iconos": {
        "logo": {"tipo": "emoji", "valor": "🦊"},
        "mic_on": {"tipo": "emoji", "valor": "🔊"},
        "mic_off": {"tipo": "emoji", "valor": "🔇"},
        "chat_on": {"tipo": "emoji", "valor": "🎮"},
        "chat_off": {"tipo": "emoji", "valor": "📴"}
    }
}

def cargar_configuracion():
    global CONFIG
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                datos_guardados = json.load(f)
                for k, v in datos_guardados.items():
                    if isinstance(v, dict) and k in CONFIG:
                        CONFIG[k].update(v)
                    else:
                        CONFIG[k] = v
        except Exception as e:
            print(f"Error al cargar la configuración: {e}")

def guardar_configuracion():
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(CONFIG, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Error al guardar la configuración: {e}")

cargar_configuracion()
ctk.set_appearance_mode(CONFIG.get("tema_visual", "Dark"))
ctk.set_default_color_theme("blue")

class TTSProxyApp:
    def __init__(self):
        self.audio_lock = threading.Lock()

        # --- VENTANA PRINCIPAL ---
        self.root = ctk.CTk()
        self.root.title("TTS Proxy - Panel de Control")
        self.root.geometry("740x680")
        self.root.resizable(False, False)
        
        if os.path.exists("app_icon.ico"):
            try:
                self.root.iconbitmap("app_icon.ico")
            except Exception as e:
                print(f"No se pudo asignar el icono: {e}")
        
        self.root.attributes("-alpha", CONFIG["ui"]["app"]["opacity"])
        self.root.protocol("WM_DELETE_WINDOW", self.ocultar_a_bandeja)
        
        self.temp_tecla_texto = None
        self.temp_tecla_audio = None
        self.temp_ruta_audio = None

        # --- VENTANA OVERLAY ---
        self.overlay = ctk.CTkToplevel(self.root)
        self.overlay.title("Overlay")
        self.overlay.attributes('-topmost', True)
        self.overlay.overrideredirect(True)
        self.overlay.attributes("-alpha", CONFIG["ui"]["overlay"]["opacity"])
        
        # Corrección visual de transparencia
        self.overlay.configure(fg_color="#000001")
        self.overlay.config(background="#000001")
        self.overlay.attributes("-transparentcolor", "#000001")
        
        self.construir_diseno_overlay()
        self.actualizar_posicion_overlay()
        
        self.overlay.withdraw()
        self.root.withdraw()
        
        self.construir_interfaz_ajustes()
        self.registrar_hotkeys()
        self.iniciar_tray_icon()

    def construir_diseno_overlay(self):
        for widget in self.overlay.winfo_children():
            widget.destroy()

        r_corners = CONFIG["ui"]["overlay"].get("corner_radius", 12)
        box_color = CONFIG["ui"]["overlay"].get("entry_color", "#22222a")

        self.overlay_container = ctk.CTkFrame(
            self.overlay, 
            fg_color=CONFIG["ui"]["overlay"]["color"], 
            corner_radius=r_corners
        )
        self.overlay_container.pack(fill="both", expand=True, padx=0, pady=0)

        self.status_bar = ctk.CTkFrame(
            self.overlay_container, 
            fg_color=box_color, 
            corner_radius=max(4, r_corners - 4), 
            width=120
        )
        self.status_bar.pack(side="left", fill="y", padx=(6, 2), pady=6)
        self.status_bar.pack_propagate(False)

        self.status_bar.grid_columnconfigure(0, weight=1)
        self.status_bar.grid_columnconfigure(1, weight=0)
        self.status_bar.grid_columnconfigure(2, weight=1)
        self.status_bar.grid_columnconfigure(3, weight=1)
        self.status_bar.grid_rowconfigure(0, weight=1)

        self.lbl_overlay_logo = ctk.CTkLabel(self.status_bar, text="", anchor="center")
        self.lbl_overlay_logo.grid(row=0, column=0, sticky="nsew", padx=2)

        self.div_line = ctk.CTkFrame(self.status_bar, fg_color="#3a3a44", width=1)
        self.div_line.grid(row=0, column=1, sticky="ns", pady=6)

        self.lbl_status_mic = ctk.CTkLabel(self.status_bar, text="", anchor="center")
        self.lbl_status_mic.grid(row=0, column=2, sticky="nsew", padx=2)

        self.lbl_status_chat = ctk.CTkLabel(self.status_bar, text="", anchor="center")
        self.lbl_status_chat.grid(row=0, column=3, sticky="nsew", padx=2)

        self.entry = ctk.CTkEntry(
            self.overlay_container, 
            font=(CONFIG["ui"]["overlay"]["font"], 15, "normal"),
            fg_color=box_color, 
            text_color=CONFIG["ui"]["overlay"]["text_color"], 
            border_width=1,
            border_color="#3a3a44",
            corner_radius=max(4, r_corners - 4)
        )
        self.entry.pack(side="right", fill="both", expand=True, padx=(2, 6), pady=6)
        self.entry.bind("<Return>", self.procesar_mensaje)
        self.entry.bind("<Escape>", lambda e: self.overlay.withdraw())

        self.actualizar_iconos_overlay()

    def procesar_recurso_icono(self, config_icono, widget_destino, size_img=(20, 20)):
        if config_icono["tipo"] == "imagen" and os.path.exists(config_icono["valor"]):
            try:
                img = ctk.CTkImage(light_image=Image.open(config_icono["valor"]), size=size_img)
                widget_destino.configure(image=img, text="")
                return
            except Exception as e:
                print(f"Error cargando imagen para icono: {e}")
        
        e_size = CONFIG["ui"]["overlay"].get("icon_size", 15)
        e_color = CONFIG["ui"]["overlay"].get("icon_color", "#ffffff")
        widget_destino.configure(
            image="", 
            text=config_icono["valor"], 
            font=("Segoe UI", e_size),
            text_color=e_color
        )

    def actualizar_iconos_overlay(self):
        tam_num = CONFIG["ui"]["overlay"].get("icon_size", 15)
        tam_img = (tam_num + 4, tam_num + 4)

        self.procesar_recurso_icono(CONFIG["iconos"]["logo"], self.lbl_overlay_logo, size_img=tam_img)
        mic_key = "mic_on" if CONFIG["estados"]["audio_local"] else "mic_off"
        self.procesar_recurso_icono(CONFIG["iconos"][mic_key], self.lbl_status_mic, size_img=tam_img)
        chat_key = "chat_on" if CONFIG["estados"]["enviar_lol"] else "chat_off"
        self.procesar_recurso_icono(CONFIG["iconos"][chat_key], self.lbl_status_chat, size_img=tam_img)

    def iniciar_tray_icon(self):
        if os.path.exists("tray_icon.png"):
            try:
                image = Image.open("tray_icon.png")
            except Exception as e:
                print(f"Error al procesar tray_icon.png: {e}")
                image = Image.new('RGB', (64, 64), color=(30, 30, 36))
        else:
            image = Image.new('RGB', (64, 64), color=(30, 30, 36))
            
        menu = (item('Ajustes', self.mostrar_ajustes), item('Salir', self.cerrar_aplicacion))
        self.tray = pystray.Icon("TTSProxy", image, "TTS Proxy Automation", menu)
        threading.Thread(target=self.tray.run, daemon=True).start()

    def mostrar_ajustes(self, icon=None, item=None):
        self.root.after(0, self.root.deiconify)

    def ocultar_a_bandeja(self):
        self.root.withdraw()

    def cerrar_aplicacion(self, icon=None, item=None):
        self.tray.stop()
        self.root.quit()

    def mostrar_overlay(self):
        self.entry.delete(0, 'end')
        self.actualizar_iconos_overlay()
        self.overlay.deiconify()
        self.overlay.focus_force()
        self.entry.focus_set()

    def actualizar_posicion_overlay(self):
        ancho_pantalla = self.root.winfo_screenwidth()
        w = CONFIG["ui"]["overlay"]["size_w"]
        h = CONFIG["ui"]["overlay"]["size_h"]
        self.overlay.geometry(f"{w}x{h}+{ancho_pantalla - w - 20}+20")

    def cambiar_color_overlay(self):
        color_g = colorchooser.askcolor(initialcolor=CONFIG["ui"]["overlay"]["color"], title="Fondo del Overlay")
        if color_g[1]:
            CONFIG["ui"]["overlay"]["color"] = color_g[1]
            self.overlay_container.configure(fg_color=color_g[1])
            self.btn_color_indicator.configure(fg_color=color_g[1])
            guardar_configuracion()

    def cambiar_color_entrada(self):
        color_g = colorchooser.askcolor(initialcolor=CONFIG["ui"]["overlay"].get("entry_color", "#22222a"), title="Fondo de Entrada de Texto / Box")
        if color_g[1]:
            CONFIG["ui"]["overlay"]["entry_color"] = color_g[1]
            self.entry.configure(fg_color=color_g[1])
            self.status_bar.configure(fg_color=color_g[1])
            self.btn_entry_color_indicator.configure(fg_color=color_g[1])
            guardar_configuracion()

    def cambiar_color_texto(self):
        color_g = colorchooser.askcolor(initialcolor=CONFIG["ui"]["overlay"]["text_color"], title="Color de Fuente")
        if color_g[1]:
            CONFIG["ui"]["overlay"]["text_color"] = color_g[1]
            self.entry.configure(text_color=color_g[1])
            self.btn_text_color_indicator.configure(fg_color=color_g[1])
            guardar_configuracion()

    def cambiar_color_emojis(self):
        color_g = colorchooser.askcolor(initialcolor=CONFIG["ui"]["overlay"].get("icon_color", "#ffffff"), title="Color de Emojis")
        if color_g[1]:
            CONFIG["ui"]["overlay"]["icon_color"] = color_g[1]
            self.btn_emoji_color_indicator.configure(fg_color=color_g[1])
            self.actualizar_iconos_overlay()
            guardar_configuracion()

    def cambiar_tamano_emojis(self, valor):
        CONFIG["ui"]["overlay"]["icon_size"] = int(valor)
        self.lbl_emoji_size_val.configure(text=f"{int(valor)}px")
        self.actualizar_iconos_overlay()
        guardar_configuracion()

    def cambiar_estilo_esquinas(self, valor_opcion):
        mapeo = {
            "Cuadrado": 0,
            "Redondeado Suave": 8,
            "Redondeado Moderno": 14,
            "Estilo Píldora": 22
        }
        r = mapeo.get(valor_opcion, 12)
        CONFIG["ui"]["overlay"]["corner_radius"] = r
        guardar_configuracion()
        self.construir_diseno_overlay()

    def cambiar_fuente_overlay(self, fuente_seleccionada):
        CONFIG["ui"]["overlay"]["font"] = fuente_seleccionada
        self.entry.configure(font=(fuente_seleccionada, 15, "normal"))
        guardar_configuracion()

    def escalar_ancho_overlay(self, valor):
        CONFIG["ui"]["overlay"]["size_w"] = int(valor)
        self.lbl_ancho_val.configure(text=f"{int(valor)}px")
        self.actualizar_posicion_overlay()
        if not self.overlay.winfo_viewable():
            self.overlay.deiconify()
        guardar_configuracion()

    def escalar_alto_overlay(self, valor):
        CONFIG["ui"]["overlay"]["size_h"] = int(valor)
        self.lbl_alto_val.configure(text=f"{int(valor)}px")
        self.actualizar_posicion_overlay()
        if not self.overlay.winfo_viewable():
            self.overlay.deiconify()
        guardar_configuracion()

    def cambiar_tema_visual(self, tema_seleccionado):
        CONFIG["tema_visual"] = tema_seleccionado
        ctk.set_appearance_mode(tema_seleccionado)
        guardar_configuracion()

    def cambiar_motor_voz(self, motor_seleccionado):
        CONFIG["motor_voz"] = motor_seleccionado.lower()
        guardar_configuracion()

    def construir_interfaz_ajustes(self):
        tabs = ctk.CTkTabview(self.root, segmented_button_selected_color="#1f6aa5", segmented_button_selected_hover_color="#144d75")
        tabs.pack(fill="both", expand=True, padx=15, pady=15)
        
        tab_general = tabs.add("General & Voz")
        tab_ui = tabs.add("Apariencia (Overlay)")
        tab_icons = tabs.add("Iconos & Personalización")
        tab_system_keys = tabs.add("Atajos de Sistema")
        self.tab_text_macros = tabs.add("Frases Rápidas")
        self.tab_audio_macros = tabs.add("Panel de Sonidos")
        
        # --- TAB GENERAL ---
        frame_g_container = ctk.CTkScrollableFrame(tab_general, fg_color="transparent")
        frame_g_container.pack(fill="both", expand=True, padx=10, pady=10)

        ctk.CTkLabel(frame_g_container, text="Personalización General", font=("Segoe UI", 16, "bold")).pack(pady=(5, 15))

        # Configuración de apariencia de la App
        ctk.CTkLabel(frame_g_container, text="Tema Visual de la Aplicación:").pack(pady=2)
        self.combo_tema = ctk.CTkComboBox(frame_g_container, values=["Dark", "Light", "System"], command=self.cambiar_tema_visual, width=200)
        self.combo_tema.set(CONFIG.get("tema_visual", "Dark"))
        self.combo_tema.pack(pady=5)

        ctk.CTkLabel(frame_g_container, text="Volumen Local (Altavoces):").pack(pady=(10, 2))
        self.slider_volumen = ctk.CTkSlider(frame_g_container, from_=0.0, to=1.0, command=self.actualizar_volumen, width=250)
        self.slider_volumen.set(CONFIG["audio"]["volumen_local"])
        self.slider_volumen.pack(pady=5)

        # Configuración de Motores de Voz (gTTS & ElevenLabs)
        ctk.CTkLabel(frame_g_container, text="Motor de Síntesis de Voz (TTS):", font=("Segoe UI", 13, "bold")).pack(pady=(20, 5))
        self.combo_motor = ctk.CTkComboBox(frame_g_container, values=["gTTS", "ElevenLabs"], command=self.cambiar_motor_voz, width=200)
        self.combo_motor.set("ElevenLabs" if CONFIG.get("motor_voz") == "elevenlabs" else "gTTS")
        self.combo_motor.pack(pady=5)

        # Frame de ajuste de ElevenLabs
        frame_el_fields = ctk.CTkFrame(frame_g_container, fg_color=("#f2f2f7", "#1e1e24"), corner_radius=10, border_width=1, border_color=("#d1d1d6", "#2f2f38"))
        frame_el_fields.pack(fill="x", padx=10, pady=10)

        ctk.CTkLabel(frame_el_fields, text="Parámetros de ElevenLabs", font=("Segoe UI", 12, "bold")).pack(pady=8)

        # API Key
        ctk.CTkLabel(frame_el_fields, text="ElevenLabs API Key:").pack(pady=2)
        self.entry_el_key = ctk.CTkEntry(frame_el_fields, width=320, placeholder_text="Pega tu API Key de ElevenLabs", show="*")
        self.entry_el_key.insert(0, CONFIG.get("elevenlabs", {}).get("api_key", ""))
        self.entry_el_key.pack(pady=4)

        # Voice ID
        ctk.CTkLabel(frame_el_fields, text="Voice ID:").pack(pady=2)
        self.entry_el_voice = ctk.CTkEntry(frame_el_fields, width=320, placeholder_text="cgSgspJ2msm6clMCwBBb (Rachel)")
        self.entry_el_voice.insert(0, CONFIG.get("elevenlabs", {}).get("voice_id", "cgSgspJ2msm6clMCwBBb"))
        self.entry_el_voice.pack(pady=4)

        # Model ID
        ctk.CTkLabel(frame_el_fields, text="Model ID:").pack(pady=2)
        self.entry_el_model = ctk.CTkEntry(frame_el_fields, width=320, placeholder_text="eleven_flash_v2_5")
        self.entry_el_model.insert(0, CONFIG.get("elevenlabs", {}).get("model_id", "eleven_flash_v2_5"))
        self.entry_el_model.pack(pady=4)

        # Botón para salvar la configuración del motor ElevenLabs
        btn_save_el = ctk.CTkButton(
            frame_el_fields, 
            text="Guardar Configuración ElevenLabs", 
            fg_color="#1f6aa5", 
            hover_color="#144d75",
            command=self.guardar_credenciales_elevenlabs
        )
        btn_save_el.pack(pady=12)
        
        # --- TAB UI (APARIENCIA AVANZADA) ---
        frame_ui_container = ctk.CTkFrame(tab_ui, fg_color="transparent")
        frame_ui_container.pack(pady=10, padx=15, fill="both", expand=True)

        # Controles de escala y opacidad
        frame_opacidad = ctk.CTkFrame(frame_ui_container, fg_color="transparent")
        frame_opacidad.pack(fill="x", pady=4)
        ctk.CTkLabel(frame_opacidad, text="Opacidad del Overlay:", width=150, anchor="w").pack(side="left")
        self.slider_opacidad = ctk.CTkSlider(frame_opacidad, from_=0.2, to=1.0, command=self.actualizar_opacidad)
        self.slider_opacidad.set(CONFIG["ui"]["overlay"]["opacity"])
        self.slider_opacidad.pack(side="left", fill="x", expand=True)

        frame_ancho = ctk.CTkFrame(frame_ui_container, fg_color="transparent")
        frame_ancho.pack(fill="x", pady=4)
        ctk.CTkLabel(frame_ancho, text="Ancho del Overlay:", width=150, anchor="w").pack(side="left")
        self.slider_ancho = ctk.CTkSlider(frame_ancho, from_=300, to=800, command=self.escalar_ancho_overlay)
        self.slider_ancho.set(CONFIG["ui"]["overlay"]["size_w"])
        self.slider_ancho.pack(side="left", fill="x", expand=True)
        self.lbl_ancho_val = ctk.CTkLabel(frame_ancho, text=f"{CONFIG['ui']['overlay']['size_w']}px", width=60)
        self.lbl_ancho_val.pack(side="right", padx=5)

        frame_alto = ctk.CTkFrame(frame_ui_container, fg_color="transparent")
        frame_alto.pack(fill="x", pady=4)
        ctk.CTkLabel(frame_alto, text="Alto del Overlay:", width=150, anchor="w").pack(side="left")
        self.slider_alto = ctk.CTkSlider(frame_alto, from_=30, to=100, command=self.escalar_alto_overlay)
        self.slider_alto.set(CONFIG["ui"]["overlay"]["size_h"])
        self.slider_alto.pack(side="left", fill="x", expand=True)
        self.lbl_alto_val = ctk.CTkLabel(frame_alto, text=f"{CONFIG['ui']['overlay']['size_h']}px", width=60)
        self.lbl_alto_val.pack(side="right", padx=5)

        # Selección de Estilo de Esquinas
        frame_esquinas = ctk.CTkFrame(frame_ui_container, fg_color="transparent")
        frame_esquinas.pack(fill="x", pady=4)
        ctk.CTkLabel(frame_esquinas, text="Estilo de Esquinas:", width=150, anchor="w").pack(side="left")
        self.combo_esquinas = ctk.CTkComboBox(
            frame_esquinas, 
            values=["Cuadrado", "Redondeado Suave", "Redondeado Moderno", "Estilo Píldora"], 
            command=self.cambiar_estilo_esquinas
        )
        mapeo_inverso = {0: "Cuadrado", 8: "Redondeado Suave", 14: "Redondeado Moderno", 22: "Estilo Píldora"}
        self.combo_esquinas.set(mapeo_inverso.get(CONFIG["ui"]["overlay"].get("corner_radius", 12), "Redondeado Moderno"))
        self.combo_esquinas.pack(side="left", fill="x", expand=True)

        # Personalización de Colores
        frame_colores_grid = ctk.CTkFrame(frame_ui_container, fg_color="transparent")
        frame_colores_grid.pack(fill="x", pady=8)

        # 1. Color de Fondo
        ctk.CTkLabel(frame_colores_grid, text="Fondo Overlay:", width=100, anchor="w").grid(row=0, column=0, padx=2, pady=4)
        self.btn_color_indicator = ctk.CTkButton(frame_colores_grid, text="", fg_color=CONFIG["ui"]["overlay"]["color"], width=25, height=20, command=self.cambiar_color_overlay)
        self.btn_color_indicator.grid(row=0, column=1, padx=4)
        ctk.CTkButton(frame_colores_grid, text="Color", command=self.cambiar_color_overlay, width=70, height=22).grid(row=0, column=2, padx=2)

        # 2. Color Entrada de Texto (Fondo)
        ctk.CTkLabel(frame_colores_grid, text="Fondo Box/Entrada:", width=110, anchor="w").grid(row=0, column=3, padx=12, pady=4)
        self.btn_entry_color_indicator = ctk.CTkButton(frame_colores_grid, text="", fg_color=CONFIG["ui"]["overlay"].get("entry_color", "#22222a"), width=25, height=20, command=self.cambiar_color_entrada)
        self.btn_entry_color_indicator.grid(row=0, column=4, padx=4)
        ctk.CTkButton(frame_colores_grid, text="Color", command=self.cambiar_color_entrada, width=70, height=22).grid(row=0, column=5, padx=2)

        # 3. Color del Texto
        ctk.CTkLabel(frame_colores_grid, text="Color Texto:", width=100, anchor="w").grid(row=1, column=0, padx=2, pady=4)
        self.btn_text_color_indicator = ctk.CTkButton(frame_colores_grid, text="", fg_color=CONFIG["ui"]["overlay"]["text_color"], width=25, height=20, command=self.cambiar_color_texto)
        self.btn_text_color_indicator.grid(row=1, column=1, padx=4)
        ctk.CTkButton(frame_colores_grid, text="Color", command=self.cambiar_color_texto, width=70, height=22).grid(row=1, column=2, padx=2)

        frame_fuente = ctk.CTkFrame(frame_ui_container, fg_color="transparent")
        frame_fuente.pack(fill="x", pady=4)
        ctk.CTkLabel(frame_fuente, text="Fuente del Texto:", width=150, anchor="w").pack(side="left")
        self.combo_fuente = ctk.CTkComboBox(frame_fuente, values=["Segoe UI", "Arial", "Impact", "Consolas"], command=self.cambiar_fuente_overlay)
        self.combo_fuente.set(CONFIG["ui"]["overlay"]["font"])
        self.combo_fuente.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(frame_ui_container, text="Ocultar Preview", fg_color=("#a1a1a1", "#3a3a3a"), text_color=("#1a1a1a", "#ffffff"), command=lambda: self.overlay.withdraw()).pack(pady=10)
        
        # --- TAB ICONOS & PERSONALIZACIÓN ---
        self.scroll_iconos = ctk.CTkScrollableFrame(tab_icons, fg_color="transparent")
        self.scroll_iconos.pack(fill="both", expand=True, padx=10, pady=10)
        self.construir_configuracion_iconos()

        # --- TAB ATAJOS DE SISTEMA ---
        frame_sys = ctk.CTkFrame(tab_system_keys, fg_color="transparent")
        frame_sys.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(frame_sys, text="Atajos Principales del Sistema", font=("Segoe UI", 14, "bold")).grid(row=0, column=0, columnspan=2, pady=15)

        ctk.CTkLabel(frame_sys, text="Entrada de Texto (Overlay):", anchor="w").grid(row=1, column=0, padx=20, pady=12, sticky="w")
        self.btn_sys_overlay = ctk.CTkButton(frame_sys, text=CONFIG["hotkeys"]["abrir_overlay"], width=160, height=32, fg_color=("#dbdbdb", "#2b2b36"), text_color=("#1a1a1a", "#ffffff"), hover_color=("#c7c7c7", "#3a3a4a"))
        self.btn_sys_overlay.configure(command=lambda: self.capturar_tecla_interfaz(self.btn_sys_overlay, "hotkeys", "abrir_overlay"))
        self.btn_sys_overlay.grid(row=1, column=1, padx=20, pady=12)

        ctk.CTkLabel(frame_sys, text="Silencio Alternado (Mute):", anchor="w").grid(row=2, column=0, padx=20, pady=12, sticky="w")
        self.btn_sys_mute = ctk.CTkButton(frame_sys, text=CONFIG["atajos"]["/mute"]["tecla"], width=160, height=32, fg_color=("#dbdbdb", "#2b2b36"), text_color=("#1a1a1a", "#ffffff"), hover_color=("#c7c7c7", "#3a3a4a"))
        self.btn_sys_mute.configure(command=lambda: self.capturar_tecla_interfaz(self.btn_sys_mute, "atajos", "/mute"))
        self.btn_sys_mute.grid(row=2, column=1, padx=20, pady=12)

        ctk.CTkLabel(frame_sys, text="Enviar a LoL Alternado (No Chat):", anchor="w").grid(row=3, column=0, padx=20, pady=12, sticky="w")
        self.btn_sys_nochat = ctk.CTkButton(frame_sys, text=CONFIG["atajos"]["/nochat"]["tecla"], width=160, height=32, fg_color=("#dbdbdb", "#2b2b36"), text_color=("#1a1a1a", "#ffffff"), hover_color=("#c7c7c7", "#3a3a4a"))
        self.btn_sys_nochat.configure(command=lambda: self.capturar_tecla_interfaz(self.btn_sys_nochat, "atajos", "/nochat"))
        self.btn_sys_nochat.grid(row=3, column=1, padx=20, pady=12)

        # --- SUB-PANEL DE MACROS ---
        self.disenar_pestana_texto()
        self.disenar_pestana_audio()

    def guardar_credenciales_elevenlabs(self):
        CONFIG["elevenlabs"]["api_key"] = self.entry_el_key.get().strip()
        CONFIG["elevenlabs"]["voice_id"] = self.entry_el_voice.get().strip()
        CONFIG["elevenlabs"]["model_id"] = self.entry_el_model.get().strip()
        guardar_configuracion()
        print("[ElevenLabs] Credenciales actualizadas correctamente.")

    # --- PANEL DINÁMICO DE CONFIGURACIÓN DE ICONOS ---
    def construir_configuracion_iconos(self):
        for widget in self.scroll_iconos.winfo_children():
            widget.destroy()

        frame_global_config = ctk.CTkFrame(self.scroll_iconos, fg_color=("#f2f2f7", "#1e1e24"), corner_radius=10, border_width=1, border_color=("#d1d1d6", "#2f2f38"))
        frame_global_config.pack(fill="x", pady=(0, 15), padx=5)

        ctk.CTkLabel(frame_global_config, text="Ajuste Global de Emojis", font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=3, pady=(8, 4), padx=10, sticky="w")

        ctk.CTkLabel(frame_global_config, text="Tamaño Emojis:").grid(row=1, column=0, padx=10, pady=5, sticky="w")
        slider_emoji_size = ctk.CTkSlider(frame_global_config, from_=10, to=30, command=self.cambiar_tamano_emojis, width=150)
        slider_emoji_size.set(CONFIG["ui"]["overlay"].get("icon_size", 15))
        slider_emoji_size.grid(row=1, column=1, padx=10, pady=5, sticky="ew")
        self.lbl_emoji_size_val = ctk.CTkLabel(frame_global_config, text=f"{CONFIG['ui']['overlay'].get('icon_size', 15)}px", width=40)
        self.lbl_emoji_size_val.grid(row=1, column=2, padx=10, pady=5)

        ctk.CTkLabel(frame_global_config, text="Color Emojis:").grid(row=2, column=0, padx=10, pady=5, sticky="w")
        self.btn_emoji_color_indicator = ctk.CTkButton(frame_global_config, text="", fg_color=CONFIG["ui"]["overlay"].get("icon_color", "#ffffff"), width=25, height=20, command=self.cambiar_color_emojis)
        self.btn_emoji_color_indicator.grid(row=2, column=1, padx=10, pady=5, sticky="w")
        ctk.CTkButton(frame_global_config, text="Seleccionar Color", command=self.cambiar_color_emojis, width=120, height=22).grid(row=2, column=2, padx=10, pady=5, sticky="e")

        mapeo_etiquetas = {
            "logo": "Icono Logo de la App:",
            "mic_on": "Micrófono Activo (On):",
            "mic_off": "Micrófono Silenciado (Off):",
            "chat_on": "Chat a Juego Activo (On):",
            "chat_off": "Chat a Juego Apagado (Off):"
        }

        for idx, (clave, item_ico) in enumerate(CONFIG["iconos"].items()):
            frame_fila = ctk.CTkFrame(self.scroll_iconos, fg_color=("#f2f2f7", "#1e1e24"), corner_radius=10, border_width=1, border_color=("#d1d1d6", "#2f2f38"))
            frame_fila.pack(fill="x", pady=6, padx=5)

            ctk.CTkLabel(frame_fila, text=mapeo_etiquetas.get(clave, clave), font=("Segoe UI", 12, "bold"), anchor="w").grid(row=0, column=0, columnspan=2, padx=12, pady=(10, 2), sticky="w")

            combo_tipo = ctk.CTkComboBox(frame_fila, values=["emoji", "imagen"], width=100, height=28)
            combo_tipo.set(item_ico["tipo"])
            combo_tipo.grid(row=1, column=0, padx=(12, 4), pady=5, sticky="w")

            entry_valor = ctk.CTkEntry(frame_fila, height=28)
            entry_valor.insert(0, item_ico["valor"])
            entry_valor.grid(row=1, column=1, padx=(4, 12), pady=5, sticky="ew")
            frame_fila.grid_columnconfigure(1, weight=1)

            frame_controles_fila = ctk.CTkFrame(frame_fila, fg_color="transparent")
            frame_controles_fila.grid(row=2, column=0, columnspan=2, sticky="ew", padx=12, pady=(2, 10))

            btn_buscar = ctk.CTkButton(
                frame_controles_fila, 
                text="Buscar...", 
                width=100, 
                height=26, 
                fg_color=("#dbdbdb", "#2b2b36"), 
                text_color=("#1a1a1a", "#ffffff"), 
                hover_color=("#c7c7c7", "#3a3a4a"),
                command=lambda e=entry_valor, c=combo_tipo: self.seleccionar_ruta_icono(e, c)
            )
            btn_buscar.pack(side="left", padx=(0, 6))

            btn_salvar = ctk.CTkButton(
                frame_controles_fila, 
                text="Guardar", 
                width=100, 
                height=26, 
                fg_color="#1f6aa5",
                hover_color="#144d75",
                command=lambda cl=clave, ct=combo_tipo, ev=entry_valor: self.actualizar_recurso_icono(cl, ct.get(), ev.get())
            )
            btn_salvar.pack(side="left")

    def seleccionar_ruta_icono(self, entrada_widget, combo_widget):
        ruta = filedialog.askopenfilename(filetypes=[("Imágenes", "*.png *.jpg *.jpeg")])
        if ruta:
            entrada_widget.delete(0, 'end')
            entrada_widget.insert(0, ruta)
            combo_widget.set("imagen")

    def actualizar_recurso_icono(self, clave, tipo, valor):
        CONFIG["iconos"][clave] = {"tipo": tipo, "valor": valor}
        guardar_configuracion()
        self.actualizar_iconos_overlay()
        print(f"[Iconos] Actualizado '{clave}' -> ({tipo}): {valor}")

    # --- CONTROL DE FRASES RÁPIDAS (MACROS DE TEXTO) ---
    def disenar_pestana_texto(self):
        for widget in self.tab_text_macros.winfo_children():
            widget.destroy()

        frame_crear = ctk.CTkFrame(self.tab_text_macros, fg_color="transparent")
        frame_crear.pack(fill="x", padx=15, pady=15)

        ctk.CTkLabel(frame_crear, text="Frase/Mensaje:").grid(row=0, column=0, padx=10, pady=10, sticky="w")
        self.entry_macro_texto = ctk.CTkEntry(frame_crear, placeholder_text="Ej: ¡F por esa play!", width=240, height=32)
        self.entry_macro_texto.grid(row=0, column=1, padx=10, pady=10)

        self.btn_bind_macro_texto = ctk.CTkButton(frame_crear, text="Grabar Atajo", width=120, height=32, fg_color=("#dbdbdb", "#2b2b36"), text_color=("#1a1a1a", "#ffffff"), hover_color=("#c7c7c7", "#3a3a4a"))
        self.btn_bind_macro_texto.configure(command=self.grabar_tecla_macro_texto)
        self.btn_bind_macro_texto.grid(row=0, column=2, padx=10, pady=10)

        btn_add = ctk.CTkButton(frame_crear, text="Añadir Frase", fg_color="#1f6aa5", hover_color="#144d75", width=110, height=32, command=self.guardar_macro_texto)
        btn_add.grid(row=0, column=3, padx=10, pady=10)

        ctk.CTkLabel(self.tab_text_macros, text="Tus frases configuradas:", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=15, pady=(5, 0))
        self.scroll_texto = ctk.CTkScrollableFrame(self.tab_text_macros, height=320, fg_color="transparent")
        self.scroll_texto.pack(fill="both", expand=True, padx=15, pady=10)

        self.actualizar_lista_texto_macros()

    def grabar_tecla_macro_texto(self):
        self.btn_bind_macro_texto.configure(text="Presione tecla...", state="disabled")
        def listen():
            time.sleep(0.2)
            evento = keyboard.read_event(suppress=True)
            if evento.event_type == "down":
                self.temp_tecla_texto = evento.name.upper()
                self.root.after(0, lambda: self.btn_bind_macro_texto.configure(text=self.temp_tecla_texto, state="normal"))
        threading.Thread(target=listen, daemon=True).start()

    def guardar_macro_texto(self):
        texto = self.entry_macro_texto.get().strip()
        tecla = self.temp_tecla_texto
        if not texto or not tecla:
            return
        
        CONFIG["macros_texto"].append({"texto": texto, "tecla": tecla})
        guardar_configuracion()
        self.registrar_hotkeys()
        
        self.entry_macro_texto.delete(0, 'end')
        self.temp_tecla_texto = None
        self.btn_bind_macro_texto.configure(text="Grabar Atajo")
        self.actualizar_lista_texto_macros()

    def actualizar_lista_texto_macros(self):
        for widget in self.scroll_texto.winfo_children():
            widget.destroy()

        for idx, item in enumerate(CONFIG.get("macros_texto", [])):
            frame_item = ctk.CTkFrame(self.scroll_texto, fg_color=("#f2f2f7", "#22222a"), corner_radius=6)
            frame_item.pack(fill="x", pady=4, padx=5)
            
            ctk.CTkLabel(frame_item, text=f"[{item['tecla']}]", font=("Segoe UI", 11, "bold"), text_color="#1f6aa5", width=90, anchor="w").pack(side="left", padx=10)
            ctk.CTkLabel(frame_item, text=item["texto"], anchor="w", font=("Segoe UI", 12)).pack(side="left", fill="x", expand=True, padx=5)
            
            btn_del = ctk.CTkButton(frame_item, text="Eliminar", fg_color="#a83232", hover_color="#802323", width=70, height=26, command=lambda i=idx: self.eliminar_macro_texto(i))
            btn_del.pack(side="right", padx=10)

    def eliminar_macro_texto(self, index):
        CONFIG["macros_texto"].pop(index)
        guardar_configuracion()
        self.registrar_hotkeys()
        self.actualizar_lista_texto_macros()

    # --- CONTROL DEL PANEL DE SONIDOS (MACROS DE AUDIO) ---
    def disenar_pestana_audio(self):
        for widget in self.tab_audio_macros.winfo_children():
            widget.destroy()

        frame_crear = ctk.CTkFrame(self.tab_audio_macros, fg_color="transparent")
        frame_crear.pack(fill="x", padx=15, pady=15)

        self.btn_seleccionar_audio = ctk.CTkButton(frame_crear, text="Seleccionar Archivo", fg_color=("#dbdbdb", "#2b2b36"), text_color=("#1a1a1a", "#ffffff"), hover_color=("#c7c7c7", "#3a3a4a"), width=180, height=32, command=self.buscar_archivo_audio)
        self.btn_seleccionar_audio.grid(row=0, column=0, padx=10, pady=10)

        self.btn_bind_macro_audio = ctk.CTkButton(frame_crear, text="Grabar Atajo", width=120, height=32, fg_color=("#dbdbdb", "#2b2b36"), text_color=("#1a1a1a", "#ffffff"), hover_color=("#c7c7c7", "#3a3a4a"))
        self.btn_bind_macro_audio.configure(command=self.grabar_tecla_macro_audio)
        self.btn_bind_macro_audio.grid(row=0, column=1, padx=10, pady=10)

        btn_add = ctk.CTkButton(frame_crear, text="Añadir Sonido", fg_color="#1f6aa5", hover_color="#144d75", width=110, height=32, command=self.guardar_macro_audio)
        btn_add.grid(row=0, column=2, padx=10, pady=10)

        ctk.CTkLabel(self.tab_audio_macros, text="Sonidos en tu panel:", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=15, pady=(5, 0))
        self.scroll_audio = ctk.CTkScrollableFrame(self.tab_audio_macros, height=320, fg_color="transparent")
        self.scroll_audio.pack(fill="both", expand=True, padx=15, pady=10)

        self.actualizar_lista_audio_macros()

    def buscar_archivo_audio(self):
        ruta = filedialog.askopenfilename(filetypes=[("Archivos de Audio", "*.mp3 *.wav")])
        if ruta:
            self.temp_ruta_audio = ruta
            nombre_archivo = os.path.basename(ruta)
            display_name = (nombre_archivo[:18] + '...') if len(nombre_archivo) > 21 else nombre_archivo
            self.btn_seleccionar_audio.configure(text=display_name)

    def grabar_tecla_macro_audio(self):
        self.btn_bind_macro_audio.configure(text="Presione tecla...", state="disabled")
        def listen():
            time.sleep(0.2)
            evento = keyboard.read_event(suppress=True)
            if evento.event_type == "down":
                self.temp_tecla_audio = evento.name.upper()
                self.root.after(0, lambda: self.btn_bind_macro_audio.configure(text=self.temp_tecla_audio, state="normal"))
        threading.Thread(target=listen, daemon=True).start()

    def guardar_macro_audio(self):
        ruta = self.temp_ruta_audio
        tecla = self.temp_tecla_audio
        if not ruta or not tecla:
            return
        
        nombre = os.path.basename(ruta)
        CONFIG["macros_audio"].append({"nombre": nombre, "ruta": ruta, "tecla": tecla})
        guardar_configuracion()
        self.registrar_hotkeys()

        self.temp_ruta_audio = None
        self.temp_tecla_audio = None
        self.btn_seleccionar_audio.configure(text="Seleccionar Archivo")
        self.btn_bind_macro_audio.configure(text="Grabar Atajo")
        self.actualizar_lista_audio_macros()

    def actualizar_lista_audio_macros(self):
        for widget in self.scroll_audio.winfo_children():
            widget.destroy()

        for idx, item in enumerate(CONFIG.get("macros_audio", [])):
            frame_item = ctk.CTkFrame(self.scroll_audio, fg_color=("#f2f2f7", "#22222a"), corner_radius=6)
            frame_item.pack(fill="x", pady=4, padx=5)
            
            ctk.CTkLabel(frame_item, text=f"[{item['tecla']}]", font=("Segoe UI", 11, "bold"), text_color="#1f6aa5", width=90, anchor="w").pack(side="left", padx=10)
            ctk.CTkLabel(frame_item, text=item["nombre"], anchor="w", font=("Segoe UI", 12)).pack(side="left", fill="x", expand=True, padx=5)
            
            btn_play = ctk.CTkButton(frame_item, text="Reproducir ▶", fg_color="#1e7127", hover_color="#124f18", width=100, height=26, command=lambda r=item["ruta"]: self.disparar_macro_sonido(r))
            btn_play.pack(side="right", padx=5)

            btn_del = ctk.CTkButton(frame_item, text="Eliminar", fg_color="#a83232", hover_color="#802323", width=70, height=26, command=lambda i=idx: self.eliminar_macro_audio(i))
            btn_del.pack(side="right", padx=10)

    def eliminar_macro_audio(self, index):
        CONFIG["macros_audio"].pop(index)
        guardar_configuracion()
        self.registrar_hotkeys()
        self.actualizar_lista_audio_macros()

    # --- ACCIONES AL PRESIONAR MACROS ---
    def disparar_macro_texto(self, texto):
        if CONFIG["estados"]["enviar_lol"]:
            threading.Thread(target=self.enviar_a_lol, args=(texto,), daemon=True).start()
        threading.Thread(target=self.procesar_voz, args=(texto,), daemon=True).start()

    def disparar_macro_sonido(self, ruta):
        threading.Thread(target=self.reproducir_archivo, args=(ruta,), daemon=True).start()

    # --- MANEJO DE ATAJOS NATIVOS ---
    def capturar_tecla_interfaz(self, boton, seccion, subclave):
        boton.configure(text="Presione una tecla...", state="disabled")
        def listen():
            time.sleep(0.2)
            try:
                evento = keyboard.read_event(suppress=True)
                if evento.event_type == "down":
                    tecla_detectada = evento.name.upper()
                    
                    if seccion == "hotkeys":
                        CONFIG["hotkeys"][subclave] = tecla_detectada
                    elif seccion == "atajos":
                        CONFIG["atajos"][subclave]["tecla"] = tecla_detectada

                    guardar_configuracion()
                    self.registrar_hotkeys()
                    self.root.after(0, lambda: boton.configure(text=tecla_detectada, state="normal"))
            except Exception as e:
                print(f"Error capturando tecla: {e}")
                self.root.after(0, lambda: boton.configure(text="Error", state="normal"))

        threading.Thread(target=listen, daemon=True).start()

    def actualizar_volumen(self, valor):
        CONFIG["audio"]["volumen_local"] = float(valor)
        guardar_configuracion()

    def actualizar_opacidad(self, valor):
        CONFIG["ui"]["overlay"]["opacity"] = float(valor)
        self.overlay.attributes("-alpha", float(valor))
        guardar_configuracion()

    def registrar_hotkeys(self):
        try:
            keyboard.unhook_all()
            
            keyboard.add_hotkey(CONFIG["hotkeys"]["abrir_overlay"], lambda: self.root.after(0, self.mostrar_overlay))
            keyboard.add_hotkey(CONFIG["atajos"]["/mute"]["tecla"], lambda: self.root.after(0, lambda: self.ejecutar_toggle("toggle_mute")))
            keyboard.add_hotkey(CONFIG["atajos"]["/nochat"]["tecla"], lambda: self.root.after(0, lambda: self.ejecutar_toggle("toggle_nochat")))

            for m_txt in CONFIG.get("macros_texto", []):
                t = m_txt.get("tecla")
                txt = m_txt.get("texto")
                if t and txt:
                    keyboard.add_hotkey(t, lambda text=txt: self.root.after(0, lambda: self.disparar_macro_texto(text)))

            for m_aud in CONFIG.get("macros_audio", []):
                t = m_aud.get("tecla")
                ruta = m_aud.get("ruta")
                if t and ruta:
                    keyboard.add_hotkey(t, lambda r=ruta: self.root.after(0, lambda: self.disparar_macro_sonido(r)))

            print("[Atajos] Mapeo de teclas de macros y sistema actualizado.")
        except Exception as e:
            print(f"Error registrando atajos en sistema: {e}")

    def procesar_mensaje(self, event):
        texto = self.entry.get().strip()
        self.overlay.withdraw()
        
        if not texto: return
        
        comando_base = texto.split()[0].lower()
        if comando_base in CONFIG["atajos"]:
            atajo = CONFIG["atajos"][comando_base]
            if atajo["tipo"] == "sistema":
                self.ejecutar_toggle(atajo["accion"])
            return

        if CONFIG["estados"]["enviar_lol"]:
            threading.Thread(target=self.enviar_a_lol, args=(texto,), daemon=True).start()
            
        threading.Thread(target=self.procesar_voz, args=(texto,), daemon=True).start()

    def ejecutar_toggle(self, accion):
        if accion == "toggle_nochat":
            CONFIG["estados"]["enviar_lol"] = not CONFIG["estados"]["enviar_lol"]
            print(f"[Estado] Transmitir a LoL: {CONFIG['estados']['enviar_lol']}")
        elif accion == "toggle_mute":
            CONFIG["estados"]["audio_local"] = not CONFIG["estados"]["audio_local"]
            print(f"[Estado] Escuchar mi propia voz (Audio Local): {CONFIG['estados']['audio_local']}")
        
        self.actualizar_iconos_overlay()

    def enviar_a_lol(self, texto):
        hwnd = win32gui.FindWindow(None, CONFIG["lol"]["titulo_ventana"])
        if hwnd:
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.15) 
            keyboard.send('enter')
            time.sleep(0.05)
            for letra in texto:
                keyboard.write(letra)
                time.sleep(random.uniform(0.02, 0.05))
            time.sleep(0.05)
            keyboard.send('enter')

    # --- ENRUTADOR SEGURO DE PROCESAMIENTO DE VOZ ---
    def procesar_voz(self, texto):
        ruta_archivo = "temp_tts.mp3"
        generado = False

        if CONFIG.get("motor_voz") == "elevenlabs" and ELEVENLABS_AVAILABLE:
            try:
                # Comprobación de API Key existente
                api_key = CONFIG["elevenlabs"].get("api_key", "").strip()
                if api_key:
                    client = ElevenLabs(api_key=api_key)
                    response = client.text_to_speech.convert(
                        text=texto,
                        voice_id=CONFIG["elevenlabs"].get("voice_id", "cgSgspJ2msm6clMCwBBb"),
                        model_id=CONFIG["elevenlabs"].get("model_id", "eleven_flash_v2_5"),
                        output_format="mp3_44100_128"
                    )
                    
                    with open(ruta_archivo, "wb") as f:
                        for chunk in response:
                            f.write(chunk)
                    generado = True
                else:
                    print("[ElevenLabs] API Key vacía, se utilizará gTTS automáticamente.")
            except Exception as e:
                print(f"[ElevenLabs] Falló la síntesis. Fallback automático a gTTS: {e}")

        # Fallback o motor gTTS activo
        if not generado:
            try:
                tts = gTTS(text=texto, lang=CONFIG["audio"]["lang"], tld=CONFIG["audio"]["tld"])
                tts.save(ruta_archivo)
            except Exception as e:
                print(f"Error procesando audio con gTTS: {e}")
                return

        self.reproducir_archivo(ruta_archivo)

    def reproducir_archivo(self, ruta_archivo):
        if not os.path.exists(ruta_archivo): return

        try:
            sd.stop()
        except Exception as e:
            print(f"Error al detener stream previo: {e}")

        with self.audio_lock:
            try:
                data, fs = sf.read(ruta_archivo)
                volumen = CONFIG["audio"]["volumen_local"]
                data_local = data * volumen 
                id_cable = self.obtener_id_dispositivo(CONFIG["dispositivos"]["cable_virtual"])
                
                hilos_reproduccion = []
                
                if CONFIG["estados"]["audio_local"]:
                    hilo_pc = threading.Thread(target=lambda: self._ejecutar_salida_segura(data_local, fs, None))
                    hilos_reproduccion.append(hilo_pc)
                
                if id_cable is not None:
                    hilo_cable = threading.Thread(target=lambda: self._ejecutar_salida_segura(data, fs, id_cable))
                    hilos_reproduccion.append(hilo_cable)
                
                for t in hilos_reproduccion:
                    t.start()
                
                for t in hilos_reproduccion:
                    t.join()
                
                sd.wait()
            except Exception as e:
                print(f"Error controlado en la reproducción de audio: {e}")

    def _ejecutar_salida_segura(self, data, fs, device_id):
        try:
            sd.play(data, fs, device=device_id)
        except Exception as e:
            print(f"PortAudio controló un conflicto en el dispositivo {device_id}: {e}")

    def obtener_id_dispositivo(self, nombre):
        for i, dev in enumerate(sd.query_devices()):
            if nombre in dev['name'] and dev['max_output_channels'] > 0:
                return i
        return None

if __name__ == "__main__":
    app = TTSProxyApp()
    app.root.mainloop()