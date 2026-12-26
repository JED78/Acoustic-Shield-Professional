"""Traducción en vivo de la interfaz V3 (español ↔ inglés).

Un traductor por ventana (`Translator`) recorre el árbol de widgets y traduce
textos visibles sin tocar datos de usuario ni valores `itemData`. Los widgets
pintados a mano leen `_i18n_lang` (asignado por `apply_tree`) para traducir sus
rótulos.
"""

from __future__ import annotations

import re
import weakref

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import (
    QAbstractButton,
    QComboBox,
    QGroupBox,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QPlainTextEdit,
    QTabWidget,
    QTextEdit,
    QWidget,
)


def normalize_lang(lang: str | None) -> str:
    return "en" if str(lang or "").strip().lower().startswith("en") else "es"


def tr_text(lang: str | None, text: str) -> str:
    """Traduce un texto suelto según el idioma indicado."""
    return _translate(text, normalize_lang(lang))


class Translator(QObject):
    languageChanged = Signal(str)

    def __init__(self, lang: str = "es", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._lang = normalize_lang(lang)
        self._roots: list[weakref.ReferenceType] = []

    @property
    def language(self) -> str:
        return self._lang

    def t(self, es: str, en: str) -> str:
        return en if self._lang == "en" else es

    def translate(self, text: str) -> str:
        return _translate(text, self._lang)

    def _remember(self, root: QWidget) -> None:
        alive: list[weakref.ReferenceType] = []
        found = False
        for ref in self._roots:
            obj = ref()
            if obj is None:
                continue
            alive.append(ref)
            if obj is root:
                found = True
        if not found:
            try:
                alive.append(weakref.ref(root))
            except TypeError:
                pass
        self._roots = alive

    def apply_tree(self, root: QWidget | None) -> None:
        """Aplica el idioma actual a `root` y todos sus hijos; registra la raíz."""
        if root is None:
            return
        self._remember(root)
        _apply_widget(root, self._lang)
        for obj in root.findChildren(QWidget):
            _apply_widget(obj, self._lang)
        for menu in [root, *root.findChildren(QMenu)]:
            if isinstance(menu, QMenu):
                for action in menu.actions():
                    new = _translate(action.text(), self._lang)
                    if new != action.text():
                        action.setText(new)
        try:
            root.update()
        except Exception:
            pass

    def bind_plain_text(self, widget: QTextEdit | QPlainTextEdit, es: str, en: str) -> None:
        def _apply(lang: str) -> None:
            try:
                widget.setPlainText(en if lang == "en" else es)
            except RuntimeError:
                pass

        _apply(self._lang)
        # Se reaplica al cambiar el idioma mediante el propio árbol.
        widget.setProperty("_i18n_pair", (es, en))

    def set_language(self, lang: str) -> None:
        new = normalize_lang(lang)
        changed = new != self._lang
        self._lang = new
        alive: list[weakref.ReferenceType] = []
        for ref in self._roots:
            root = ref()
            if root is None:
                continue
            alive.append(ref)
            try:
                self.apply_tree(root)
            except RuntimeError:
                continue
        self._roots = alive
        if changed:
            self.languageChanged.emit(new)


def translator_for(ctx, lang: str | None = None) -> Translator:
    tr = getattr(ctx, "translator", None)
    if isinstance(tr, Translator):
        return tr
    if lang is None:
        lang = getattr(ctx, "language", "es") or "es"
    return Translator(lang)


def _apply_widget(w, lang: str) -> None:
    try:
        changed_lang = w.property("_i18n_lang") != lang
        w.setProperty("_i18n_lang", lang)
        if changed_lang:
            w.update()
    except Exception:
        pass
    if isinstance(w, QLabel):
        new = _translate(w.text(), lang)
        if new != w.text():
            w.setText(new)
    elif isinstance(w, QAbstractButton):
        new = _translate(w.text(), lang)
        if new != w.text():
            w.setText(new)
    elif isinstance(w, QGroupBox):
        new = _translate(w.title(), lang)
        if new != w.title():
            w.setTitle(new)
    elif isinstance(w, QWidget) and w.isWindow():
        new = _translate(w.windowTitle(), lang)
        if new != w.windowTitle():
            w.setWindowTitle(new)

    for getter, setter in (
        (w.toolTip, w.setToolTip),
        (w.accessibleName, w.setAccessibleName),
        (w.accessibleDescription, w.setAccessibleDescription),
    ):
        try:
            old = getter()
            if old:
                new = _translate(old, lang)
                if new != old:
                    setter(new)
        except Exception:
            pass

    if isinstance(w, (QLineEdit, QTextEdit, QPlainTextEdit)):
        try:
            old = w.placeholderText()
            if old:
                new = _translate(old, lang)
                if new != old:
                    w.setPlaceholderText(new)
        except Exception:
            pass

    if isinstance(w, QTextEdit):
        pair = w.property("_i18n_pair")
        if isinstance(pair, tuple) and len(pair) == 2:
            try:
                desired = pair[1] if lang == "en" else pair[0]
                if w.toPlainText() != desired:
                    w.setPlainText(desired)
            except RuntimeError:
                pass

    if isinstance(w, QComboBox):
        w.blockSignals(True)
        for i in range(w.count()):
            old = w.itemText(i)
            new = _translate(old, lang)
            if new != old:
                w.setItemText(i, new)
        w.blockSignals(False)
    elif isinstance(w, QListWidget):
        w.blockSignals(True)
        for i in range(w.count()):
            item = w.item(i)
            old = item.text()
            new = _translate(old, lang)
            if new != old:
                item.setText(new)
        w.blockSignals(False)
    elif isinstance(w, QTabWidget):
        for i in range(w.count()):
            old = w.tabText(i)
            new = _translate(old, lang)
            if new != old:
                w.setTabText(i, new)


# ---------------------------------------------------------------------------
# Diccionario ES → EN y reglas inversas
# ---------------------------------------------------------------------------
ES_EN: dict[str, str] = {
    # Navegación / shell
    "Dashboard": "Dashboard",
    "Estudio acústico": "Acoustic studio",
    "Analizador acústico": "Acoustic analyzer",
    "Biblioteca": "Library",
    "Biblioteca Videos": "Video library",
    "Biblioteca de Videos": "Video Library",
    "Laboratorio": "Laboratory",
    "Mezcla ambiental": "Ambient mix",
    "Investigación": "Research",
    "Patentes": "Patents",
    "Fuentes": "Sources",
    "Simulador experimental": "Experimental simulator",
    "Seguridad auditiva": "Hearing safety",
    "Ajustes generales": "General settings",
    "Configuración de gráficos": "Graphics settings",
    "Acerca de": "About",
    "Ayuda": "Help",
    "Exportar": "Export",
    "Nuevo perfil": "New profile",
    "Modo descanso / temporizador": "Sleep mode / timer",
    "Dispositivos de audio": "Audio devices",
    "Aceptar": "OK",
    "Cancelar": "Cancel",
    "Aplicar": "Apply",
    "Cerrar": "Close",
    "Refrescar": "Refresh",
    "Reiniciar programa": "Restart application",
    "Ajustes": "Settings",
    "Dispositivos": "Devices",
    "Seguridad": "Safety",
    "Descanso": "Sleep",
    "Gráficos": "Graphics",
    "Opciones": "Options",
    "Abrir menú de opciones": "Open options menu",
    "Ajustes, dispositivos, seguridad, descanso, gráficos, ayuda y acerca de": (
        "Settings, devices, safety, sleep, graphics, help and about"
    ),
    "Acoustic Shield Pro V3": "Acoustic Shield Pro V3",
    "Acoustic Shield Professional V3": "Acoustic Shield Professional V3",
    "Renderer gráfico activo": "Active graphics renderer",
    "▶ Reproducir": "▶ Play",
    "▶ Reanudar": "▶ Resume",
    "❚❚ Pausar": "❚❚ Pause",
    "■ Detener": "■ Stop",
    "⛔ EMERGENCIA": "⛔ EMERGENCY",
    "Reproducir o pausar": "Play or pause",
    "Detener": "Stop",
    "Fuente: —": "Source: —",
    "Sesión 00:00": "Session 00:00",
    "Nivel": "Level",
    "Volumen": "Volume",
    "Modo de visualización": "Visualization mode",
    "Básico": "Basic",
    "Profesional": "Professional",
    "Inmersivo": "Immersive",
    "Idioma": "Language",
    "Idioma:": "Language:",
    "Modo de visualización:": "Visualization mode:",
    "Básico (30 fps)": "Basic (30 fps)",
    "Profesional (60 fps)": "Professional (60 fps)",
    "Inmersivo (60 fps)": "Immersive (60 fps)",
    "Animaciones normales": "Normal animations",
    "Reducir animaciones": "Reduce animations",
    "Animaciones": "Animations",
    "Español": "Spanish",
    "English": "English",
    "Tema": "Theme",
    "Tema:": "Theme:",
    "Oscuro": "Dark",
    "Claro": "Light",
    "Alto contraste": "High contrast",
    "Tamaño de fuente:": "Font size:",
    "Tamaño de fuente": "Font size",
    "Nivel máximo": "Maximum level",
    "Nivel máximo permitido (siempre dentro de las guardas de seguridad):": (
        "Maximum allowed level (always within safety guards):"
    ),
    "El motor de seguridad auditiva no se puede desactivar desde la interfaz.": (
        "The hearing safety engine cannot be disabled from the interface."
    ),
    "Ir a Dashboard": "Go to Dashboard",
    "Ir a Estudio acústico": "Go to Acoustic studio",
    "Ir a Analizador acústico": "Go to Acoustic analyzer",
    "Ir a Biblioteca": "Go to Library",
    "Ir a Biblioteca Videos": "Go to Video library",
    "Ir a Laboratorio": "Go to Laboratory",
    "Ir a Mezcla ambiental": "Go to Ambient mix",
    "Ir a Investigación": "Go to Research",
    "Ir a Patentes": "Go to Patents",
    "Ir a Fuentes": "Go to Sources",
    "Ir a Simulador experimental": "Go to Experimental simulator",
    "Ir a Seguridad auditiva": "Go to Hearing safety",
    "Audio": "Audio",
    "Consentimiento de micrófono": "Microphone consent",
    "El modo adaptativo abre el micrófono para medir el ambiente.\n¿Autorizas el acceso al micrófono?": (
        "Adaptive mode opens the microphone to measure the environment.\n"
        "Do you authorize microphone access?"
    ),
    "No se pudo iniciar la reproducción:\n{exc}": "Could not start playback:\n{exc}",
    "Informe AcousticShield V3": "AcousticShield V3 report",
    "Mezclador acústico": "Acoustic mixer",
    "Archivo (salida final tras DSP)": "File (final output after DSP)",
    "Generador": "Generator",
    "Lienzo de visualización": "Visualization canvas",
    # Estudio
    "Pestañas del Estudio": "Studio tabs",
    "Modo de ruido": "Noise mode",
    "Ruido blanco": "White noise",
    "Ruido rosa": "Pink noise",
    "Ruido marrón": "Brown noise",
    "Ruido azul": "Blue noise",
    "Ruido gris": "Grey noise",
    "Banda limitada": "Band-limited noise",
    "Tono puro": "Pure tone",
    "Ambiente relajante": "Relaxing ambience",
    "Frecuencia del tono": "Tone frequency",
    "Forma de onda": "Waveform",
    "Tono:": "Tone:",
    "Tono": "Tone",
    "Reproducir generador": "Play generator",
    "■ Detener sonido": "■ Stop sound",
    "Detener sonido": "Stop sound",
    "Generadores": "Generators",
    "Mezclador multicanal (camino real de reproducción)": (
        "Multichannel mixer (real playback path)"
    ),
    "Mezclador": "Mixer",
    "Reproducir mezcla": "Play mix",
    "EQ interactivo": "Interactive EQ",
    "Filtros (cadena DSP real)": "Filters (real DSP chain)",
    "Tipo de filtro": "Filter type",
    "Ninguno": "None",
    "Paso bajo": "Low-pass",
    "Paso alto": "High-pass",
    "Paso banda": "Band-pass",
    "Frecuencia del filtro": "Filter frequency",
    "Aplicar filtro": "Apply filter",
    "EQ / Filtros": "EQ / Filters",
    "Texto a voz": "Text to speech",
    "Texto para sintetizar…": "Text to synthesize…",
    "Sintetizar WAV…": "Synthesize WAV…",
    "TTS": "TTS",
    "Archivos": "Files",
    "Sin archivo seleccionado": "No file selected",
    "Reproducir archivo de audio…": "Play audio file…",
    "Exportar WAV…": "Export WAV…",
    "Importar / Exportar": "Import / Export",
    "Reproducir archivo de audio": "Play audio file",
    "Exportar mezcla": "Export mix",
    "WAV de voz": "Speech WAV",
    "Audio (*.wav *.mp3 *.flac *.ogg);;Todos (*)": "Audio (*.wav *.mp3 *.flac *.ogg);;All (*)",
    "WAV (*.wav);;MP3 (*.mp3)": "WAV (*.wav);;MP3 (*.mp3)",
    "WAV (*.wav)": "WAV (*.wav)",
    "Exportado: ": "Exported: ",
    "Error al exportar: ": "Export error: ",
    "Fader ": "Fader ",
    "Lluvia": "Rain",
    "Océano": "Ocean",
    "Viento": "Wind",
    "Bosque": "Forest",
    "Respaldo": "Backup",
    # Analizador
    "Visualización activa": "Active visualization",
    "Pantalla completa": "Full screen",
    "Alternar pantalla completa": "Toggle full screen",
    "Reset cámara": "Reset camera",
    "Fuente: Salida digital final": "Source: Final digital output",
    "Osciloscopio": "Oscilloscope",
    "Espectrograma 2D": "2D spectrogram",
    "Waterfall 3D": "3D waterfall",
    "Medidores": "Meters",
    "FFT": "FFT",
    # Biblioteca
    "Buscar sonido o perfil…": "Search sound or profile…",
    "Buscar en la biblioteca": "Search the library",
    "Añadir archivo…": "Add file…",
    "Elementos de la biblioteca": "Library items",
    "Reproducir": "Play",
    "Favorito": "Favorite",
    "Analizar": "Analyze",
    "Sin declarar": "Not specified",
    "Elemento no disponible.": "Item unavailable.",
    " · metadata no disponible": " · metadata unavailable",
    "Perfil: sin licencia de sonido.": "Profile: no sound license.",
    "Añadir a la biblioteca": "Add to library",
    "Añadir archivo": "Add file",
    "No se pudo añadir el archivo a la biblioteca.": "Could not add the file to the library.",
    "Licencia: ": "License: ",
    "Editar metadatos…": "Edit metadata…",
    "Guardar": "Save",
    "Exportar biblioteca…": "Export library…",
    "Importar biblioteca…": "Import library…",
    "Metadatos del sonido": "Sound metadata",
    "Nombre del sonido": "Sound name",
    "Descripción del sonido": "Sound description",
    "Etiquetas del sonido": "Sound tags",
    "Categoría del sonido": "Sound category",
    "Fuente del sonido": "Sound source",
    "Duración del sonido": "Sound duration",
    "URL de licencia": "License URL",
    "Vista previa": "Preview",
    "Ruta del archivo": "File path",
    "Hash del archivo": "File hash",
    "Configuración de seguridad": "Safety settings",
    "Nivel máximo seguro": "Max safe level",
    "Límite de sesión (min)": "Session limit (min)",
    "Salto de volumen": "Volume jump",
    "Aplicar configuración": "Apply settings",
    "Seguridad aplicada": "Safety applied",
    "No se puede reconfigurar con sesión activa": "Cannot reconfigure with active session",
    "Seguridad no se puede desactivar": "Safety cannot be disabled",
    "Perfil · ": "Profile · ",
    "Reproducir ": "Play ",
    # Biblioteca de videos
    "URL de YouTube…": "YouTube URL…",
    "URL de video": "Video URL",
    "Descargar": "Download",
    "Videos descargados": "Downloaded videos",
    "Pausar": "Pause",
    "Parar": "Stop",
    "Eliminar": "Delete",
    "Abrir carpeta": "Open folder",
    "yt-dlp no instalado. Ejecuta: pip install yt-dlp": (
        "yt-dlp is not installed. Run: pip install yt-dlp"
    ),
    "Introduce una URL.": "Enter a URL.",
    "Descargando… 0%": "Downloading… 0%",
    "Descargado: ": "Downloaded: ",
    "Error: ": "Error: ",
    "Detenido": "Stopped",
    "En pausa…": "Paused…",
    "Selecciona un video de la lista.": "Select a video from the list.",
    "El archivo no existe: ": "The file does not exist: ",
    "Abriendo reproductor…": "Opening player…",
    "Convirtiendo formato… 0%": "Converting format… 0%",
    "Conversión completada": "Conversion complete",
    "Error al reproducir: backend de multimedia no disponible o archivo no compatible.": (
        "Playback error: multimedia backend unavailable or unsupported file."
    ),
    "Reproduciendo…": "Playing…",
    # Laboratorio
    "Experimento A/B": "A/B experiment",
    "Sin sesión activa. Inicia una para registrar ensayos.": (
        "No active session. Start one to record trials."
    ),
    "Iniciar sesión A/B": "Start A/B session",
    "Exportar informe…": "Export report…",
    "Análisis y efectos propios": "Own analysis and effects",
    "Tono 440": "440 tone",
    "Probar y analizar": "Test and analyze",
    "Resultado del análisis propio": "Own analysis result",
    "Estadísticas (datos reales de tus sesiones)": "Statistics (real data from your sessions)",
    "Estadísticas del laboratorio": "Laboratory statistics",
    "Exportar informe": "Export report",
    "Alta": "High",
    "Baja": "Low",
    "Ninguna": "None",
    "Banda 300–3000": "Band 300–3000",
    "Corte > 8 kHz": "Cut > 8 kHz",
    "JSON (*.json);;CSV (*.csv)": "JSON (*.json);;CSV (*.csv)",
    # Dashboard
    "Frecuencia pico": "Peak frequency",
    "Pico espectral": "Spectral peak",
    "Factor de cresta": "Crest factor",
    "Latencia análisis": "Analysis latency",
    "Fuente": "Source",
    "Estado": "State",
    "Fuente del Dashboard": "Dashboard source",
    "Restablecer cámara del Dashboard": "Reset Dashboard camera",
    "Alternar pantalla completa del Dashboard": "Toggle Dashboard full screen",
    "Sin señal: pulsa Reproducir para analizar la salida": (
        "No signal: press Play to analyze the output"
    ),
    "Estado de señal del Dashboard": "Dashboard signal state",
    "Página del Dashboard": "Dashboard page",
    "Páginas del Dashboard": "Dashboard pages",
    "Página anterior del Dashboard": "Previous Dashboard page",
    "Página siguiente del Dashboard": "Next Dashboard page",
    "Ciudad FFT 3D · altura = dBFS real por bin": "3D FFT city · height = real dBFS per bin",
    "Partículas · forma de onda y picos reales": "Particles · real waveform and peaks",
    "Osciloscopio en cinta · PCM de salida": "Ribbon oscilloscope · output PCM",
    "Waterfall 3D · historia tiempo × frecuencia de la salida": (
        "3D waterfall · output time × frequency history"
    ),
    "Historia espectral 3D · bandas de energía que fluyen con el sonido": (
        "3D spectral history · energy bands flowing with sound"
    ),
    "Espectro en barras · dBFS real": "Bar spectrum · real dBFS",
    "Forma de onda · PCM de salida": "Waveform · output PCM",
    "Medido en la salida final": "Measured at final output",
    "Clipping": "Clipping",
    "Correcta": "OK",
    "Dashboard ": "Dashboard ",
    "Dato ": "Data point ",
    # Patentes
    "Documentos de patentes disponibles en docs/patents. Selecciona un archivo para visualizarlo.": (
        "Patent documents available in docs/patents. Select a file to view it."
    ),
    "Documentos de patentes": "Patent documents",
    "Abrir externo": "Open externally",
    "Actualizar": "Refresh",
    "No hay documentos en docs/patents.": "No documents in docs/patents.",
    "Sin documentos.": "No documents.",
    "La vista integrada de PDF no está disponible en este sistema. Usa «Abrir externo».": (
        "The built-in PDF viewer is not available on this system. "
        'Use "Open externally".'
    ),
    "El PDF no contiene páginas legibles.": "The PDF has no readable pages.",
    # Investigación / fuentes / simulador / seguridad
    "Investigación y límites": "Research and limits",
    "¿Qué es y qué no es?": "What it is and what it is not",
    "Documento descriptivo": "Descriptive document",
    "Abrir documentación": "Open documentation",
    "Documentación": "Documentation",
    "Documentos (*.md *.txt *.py)": "Documents (*.md *.txt *.py)",
    "No existe docs/informacion.": "docs/informacion does not exist.",
    "No hay archivos disponibles.": "No files available.",
    "Fuentes y documentos": "Sources and documents",
    "Biblioteca de documentos": "Document library",
    "Escanear documentos": "Scan documents",
    "Abrir seleccionado": "Open selected",
    "Notas, citas y enlaces de la fuente seleccionada…": (
        "Notes, citations and links for the selected source…"
    ),
    "Guardar nota": "Save note",
    "Transcripción de la fuente:": "Source transcription:",
    "Transcripción literal o resumen de la fuente seleccionada…": (
        "Verbatim transcription or summary of the selected source…"
    ),
    "Guardar transcripción": "Save transcription",
    "Nota": "Note",
    "Nota guardada localmente.": "Note saved locally.",
    "Selecciona una fuente primero.": "Select a source first.",
    "No hay acceso a la base de datos local.": "No access to the local database.",
    "Transcripción": "Transcription",
    "Transcripción guardada localmente.": "Transcription saved locally.",
    "Abrir": "Open",
    "No existe: ": "Does not exist: ",
    "Modo de simulación": "Simulation mode",
    "Intensidad": "Intensity",
    "Sin simulación activa.": "No active simulation.",
    "Simular": "Simulate",
    "Simulación detenida.": "Simulation stopped.",
    "Esta simulación no produce audio y no representa una capacidad real. Solo ilustra variables conceptuales. No se utiliza para complacer a otra persona.": (
        "This simulation produces no audio and does not represent a real capability. "
        "It only illustrates conceptual variables. It is not used to please another person."
    ),
    "Guía de seguridad": "Safety guide",
    "Pautas": "Guidelines",
    "Temporizador de seguridad": "Safety timer",
    "Sesión (min)": "Session (min)",
    "Descanso (min)": "Break (min)",
    "Iniciar": "Start",
    "Listo": "Ready",
    "Sesión de seguridad en curso": "Safety session in progress",
    "Sesión iniciada": "Session started",
    "Sesión de seguridad detenida": "Safety session stopped",
    "Sesión detenida": "Session stopped",
    "Sesión finalizada": "Session finished",
    "Recordatorio de descanso": "Break reminder",
    "Descanso: quedan ": "Break: ",
    "Restante ": "Remaining ",
    " min": " min left",  # solo se usa tras "Break: quedan" por longitud
    # Mezcla ambiental
    "Capas": "Layers",
    "Intensidad de ": "Intensity of ",
    "Sueño": "Sleep",
    "Foco": "Focus",
    "Concentración": "Concentration",
    "Ronquera/estrés": "Hoarseness/stress",
    "Timer (min)": "Timer (min)",
    "Iniciar sesión": "Start session",
    "Límite de nivel": "Level limit",
    "(0–1, 0 = sin límite)": "(0–1, 0 = no limit)",
    "Notificaciones": "Notifications",
    "Siempre bajo": "Always low",
    "Comodidad: —": "Comfort: —",
    "Comodidad: alta — reduce el nivel o activa «Siempre bajo»": (
        "Comfort: high — lower the level or enable “Always low”"
    ),
    "Comodidad: baja": "Comfort: low",
    "Comodidad: normal": "Comfort: normal",
    "Historial local": "Local history",
    "Vaciar historial": "Clear history",
    "Exportar CSV…": "Export CSV…",
    "Sesión en curso": "Session in progress",
    "Pausado": "Paused",
    "Reanudando": "Resuming",
    "Descanso recomendado": "Break recommended",
    "Momento de descanso": "Time for a break",
    "La sesión termina pronto": "Session ending soon",
    "Descanso activo": "Break active",
    "Exportar historial": "Export history",
    "Historial exportado: ": "History exported: ",
    "Preset: ": "Preset: ",
    # Diálogos
    "Consultando dispositivos…": "Querying devices…",
    "No se encontró ningún dispositivo de audio. La aplicación sigue funcionando en modo sin salida.": (
        "No audio device was found. The application keeps running in no-output mode."
    ),
    "Salida (": "Output (",
    "Entrada (": "Input (",
    "No se pudieron consultar los dispositivos: ": "Could not query devices: ",
    "Estado del motor de seguridad (salida digital, en dBFS — nunca dB SPL):": (
        "Safety engine status (digital output, in dBFS — never dB SPL):"
    ),
    "· En marcha: ": "· Running: ",
    "· Emergencia: ": "· Emergency: ",
    "· Nivel actual: ": "· Current level: ",
    "· RMS reciente: ": "· Recent RMS: ",
    "· Clipping: ": "· Clipping: ",
    "· Sesión: ": "· Session: ",
    "Limitador de pico a 0.95, guardas de frecuencia 20 Hz–20 kHz,": (
        "Peak limiter at 0.95, frequency guards 20 Hz–20 kHz,"
    ),
    "arranque/parada suaves y parada de emergencia siempre visible.": (
        "soft start/stop and always-visible emergency stop."
    ),
    "Herramienta experimental de generación/análisis/enmascaramiento.": (
        "Experimental generation/analysis/masking tool."
    ),
    "Sin validación audiológica ni afirmaciones médicas.": (
        "No audiological validation or medical claims."
    ),
    "La salida digital no equivale al sonido medido en el ambiente.": (
        "Digital output is not equivalent to sound measured in the environment."
    ),
    "Duración de la sesión (minutos):": "Session duration (minutes):",
    "Duración en minutos": "Duration in minutes",
    "Al terminar, el nivel bajará progresivamente hasta detenerse.": (
        "When it ends, the level will gradually decrease until it stops."
    ),
    "Iniciar descanso": "Start sleep timer",
    "Nombre del perfil": "Profile name",
    "Descripción (opcional)": "Description (optional)",
    "Descripción del perfil": "Profile description",
    "Guardar perfil": "Save profile",
    "WAV (mezcla actual)": "WAV (current mix)",
    "MP3 (mezcla actual, requiere ffmpeg)": "MP3 (current mix, requires ffmpeg)",
    "Informe JSON": "JSON report",
    "Informe CSV": "CSV report",
    "Informe HTML": "HTML report",
    "Informe PDF": "PDF report",
    "Descanso cada (min, 0 = no):": "Break every (min, 0 = none):",
    "Intervalo de descanso en minutos": "Rest interval in minutes",
    "Formato de exportación": "Export format",
    "Elegir destino…": "Choose destination…",
    "Todos (*)": "All (*)",
    "Fuente de análisis por defecto: salida digital final (tras DSP/EQ/volumen/limitador/seguridad).": (
        "Default analysis source: final digital output (after DSP/EQ/volume/limiter/safety)."
    ),
    "Tamaño FFT": "FFT size",
    "Tamaño de FFT:": "FFT size:",
    "Suavizado espectral": "Spectral smoothing",
    "Suavizado espectral:": "Spectral smoothing:",
    "Paleta: degradado V3 cian→azul→violeta por intensidad.": (
        "Palette: V3 gradient cyan→blue→violet by intensity."
    ),
    "· Todo gráfico se alimenta de la salida digital final que va al dispositivo.\n"
    "· Cambia de sección sin interrumpir la reproducción; la barra inferior manda.\n"
    "· En el Analizador hay UNA visualización activa a la vez.\n"
    "· La parada de emergencia (roja) detiene todo al instante.\n"
    "· Sin micrófono ni GPU la app funciona igual (fallback QPainter).\n"
    "· Primera vez: elige Mezcla ambiental, baja el nivel y prueba 25 min con descansos.\n"
    "· La app es 100 % local; la descarga de YouTube necesita internet cuando la uses.\n"
    "· Esto es una herramienta experimental: sin validación audiológica.": (
        "· Every chart is fed by the final digital output going to the device.\n"
        "· Switch sections without interrupting playback; the bottom bar is in charge.\n"
        "· In the Analyzer only ONE visualization is active at a time.\n"
        "· The emergency stop (red) stops everything instantly.\n"
        "· Without a microphone or GPU the app works the same (QPainter fallback).\n"
        "· First time: choose Ambient mix, lower the level and try 25 min with breaks.\n"
        "· The app is 100% local; downloading from YouTube needs internet when you use it.\n"
        "· This is an experimental tool: no audiological validation."
    ),
    "Acoustic Shield Professional V3 (alpha)\n"
    "100 % local y sin conexión. Diseño e interfaz nuevos.\n"
    "Motor OpenGL único con fallback QPainter.": (
        "Acoustic Shield Professional V3 (alpha)\n"
        "100% local and offline. New design and interface.\n"
        "Single OpenGL engine with QPainter fallback."
    ),
    # Textos largos de investigación y seguridad
    "Las páginas de investigación son orientativas. No sustituyen una valoración médica, acústica o de seguridad. Si hay molestias auditivas, consulta a un profesional.": (
        "The research pages are for guidance only. They do not replace medical, acoustic or "
        "safety assessment. If you have hearing discomfort, consult a professional."
    ),
    "Documento descriptivo\n\n"
    "V2K (voice-to-skull)\n"
    "Afirmación: se describe como un mecanismo que transmitiría voz o mensajes al cerebro "
    "sin altavoz. La recopilación disponible es informativa y no es una fuente científica "
    "primaria. No existe evidencia independiente que demuestre transmisión remota de voz "
    "ni lectura de pensamientos; las afirmaciones de control o daño no están verificadas "
    "aquí. Este software no detecta ni bloquea emisiones.\n\n"
    "RNM (remote neural monitoring)\n"
    "El término se usa para describir monitoreo o control neural remoto. Existe literatura "
    "científica sobre neuroimagenación, neuroseguridad y sensores, pero no se ha establecido "
    "un sistema comercial que lea pensamientos a distancia. Las expresiones de tortura o "
    "control proceden de relatos de personas afectadas, no de un diagnóstico médico.\n\n"
    "Frey / efecto auditivo de microondas\n"
    "Phenómeno documentado en condiciones de laboratorio: energía RF pulsada o modulada "
    "puede producir sonidos transitorios (clic o tono) por expansión termoelástica. No "
    "equivale a voz comprensible ni a control mental; depende de modulación, duty cycle, "
    "frecuencia y potencia. La weaponización práctica y segura no está establecida.\n\n"
    "El proyecto genera enmascaramiento y estímulos acústicos para uso personal. No detecta "
    "ondas subauditivas ni RF, no identifica a una persona y no bloquea emisiones. No existe "
    "evidencia científica de control de la percepción de otra persona con este software. "
    "Los experimentos son simulaciones y análisis de audio propio.": (
        "Descriptive document\n\n"
        "V2K (voice-to-skull)\n"
        "Claim: it is described as a mechanism that would transmit voice or messages to the "
        "brain without a speaker. The available collection is informational and is not a "
        "primary scientific source. There is no independent evidence demonstrating remote "
        "voice transmission or mind reading; claims of control or harm are not verified "
        "here. This software does not detect or block emissions.\n\n"
        "RNM (remote neural monitoring)\n"
        "The term is used to describe remote neural monitoring or control. There is scientific "
        "literature on neuroimaging, neurosecurity and sensors, but no commercial system has "
        "been established that reads thoughts at a distance. Expressions of torture or "
        "control come from accounts of affected people, not from a medical diagnosis.\n\n"
        "Frey / microwave auditory effect\n"
        "Phenomenon documented under laboratory conditions: pulsed or modulated RF energy "
        "can produce transient sounds (click or tone) through thermoelastic expansion. It "
        "does not equal intelligible voice or mind control; it depends on modulation, duty "
        "cycle, frequency and power. Practical and safe weaponization is not established.\n\n"
        "The project generates masking and acoustic stimuli for personal use. It does not "
        "detect subaudible waves or RF, does not identify a person and does not block "
        "emissions. There is no scientific evidence of controlling another person's "
        "perception with this software. The experiments are simulations and analysis of your "
        "own audio."
    ),
    "Guía de seguridad\n\n"
    "1. Empieza con niveles bajos y aumenta poco a poco.\n"
    "2. Limita la duración y haz descansos regulares.\n"
    "3. No uses auriculares en entornos donde necesites atención a tu entorno.\n"
    "4. Para audición nocturna, usa volumen bajo y evita dormir con estímulos fuerte.\n"
    "5. Si hay dolor, zumbido persistente o cambios en la audición, suspende el uso "
    "y consulta a un profesional sanitario.\n"
    "6. Los niveles mostrados son aproximaciones (dBFS), no niveles de presión "
    "sonora medidos en tu espacio.\n"
    "7. No uses este proyecto para intimidar, vigilancia o interrupción de terceros.": (
        "Safety guide\n\n"
        "1. Start at low levels and increase gradually.\n"
        "2. Limit duration and take regular breaks.\n"
        "3. Do not use headphones in environments where you need awareness of your surroundings.\n"
        "4. For nighttime listening, use low volume and avoid sleeping with loud stimuli.\n"
        "5. If you experience pain, persistent ringing or hearing changes, stop using it "
        "and consult a healthcare professional.\n"
        "6. The levels shown are approximations (dBFS), not sound pressure levels "
        "measured in your space.\n"
        "7. Do not use this project to intimidate, surveil or disrupt third parties."
    ),
    # Visualizador del Estudio y fallback
    "Espectro inmersivo": "Immersive spectrum",
    "Espectro inmersivo del Estudio acústico": "Immersive spectrum of the acoustic studio",
    "Gráfico en vivo con espectro FFT, forma de onda y pico dominante": (
        "Live chart with FFT spectrum, waveform and dominant peak"
    ),
    "Peak dominante": "Dominant peak",
    "FFT de 128 bandas · datos reales de la salida digital": (
        "128-band FFT · real data from the digital output"
    ),
    "EN VIVO": "LIVE",
    "SIN SEÑAL": "NO SIGNAL",
    "Sin señal": "No signal",
    "Inicia el generador para ver el espectro en vivo": (
        "Start the generator to see the live spectrum"
    ),
    "Pico —   ·   RMS —": "Peak —   ·   RMS —",
    "Pico ": "Peak ",
    "20 Hz": "20 Hz",
    "20 kHz": "20 kHz",
    "SIN SEÑAL ": "NO SIGNAL ",
    "Espectro FFT · dBFS (salida digital final)": "FFT spectrum · dBFS (final digital output)",
    "Osciloscopio · PCM salida final": "Oscilloscope · final output PCM",
    "Espectrograma 2D · tiempo × frecuencia": "2D spectrogram · time × frequency",
    "Waterfall 3D · altura = energía espectral": "3D waterfall · height = spectral energy",
    "frecuencia →": "frequency →",
    "tiempo": "time",
    "EQ interactivo · respuesta real del DSP": "Interactive EQ · real DSP response",
    "Medidores · salida digital final (dBFS)": "Meters · final digital output (dBFS)",
    "Sin clipping": "No clipping",
    "Sin señal — reproduce audio para analizar la salida final": (
        "No signal — play audio to analyze the final output"
    ),
    "Ciudad FFT 3D · altura = dBFS (salida final)": "3D FFT city · height = dBFS (final output)",
    "Partículas · onda + picos (salida final)": "Particles · wave + peaks (final output)",
    "Osciloscopio en cinta · salida final": "Ribbon oscilloscope · final output",
    "Fuente: ": "Source: ",
    "Sesión ": "Session ",
    "Sesión: ": "Session: ",
    # Capacidades gráficas / badge de renderer
    "forzado por configuración/entorno": "forced by configuration/environment",
    "no se pudo crear el contexto OpenGL": "could not create the OpenGL context",
    "error de probe: ": "probe error: ",
    "contexto OpenGL ": "OpenGL context ",
    "Fallback QPainter (forzado por configuración/entorno)": (
        "QPainter fallback (forced by configuration/environment)"
    ),
    "Fallback QPainter (no se pudo crear el contexto OpenGL)": (
        "QPainter fallback (could not create the OpenGL context)"
    ),
}

# Prefijos ordenados de más largo a más corto (ES→EN).
ES_PREFIXES: list[tuple[str, str]] = [
    ("Fallback QPainter (", "QPainter fallback ("),
    ("Dato ", "Data point "),
    ("· En marcha: ", "· Running: "),
    ("· Emergencia: ", "· Emergency: "),
    ("· Nivel actual: ", "· Current level: "),
    ("· RMS reciente: ", "· Recent RMS: "),
    ("· Clipping: ", "· Clipping: "),
    ("· Sesión: ", "· Session: "),
    ("Salida (", "Output ("),
    ("Entrada (", "Input ("),
    ("Sesión de seguridad ", "Safety session "),
    ("Sesión de seguridad en curso", "Safety session in progress"),
    ("Sesión de seguridad detenida", "Safety session stopped"),
    ("No se pudo iniciar la reproducción", "Could not start playback"),
    ("No se pudo exportar", "Could not export"),
    ("No se pudo añadir el archivo", "Could not add the file"),
    ("No se pudo reproducir", "Could not play"),
    ("No se pudo consultar", "Could not query"),
    ("No se pudieron consultar", "Could not query"),
    ("No se pudo iniciar la sesión A/B: ", "Could not start A/B session: "),
    ("Historial exportado: ", "History exported: "),
    ("Informe exportado: ", "Report exported: "),
    ("Error al exportar: ", "Export error: "),
    ("Error al reproducir: ", "Playback error: "),
    ("Error en el análisis: ", "Analysis error: "),
    ("No se pudo exportar (", "Could not export ("),
    ("No se pudo exportar:\n", "Could not export:\n"),
    ("Sesión activa: ", "Active session: "),
    ("Sesión en curso", "Session in progress"),
    ("Sesión finalizada", "Session finished"),
    ("Sesión iniciada", "Session started"),
    ("Sesión detenida", "Session stopped"),
    ("Sesión ", "Session "),
    ("Sesión: ", "Session: "),
    ("Descanso: quedan ", "Break: "),
    ("Descanso: ", "Break: "),
    ("Restante ", "Remaining "),
    ("Fuente: ", "Source: "),
    ("Tono · ", "Tone · "),
    ("Generador · ", "Generator · "),
    ("Archivo · ", "File · "),
    ("Perfil · ", "Profile · "),
    ("Perfil: ", "Profile: "),
    ("Licencia: ", "License: "),
    ("Exportado: ", "Exported: "),
    ("Exportar: ", "Export: "),
    ("Descargado: ", "Downloaded: "),
    ("Descargando… ", "Downloading… "),
    ("Convirtiendo… ", "Converting… "),
    ("Error: ", "Error: "),
    ("Abrir carpeta", "Open folder"),
    ("Intensidad de ", "Intensity of "),
    ("Comodidad: ", "Comfort: "),
    ("Preset: ", "Preset: "),
    ("Simulación ", "Simulation "),
    ("Nota guardada localmente.", "Note saved locally."),
    ("Transcripción guardada localmente.", "Transcription saved locally."),
    ("Abrir documentación", "Open documentation"),
    ("Detener sonido", "Stop sound"),
    ("Reproducir generador", "Play generator"),
    ("Exportar WAV…", "Export WAV…"),
    ("Sintetizar WAV…", "Synthesize WAV…"),
    ("No existe el archivo: ", "The file does not exist: "),
    ("No existe: ", "Does not exist: "),
    ("Elemento no disponible.", "Item unavailable."),
    ("Perfil · ", "Profile · "),
    ("Perfil: sin licencia de sonido.", "Profile: no sound license."),
    ("Pico dominante ", "Dominant peak "),
    ("Pico ", "Peak "),
    ("Fader ", "Fader "),
    ("Audio", "Audio"),
    ("Historial y analítica", "History and analytics"),
    ("Exportar historial JSON", "Export history JSON"),
    ("Exportar historial CSV", "Export history CSV"),
    ("Historial exportado (JSON).", "History exported (JSON)."),
    ("Historial exportado (CSV).", "History exported (CSV)."),
    ("No hay gestor de historial disponible.", "No history manager available."),
]

# Reglas regex ES→EN para textos dinámicos.
ES_REGEX: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^Descargando… (\d+)%$"), r"Downloading… \1%"),
    (re.compile(r"^Convirtiendo… (\d+)%$"), r"Converting… \1%"),
    (re.compile(r"^Descanso: quedan (\d+) min$"), r"Break: \1 min left"),
    (
        re.compile(
            r"^Simulación (.+) con intensidad (\d+)/100\. No se ha generado sonido ni se ha emitido nada\.$"
        ),
        r"Simulation \1 at intensity \2/100. No sound has been generated or emitted.",
    ),
    (
        re.compile(
            r"^Archivo no disponible; usando generador de respaldo «(.+)» \((.+)\)\. Detalle: (.+)$",
            re.DOTALL,
        ),
        r'File unavailable; using backup generator "\1" (\2). Detail: \3',
    ),
    (
        re.compile(r"^(.+) no tiene archivo local ni generador de respaldo\.$", re.DOTALL),
        r"\1 has no local file or backup generator.",
    ),
    (
        re.compile(
            r"^No existe el archivo: (.+?)\nArchivo no disponible; usando generador de respaldo «(.+)» \((.+)\)\. Detalle: (.+)$",
            re.DOTALL,
        ),
        r'File does not exist: \1\nFile unavailable; using backup generator "\2" (\3). Detail: \4',
    ),
    (
        re.compile(r"^Sesión (\d{2}:\d{2})$"),
        r"Session \1",
    ),
    (
        re.compile(r"^Fallback QPainter \(contexto OpenGL (.+) < 3\.3\)$"),
        r"QPainter fallback (OpenGL context \1 < 3.3)",
    ),
    (
        re.compile(r"^Fallback QPainter \(error de probe: (.+)\)$"),
        r"QPainter fallback (probe error: \1)",
    ),
]

# Construcción inversa EN→ES (la primera aparición manda).
EN_ES: dict[str, str] = {}
for _es, _en in ES_EN.items():
    EN_ES.setdefault(_en, _es)
# Correcciones para claves ambiguas / segmentos.
EN_ES.update(
    {
        "Play": "Reproducir",
        "Peak": "Pico",
        "Peak frequency": "Frecuencia pico",
        "Peak spectral": "Pico espectral",
        "Spectral peak": "Pico espectral",
        "Source": "Fuente",
        "State": "Estado",
        "Output (": "Salida (",
        "Input (": "Entrada (",
        "High": "Alta",
        "Low": "Baja",
        "None": "Ninguno",
        "Stop": "Parar",
        "Play ": "Reproducir ",
    }
)

EN_PREFIXES: list[tuple[str, str]] = [
    ("Dominant peak ", "Pico dominante "),
    ("Peak ", "Pico "),
    ("QPainter fallback (", "Fallback QPainter ("),
    ("Data point ", "Dato "),
    ("· Running: ", "· En marcha: "),
    ("· Emergency: ", "· Emergencia: "),
    ("· Current level: ", "· Nivel actual: "),
    ("· Recent RMS: ", "· RMS reciente: "),
    ("· Clipping: ", "· Clipping: "),
    ("· Session: ", "· Sesión: "),
    ("Output (", "Salida ("),
    ("Input (", "Entrada ("),
    ("Safety session ", "Sesión de seguridad "),
    ("Safety session in progress", "Sesión de seguridad en curso"),
    ("Safety session stopped", "Sesión de seguridad detenida"),
    ("Could not start playback", "No se pudo iniciar la reproducción"),
    ("Could not export", "No se pudo exportar"),
    ("Could not add the file", "No se pudo añadir el archivo"),
    ("Could not play", "No se pudo reproducir"),
    ("Could not query", "No se pudieron consultar"),
    ("Could not start A/B session: ", "No se pudo iniciar la sesión A/B: "),
    ("History exported: ", "Historial exportado: "),
    ("Report exported: ", "Informe exportado: "),
    ("Export error: ", "Error al exportar: "),
    ("Playback error: ", "Error al reproducir: "),
    ("Analysis error: ", "Error en el análisis: "),
    ("Active session: ", "Sesión activa: "),
    ("Session in progress", "Sesión en curso"),
    ("Session finished", "Sesión finalizada"),
    ("Session started", "Sesión iniciada"),
    ("Session stopped", "Sesión detenida"),
    ("Session ", "Sesión "),
    ("Session: ", "Sesión: "),
    ("Break: ", "Descanso: "),
    ("Remaining ", "Restante "),
    ("Source: ", "Fuente: "),
    ("Tone · ", "Tono · "),
    ("Generator · ", "Generador · "),
    ("File · ", "Archivo · "),
    ("Profile · ", "Perfil · "),
    ("Profile: ", "Perfil: "),
    ("License: ", "Licencia: "),
    ("Exported: ", "Exportado: "),
    ("Downloaded: ", "Descargado: "),
    ("Downloading… ", "Descargando… "),
    ("Converting… ", "Convirtiendo… "),
    ("Error: ", "Error: "),
    ("Intensity of ", "Intensidad de "),
    ("Comfort: ", "Comodidad: "),
    ("Preset: ", "Preset: "),
    ("Simulation ", "Simulación "),
    ("Open folder", "Abrir carpeta"),
    ("Open documentation", "Abrir documentación"),
    ("Stop sound", "Detener sonido"),
    ("Play generator", "Reproducir generador"),
    ("Export WAV…", "Exportar WAV…"),
    ("Synthesize WAV…", "Sintetizar WAV…"),
    ("The file does not exist: ", "No existe el archivo: "),
    ("Does not exist: ", "No existe: "),
    ("Item unavailable.", "Elemento no disponible."),
    ("Fader ", "Fader "),
    ("Audio", "Audio"),
]

EN_REGEX: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^Downloading… (\d+)%$"), r"Descargando… \1%"),
    (re.compile(r"^Converting… (\d+)%$"), r"Convirtiendo… \1%"),
    (re.compile(r"^Break: (\d+) min left$"), r"Descanso: quedan \1 min"),
    (
        re.compile(
            r"^Simulation (.+) at intensity (\d+)/100\. No sound has been generated or emitted\.$"
        ),
        r"Simulación \1 con intensidad \2/100. No se ha generado sonido ni se ha emitido nada.",
    ),
    (
        re.compile(
            r'^File unavailable; using backup generator "(.+)" \((.+)\)\. Detail: (.+)$',
            re.DOTALL,
        ),
        r"Archivo no disponible; usando generador de respaldo «\1» (\2). Detalle: \3",
    ),
    (
        re.compile(r"^(.+) has no local file or backup generator\.$", re.DOTALL),
        r"\1 no tiene archivo local ni generador de respaldo.",
    ),
    (
        re.compile(
            r'^File does not exist: (.+?)\nFile unavailable; using backup generator "(.+)" \((.+)\)\. Detail: (.+)$',
            re.DOTALL,
        ),
        r"No existe el archivo: \1\nArchivo no disponible; usando generador de respaldo «\2» (\3). Detalle: \4",
    ),
    (re.compile(r"^Session (\d{2}:\d{2})$"), r"Sesión \1"),
    (
        re.compile(r"^QPainter fallback \(OpenGL context (.+) < 3\.3\)$"),
        r"Fallback QPainter (contexto OpenGL \1 < 3.3)",
    ),
    (
        re.compile(r"^QPainter fallback \(probe error: (.+)\)$"),
        r"Fallback QPainter (error de probe: \1)",
    ),
]


def _translate_inner(text: str, to_en: bool) -> str:
    """Traduce una frase sin dividirla por separadores."""
    if not text:
        return text
    exact = ES_EN if to_en else EN_ES
    if text in exact:
        return exact[text]
    regex = ES_REGEX if to_en else EN_REGEX
    for pat, repl in regex:
        new = pat.sub(repl, text)
        if new != text:
            return new
    prefixes = ES_PREFIXES if to_en else EN_PREFIXES
    for src, dst in prefixes:
        if src and text.startswith(src):
            rest = text[len(src) :]
            return dst + (_translate_inner(rest, to_en) if rest else "")
    return text


def _translate(text: str, lang: str | bool) -> str:
    if not text:
        return text
    to_en = lang == "en" if isinstance(lang, str) else bool(lang)
    exact = ES_EN if to_en else EN_ES
    if text in exact:
        return exact[text]
    regex = ES_REGEX if to_en else EN_REGEX
    for pat, repl in regex:
        new = pat.sub(repl, text)
        if new != text:
            return new
    prefixes = ES_PREFIXES if to_en else EN_PREFIXES
    for src, dst in prefixes:
        if src and text.startswith(src):
            rest = text[len(src) :]
            return dst + (_translate(rest, to_en) if rest else "")
    if "\n" in text:
        return "\n".join(_translate(line, to_en) for line in text.split("\n"))
    if " · " in text:
        return " · ".join(_translate(part, to_en) for part in text.split(" · "))
    if " — " in text:
        return " — ".join(_translate(part, to_en) for part in text.split(" — "))
    return text
