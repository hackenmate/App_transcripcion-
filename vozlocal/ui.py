from __future__ import annotations

import os
import shutil
import sys
import tempfile
import traceback
import uuid
from pathlib import Path
from threading import Event

from PySide6.QtCore import Qt, QThread, Signal, QUrl, QSettings, Slot
from PySide6.QtGui import QDesktopServices, QFont, QCloseEvent
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton, QComboBox,
    QPlainTextEdit, QVBoxLayout, QHBoxLayout, QGridLayout, QStackedWidget,
    QFileDialog, QMessageBox, QProgressBar, QSlider, QListWidget, QListWidgetItem,
    QLineEdit, QCheckBox, QScrollArea, QSizePolicy
)

from . import config, __version__
from .engines import SpeechEngine, Cancelled, Transcript
from .exports import Segment, segments_json, segments_from_json, srt_text, write_text
from .history import History, Entry
from .recorder import Recorder

STYLE = """
QWidget { color: #192635; font-family: 'Segoe UI', sans-serif; font-size: 13px; }
QMainWindow, QWidget#shell { background: #f3f5f8; }
QFrame#sidebar { background: #182b3c; border: none; }
QLabel#brand { color: #f5fbff; font-size: 23px; font-weight: 750; }
QLabel#sideCaption { color: #a9bdcb; font-size: 12px; }
QPushButton#nav { color: #d7e5ed; background: transparent; border: none;
  padding: 12px 13px; text-align: left; border-radius: 8px; font-weight: 600; }
QPushButton#nav:hover { background: #264156; }
QPushButton#nav:checked { background: #325567; color: #ffffff; border-left: 3px solid #69cfb9; }
QLabel#title { font-size: 26px; font-weight: 750; color: #132534; }
QLabel#subtitle { color: #536779; font-size: 13px; }
QLabel#section { font-size: 15px; font-weight: 700; color: #233c4c; }
QLabel#muted { color: #526777; font-size: 12px; }
QLabel#status { color: #1a6558; background: #dff3e9; border-radius: 12px; padding: 5px 10px; font-weight: 650; }
QFrame#card { background: #ffffff; border: 1px solid #dce4eb; border-radius: 12px; }
QFrame#drop { background: #f4fbfa; border: 1px dashed #7bb6ad; border-radius: 9px; }
QFrame#drop[hover="true"] { background: #e0f4ed; border: 2px solid #0b8979; }
QPushButton { background: #fff; color: #263a4a; border: 1px solid #cbd6df;
  border-radius: 7px; padding: 8px 13px; font-weight: 600; }
QPushButton:hover { background: #eaf2f4; border-color: #98b5ba; }
QPushButton:disabled { color: #92a2ad; background: #f3f5f7; border-color: #e0e4eb; }
QPushButton#primary { background: #117d70; border: 1px solid #117d70; color: #fff; }
QPushButton#primary:hover { background: #09675d; }
QPushButton#primary:disabled { background: #a5beb8; color: #fff; border-color: #a5beb8; }
QPushButton#danger { color: #ac353d; }
QComboBox, QLineEdit { padding: 7px 9px; background: #fff; border: 1px solid #cbd6df; border-radius: 6px; min-height: 22px; }
QComboBox::drop-down { width: 24px; border: none; }
QPlainTextEdit { padding: 10px; background: #fbfcfd; border: 1px solid #ccd8e0; border-radius: 7px; selection-background-color: #b1e2d5; selection-color: #183b36; font-size: 14px; }
QPlainTextEdit:focus, QLineEdit:focus, QComboBox:focus { border-color: #117d70; }
QListWidget { border: 1px solid #cbd6df; border-radius: 7px; background: #fff; padding: 5px; }
QListWidget::item { padding: 10px 6px; border-bottom: 1px solid #ebeff1; }
QListWidget::item:selected { background: #dff1eb; color: #144d43; border-radius: 4px; }
QProgressBar { background: #dce5e9; border: none; border-radius: 5px; min-height: 8px; max-height: 8px; }
QProgressBar::chunk { background: #117d70; border-radius: 5px; }
QSlider::groove:horizontal { height: 6px; background: #d5e2e6; border-radius: 3px; }
QSlider::handle:horizontal { width: 15px; background: #117d70; margin: -5px 0; border-radius: 7px; }
QScrollArea { border: none; background: transparent; }
"""


def label(text, name=None, wrap=False):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    if name:
        w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def button(title, action, name=None):
    w = QPushButton(title)
    if name:
        w.setObjectName(name)
    w.clicked.connect(action)
    return w


def card(layout_type=QVBoxLayout):
    f = QFrame()
    f.setObjectName("card")
    l = layout_type(f)
    l.setContentsMargins(18, 16, 18, 16)
    l.setSpacing(10)
    return f, l


def field(title, widget):
    f = QWidget()
    l = QVBoxLayout(f)
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(4)
    l.addWidget(label(title, "muted"))
    l.addWidget(widget)
    return f


class DropFrame(QFrame):
    dropped = Signal(str)
    def __init__(self):
        super().__init__()
        self.setObjectName("drop")
        self.setAcceptDrops(True)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and any(u.isLocalFile() for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.dropped.emit(paths[0])
            e.acceptProposedAction()


class Worker(QThread):
    progress = Signal(int, str)
    succeeded = Signal(object)
    failed = Signal(str, str)
    cancelled = Signal()

    def __init__(self, call, parent=None):
        super().__init__(parent)
        self.call = call
        self.cancel_event = Event()

    def run(self):
        try:
            result = self.call(self.progress.emit, self.cancel_event)
            self.succeeded.emit(result)
        except Cancelled:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc) or type(exc).__name__, traceback.format_exc())


class App(QMainWindow):
    def __init__(self):
        super().__init__()
        config.prepare_data()
        self.settings = QSettings("VozLocal", "VozLocal")
        self.history = History(config.DATA_DIR / "historial.sqlite3")
        self.temp = tempfile.TemporaryDirectory(prefix="vozlocal-")
        self.tempdir = Path(self.temp.name)
        self.engine = SpeechEngine()
        self.recorder = Recorder()
        self.worker = None
        self.cancel_requested = False
        self.source: Path | None = None
        self.audio_file: Path | None = None
        self.segments: list[Segment] = []
        self.entry_id = None
        self.current_tts_entry = None
        self.playing_path = None
        self.history_entries = {}
        self.setWindowTitle("VozLocal — Audio y texto sin conexión")
        self.setMinimumSize(950, 660)
        self.resize(1120, 780)
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(.85)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio_output)
        self.player.positionChanged.connect(self.update_play_position)
        self.player.durationChanged.connect(self.update_play_duration)
        self.player.playbackStateChanged.connect(self.update_play_button)
        self.player.errorOccurred.connect(lambda error, msg: self.error("Reproducción", msg))
        self.build()
        self.refresh_models()
        self.refresh_history()
        self.sync_actions()

    def build(self):
        shell = QWidget()
        shell.setObjectName("shell")
        self.setCentralWidget(shell)
        root = QHBoxLayout(shell)
        root.setContentsMargins(0,0,0,0)
        root.setSpacing(0)
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(205)
        rail = QVBoxLayout(side)
        rail.setContentsMargins(17,24,17,18)
        rail.setSpacing(8)
        rail.addWidget(label("VozLocal", "brand"))
        rail.addWidget(label("Audio y texto", "sideCaption"))
        rail.addSpacing(24)
        self.nav = []
        for i, title in enumerate(["Audio a texto", "Texto a audio", "Historial", "Configuración"]):
            b = button(title, lambda checked=False, i=i: self.navigate(i), "nav")
            b.setCheckable(True)
            rail.addWidget(b)
            self.nav.append(b)
        rail.addStretch()
        rail.addWidget(label("Procesamiento local", "sideCaption"))
        rail.addWidget(label(f"Versión {__version__}", "sideCaption"))
        root.addWidget(side)
        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(27,22,27,17)
        body.setSpacing(15)
        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(3)
        self.heading = label("", "title")
        self.subtitle = label("", "subtitle")
        titles.addWidget(self.heading)
        titles.addWidget(self.subtitle)
        header.addLayout(titles, 1)
        self.model_status = label("●  Modo offline", "status")
        header.addWidget(self.model_status, alignment=Qt.AlignmentFlag.AlignTop)
        body.addLayout(header)
        self.stack = QStackedWidget()
        for page in (self.stt_page(), self.tts_page(), self.history_page(), self.config_page()):
            self.stack.addWidget(page)
        body.addWidget(self.stack, 1)
        bottom = QFrame()
        bottom.setObjectName("card")
        f = QVBoxLayout(bottom)
        f.setContentsMargins(13,8,13,10)
        f.setSpacing(6)
        r = QHBoxLayout()
        self.job_status = label("Listo", "muted", True)
        r.addWidget(self.job_status, 1)
        self.cancel_btn = button("Cancelar tarea", self.cancel_job)
        self.cancel_btn.hide()
        r.addWidget(self.cancel_btn)
        f.addLayout(r)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0,100)
        self.progress.setValue(0)
        f.addWidget(self.progress)
        body.addWidget(bottom)
        root.addWidget(content, 1)
        self.navigate(0)

    def navigate(self, index):
        names = [
            ("Audio a texto", "Transcribe archivos de audio o graba desde tu micrófono."),
            ("Texto a audio", "Convierte un texto en una voz generada localmente."),
            ("Historial", "Consulta y recupera tus trabajos guardados en este equipo."),
            ("Configuración", "Administra los modelos y el almacenamiento local."),
        ]
        self.stack.setCurrentIndex(index)
        self.heading.setText(names[index][0])
        self.subtitle.setText(names[index][1])
        for i, b in enumerate(self.nav):
            b.setChecked(i == index)
        if index == 2:
            self.refresh_history()
        if index == 3:
            self.refresh_models()

    def stt_page(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0,0,0,0)
        l.setSpacing(12)
        f, c = card()
        c.addWidget(label("Audio de entrada", "section"))
        drop = DropFrame()
        drop.dropped.connect(self.select_file)
        d = QHBoxLayout(drop)
        d.setContentsMargins(15,12,15,12)
        info = QVBoxLayout()
        self.source_name = label("Arrastra un archivo de audio aquí", None, True)
        self.source_detail = label("MP3, WAV, M4A, FLAC, OGG, MP4", "muted")
        info.addWidget(self.source_name)
        info.addWidget(self.source_detail)
        d.addLayout(info, 1)
        self.choose_btn = button("Examinar archivo", self.choose_audio)
        self.mic_btn = button("Grabar micrófono", self.toggle_record)
        d.addWidget(self.choose_btn)
        d.addWidget(self.mic_btn)
        c.addWidget(drop)
        r = QHBoxLayout()
        self.language = QComboBox()
        for title, key in [("Español", "es"), ("Detección automática", None), ("English", "en"), ("Português", "pt"), ("Français", "fr"), ("Italiano", "it"), ("Deutsch", "de")]:
            self.language.addItem(title, key)
        self.model = QComboBox()
        self.model.currentIndexChanged.connect(self.sync_actions)
        r.addWidget(field("Idioma del audio", self.language), 1)
        r.addWidget(field("Modelo", self.model), 1)
        self.transcribe_btn = button("Transcribir audio", self.do_transcribe, "primary")
        r.addWidget(self.transcribe_btn, alignment=Qt.AlignmentFlag.AlignBottom)
        c.addLayout(r)
        l.addWidget(f)
        f, c = card()
        r = QHBoxLayout()
        r.addWidget(label("Transcripción", "section"), 1)
        self.stt_count = label("0 caracteres", "muted")
        r.addWidget(self.stt_count)
        c.addLayout(r)
        self.transcript = QPlainTextEdit()
        self.transcript.setPlaceholderText("El texto reconocido aparecerá aquí y podrás corregirlo.")
        self.transcript.textChanged.connect(self.stt_changed)
        c.addWidget(self.transcript, 1)
        r = QHBoxLayout()
        self.save_txt = button("Guardar TXT", self.export_txt)
        self.save_srt = button("Subtítulos SRT", self.export_srt)
        self.save_edit = button("Guardar cambios", self.save_transcript_edit)
        self.copy_txt = button("Copiar", lambda: QApplication.clipboard().setText(self.transcript.toPlainText()))
        self.to_voice = button("Convertir a voz", self.send_to_voice)
        for b in (self.save_txt, self.save_srt, self.save_edit, self.copy_txt):
            r.addWidget(b)
        r.addStretch()
        r.addWidget(self.to_voice)
        c.addLayout(r)
        l.addWidget(f,1)
        return w

    def tts_page(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0,0,0,0)
        l.setSpacing(12)
        f,c = card()
        r = QHBoxLayout()
        r.addWidget(label("Texto de entrada", "section"), 1)
        self.tts_count = label("0 caracteres", "muted")
        r.addWidget(self.tts_count)
        r.addWidget(button("Abrir TXT", self.open_text))
        r.addWidget(button("Limpiar", self.clear_text))
        c.addLayout(r)
        self.text_input = QPlainTextEdit()
        self.text_input.setPlaceholderText("Escribe o pega el texto que quieres escuchar…")
        self.text_input.textChanged.connect(self.tts_changed)
        c.addWidget(self.text_input, 1)
        l.addWidget(f,1)
        f,c = card()
        c.addWidget(label("Voz y reproducción", "section"))
        r = QHBoxLayout()
        self.voice = QComboBox()
        self.voice.currentIndexChanged.connect(self.sync_actions)
        r.addWidget(field("Voz local", self.voice), 2)
        speed_widget = QWidget()
        speed_layout = QHBoxLayout(speed_widget)
        speed_layout.setContentsMargins(0,0,0,0)
        self.speed = QSlider(Qt.Orientation.Horizontal)
        self.speed.setRange(50, 200)
        self.speed.setValue(100)
        self.speed_value = label("1.00×")
        self.speed.valueChanged.connect(lambda v: self.speed_value.setText(f"{v/100:.2f}×"))
        speed_layout.addWidget(self.speed,1)
        speed_layout.addWidget(self.speed_value)
        r.addWidget(field("Velocidad", speed_widget), 1)
        self.synth_btn = button("Generar audio", self.do_synthesize, "primary")
        r.addWidget(self.synth_btn, alignment=Qt.AlignmentFlag.AlignBottom)
        c.addLayout(r)
        self.audio_status = label("Todavía no hay audio generado.", "muted", True)
        c.addWidget(self.audio_status)
        r = QHBoxLayout()
        self.play_btn = button("Reproducir", self.toggle_play)
        self.stop_btn = button("Detener", self.player.stop)
        self.play_slider = QSlider(Qt.Orientation.Horizontal)
        self.play_slider.setRange(0,0)
        self.play_slider.sliderMoved.connect(self.player.setPosition)
        self.play_time = label("00:00 / 00:00", "muted")
        self.export_wav_btn = button("Guardar WAV", self.export_wav)
        for b in (self.play_btn, self.stop_btn):
            r.addWidget(b)
        r.addWidget(self.play_slider,1)
        r.addWidget(self.play_time)
        r.addWidget(self.export_wav_btn)
        c.addLayout(r)
        l.addWidget(f)
        return w

    def history_page(self):
        w = QWidget()
        l = QHBoxLayout(w)
        l.setContentsMargins(0,0,0,0)
        l.setSpacing(12)
        f,c = card()
        c.addWidget(label("Trabajos", "section"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar en el historial…")
        self.search.textChanged.connect(self.refresh_history)
        c.addWidget(self.search)
        self.history_list = QListWidget()
        self.history_list.currentItemChanged.connect(self.history_selected)
        c.addWidget(self.history_list,1)
        self.no_entries = label("", "muted", True)
        c.addWidget(self.no_entries)
        l.addWidget(f, 2)
        f,c = card()
        self.history_title = label("Selecciona un trabajo", "section", True)
        c.addWidget(self.history_title)
        self.history_meta = label("", "muted", True)
        c.addWidget(self.history_meta)
        self.history_body = QPlainTextEdit()
        self.history_body.setReadOnly(True)
        c.addWidget(self.history_body,1)
        r=QHBoxLayout()
        self.load_history_btn=button("Abrir trabajo", self.restore_history,"primary")
        self.delete_history_btn=button("Eliminar", self.delete_history,"danger")
        r.addWidget(self.load_history_btn)
        r.addStretch()
        r.addWidget(self.delete_history_btn)
        c.addLayout(r)
        l.addWidget(f,3)
        return w

    def config_page(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w=QWidget()
        l=QVBoxLayout(w)
        l.setContentsMargins(0,0,0,0)
        l.setSpacing(12)
        f,c=card()
        c.addWidget(label("Modelos instalados", "section"))
        self.models_summary = label("", None, True)
        c.addWidget(self.models_summary)
        c.addWidget(label("Para instalar modelos adicionales, usa instalar_modelos.bat desde el proyecto con Internet. Puedes copiar después la carpeta models a este programa.", "muted", True))
        r=QHBoxLayout()
        r.addWidget(button("Actualizar estado", self.refresh_models))
        r.addWidget(button("Abrir carpeta de modelos", lambda: self.open_folder(config.MODELS_DIR)))
        r.addStretch()
        c.addLayout(r)
        l.addWidget(f)
        f,c=card()
        c.addWidget(label("Privacidad y datos", "section"))
        self.keep_history=QCheckBox("Guardar transcripciones y audios generados en el historial local")
        self.keep_history.setChecked(self.settings.value("keep_history", True, type=bool))
        self.keep_history.toggled.connect(lambda state: self.settings.setValue("keep_history", state))
        c.addWidget(self.keep_history)
        c.addWidget(label("El historial no se cifra. Si lo desactivas, los nuevos trabajos no se guardarán en la base de datos; los audios temporales se descartan al cerrar normalmente. Los trabajos anteriores permanecen hasta que los elimines.", "muted", True))
        c.addWidget(label(f"Datos: {config.DATA_DIR}", "muted", True))
        c.addWidget(button("Abrir carpeta de datos", lambda: self.open_folder(config.DATA_DIR)), alignment=Qt.AlignmentFlag.AlignLeft)
        l.addWidget(f)
        f,c=card()
        c.addWidget(label("Acerca de VozLocal", "section"))
        c.addWidget(label("Reconocimiento: Faster-Whisper (CPU int8). Síntesis: Piper. La app no consulta servicios web durante las conversiones. Los modelos requieren instalación previa.", None, True))
        c.addWidget(label("La exactitud depende de la calidad del audio, el idioma y el modelo. Revisa las transcripciones antes de usarlas como documento oficial.", "muted", True))
        l.addWidget(f)
        l.addStretch()
        scroll.setWidget(w)
        return scroll

    def refresh_models(self):
        old_model = self.model.currentData()
        old_voice = self.voice.currentData()
        for combo, options, ready, default, old in (
            (self.model, config.WHISPER_MODELS, config.whisper_ready, config.DEFAULT_MODEL, old_model),
            (self.voice, config.VOICES, config.voice_ready, config.DEFAULT_VOICE, old_voice),
        ):
            combo.blockSignals(True)
            combo.clear()
            for key, (title, _) in options.items():
                display = f"{key} · {title}" if combo is self.model else title
                combo.addItem(display + ("" if ready(key) else " · No instalado"), key)
            candidate = old or default
            i = combo.findData(candidate)
            if i >= 0:
                combo.setCurrentIndex(i)
            combo.blockSignals(False)
        summary = ["Transcripción (Whisper):"]
        summary += [f"  {'✓' if config.whisper_ready(k) else '○'}  {k} · {v[0]}" for k,v in config.WHISPER_MODELS.items()]
        summary += ["", "Voces (Piper):"]
        summary += [f"  {'✓' if config.voice_ready(k) else '○'}  {v[0]}" for k,v in config.VOICES.items()]
        self.models_summary.setText("\n".join(summary))
        ready = any(config.whisper_ready(k) for k in config.WHISPER_MODELS) and any(config.voice_ready(k) for k in config.VOICES)
        self.model_status.setText("●  Offline · listo" if ready else "Offline · modelos pendientes")
        self.sync_actions()

    def open_folder(self, path):
        try:
            path.mkdir(parents=True, exist_ok=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                self.error("Carpeta", f"No se pudo abrir {path}")
        except OSError as exc:
            self.error("Carpeta",str(exc))

    def busy(self):
        return self.worker is not None

    def sync_actions(self, *args):
        if not hasattr(self, "keep_history"):
            return
        busy = self.busy()
        recording = self.recorder.active
        has_text = bool(self.transcript.toPlainText().strip())
        has_voice_text = bool(self.text_input.toPlainText().strip())
        has_audio = self.audio_file is not None and self.audio_file.is_file()
        self.choose_btn.setEnabled(not busy and not recording)
        self.mic_btn.setEnabled(not busy)
        self.transcribe_btn.setEnabled(not busy and not recording and self.source is not None and config.whisper_ready(self.model.currentData()))
        self.synth_btn.setEnabled(not busy and not recording and has_voice_text and config.voice_ready(self.voice.currentData()))
        self.language.setEnabled(not busy and not recording)
        self.model.setEnabled(not busy and not recording)
        self.voice.setEnabled(not busy)
        self.speed.setEnabled(not busy)
        self.text_input.setReadOnly(busy)
        self.transcript.setReadOnly(busy)
        self.save_txt.setEnabled(has_text and not busy)
        self.save_srt.setEnabled(bool(self.segments) and not busy)
        self.save_edit.setEnabled(self.entry_id is not None and has_text and not busy)
        self.copy_txt.setEnabled(has_text)
        self.to_voice.setEnabled(has_text and not busy)
        self.play_btn.setEnabled(has_audio and not busy and not recording)
        self.stop_btn.setEnabled(has_audio)
        self.export_wav_btn.setEnabled(has_audio and not busy)
        self.play_slider.setEnabled(has_audio)
        self.keep_history.setEnabled(not busy)
        item = self.history_list.currentItem()
        self.load_history_btn.setEnabled(item is not None and not busy and not recording)
        self.delete_history_btn.setEnabled(item is not None and not busy)

    def select_file(self, name):
        if self.busy() or self.recorder.active:
            return
        path = Path(name)
        if not path.is_file():
            self.error("Archivo", "Selecciona un archivo existente.")
            return
        self.source = path
        self.source_name.setText(path.name)
        self.source_detail.setText(f"{path.stat().st_size / 1048576:.2f} MB · {path.suffix.upper().lstrip('.') or 'Archivo'}")
        self.sync_actions()

    def choose_audio(self):
        name,_=QFileDialog.getOpenFileName(self,"Seleccionar audio","","Audio y video (*.wav *.mp3 *.m4a *.flac *.ogg *.opus *.aac *.wma *.mp4 *.mov *.mkv *.webm);;Todos los archivos (*)")
        if name:
            self.select_file(name)

    def toggle_record(self):
        try:
            if self.recorder.active:
                path, dropped = self.recorder.stop()
                self.mic_btn.setText("Grabar micrófono")
                self.select_file(str(path))
                self.job_status.setText("Grabación guardada" + (" · Se perdieron algunas muestras" if dropped else ""))
            else:
                self.player.stop()
                self.recorder.start(self.tempdir / ("grabacion-" + uuid.uuid4().hex[:8] + ".wav"))
                self.mic_btn.setText("Detener grabación")
                self.job_status.setText("Grabando desde el micrófono…")
            self.sync_actions()
        except Exception as exc:
            self.mic_btn.setText("Detener grabación" if self.recorder.active else "Grabar micrófono")
            self.error("Micrófono", str(exc) + "\n\nComprueba el dispositivo, los permisos de Windows y que no esté ocupado.")
            self.sync_actions()

    def stt_changed(self):
        self.stt_count.setText(f"{len(self.transcript.toPlainText()):,} caracteres")
        self.sync_actions()

    def tts_changed(self):
        self.tts_count.setText(f"{len(self.text_input.toPlainText()):,} caracteres")
        self.sync_actions()

    def open_text(self):
        if self.busy():
            return
        name,_ = QFileDialog.getOpenFileName(self, "Abrir texto", "", "Texto (*.txt);;Todos los archivos (*)")
        if name:
            try:
                try:
                    text=Path(name).read_text(encoding="utf-8-sig")
                except UnicodeDecodeError:
                    text=Path(name).read_text(encoding="cp1252")
                self.text_input.setPlainText(text)
            except OSError as exc:
                self.error("Abrir TXT",str(exc))

    def clear_text(self):
        if not self.busy():
            self.text_input.clear()

    def do_transcribe(self):
        if self.busy() or not self.source or self.recorder.active:
            return
        if not config.whisper_ready(self.model.currentData()):
            self.error("Modelo", "Instala primero el modelo seleccionado.")
            return
        source, model, lang = self.source, self.model.currentData(), self.language.currentData()
        keep = self.keep_history.isChecked()
        self.player.stop()
        def call(progress, cancel):
            return self.engine.transcribe(source, model, lang, progress, cancel)
        def done(result: Transcript):
            self.segments = result.segments
            self.entry_id = None
            self.transcript.setPlainText(result.text)
            self.job_status.setText(f"Listo · idioma: {result.language} · audio: {result.duration:.1f} s" if result.text else "No se detectó voz reconocible.")
            if keep and result.text:
                self.entry_id = self.history.add("stt", source.name, result.text, segments=segments_json(result.segments), meta=f"{model} · {result.language}")
            self.refresh_history()
        self.start_job(call, done)

    def do_synthesize(self):
        if self.busy() or self.recorder.active:
            return
        text=self.text_input.toPlainText().strip()
        voice, speed = self.voice.currentData(), self.speed.value()/100
        if not text:
            return
        keep=self.keep_history.isChecked()
        folder=config.AUDIO_DIR if keep else self.tempdir
        output=folder / ("voz-" + uuid.uuid4().hex + ".wav")
        self.player.stop()
        def call(progress,cancel):
            return self.engine.synthesize(text,voice,speed,output,progress,cancel)
        def done(result):
            self.set_audio(Path(result))
            self.current_tts_entry = None
            self.job_status.setText("Audio generado correctamente")
            if keep:
                self.current_tts_entry=self.history.add("tts", text[:70].replace("\n"," "), text, audio=str(result), meta=f"{voice} · {speed:.2f}×")
            self.refresh_history()
        self.start_job(call,done)

    def start_job(self, call, on_success):
        self.cancel_requested=False
        self.progress.setRange(0,0)
        self.job_status.setText("Preparando…")
        self.cancel_btn.show()
        self.cancel_btn.setEnabled(True)
        self.worker=Worker(call,self)
        self.worker.progress.connect(self.report_progress)
        self._on_success = on_success
        self.worker.succeeded.connect(self.job_succeeded)
        self.worker.failed.connect(self.job_failed)
        self.worker.cancelled.connect(self.job_cancelled)
        self.worker.finished.connect(self.job_finished)
        self.sync_actions()
        self.worker.start()

    @Slot(object)
    def job_succeeded(self, result):
        try:
            self._on_success(result)
        except Exception as exc:
            self.error("Resultado", str(exc), traceback.format_exc())
            self.job_status.setText("Resultado generado; ocurrió un error al guardarlo.")

    @Slot()
    def job_cancelled(self):
        self.job_status.setText("Tarea cancelada.")

    @Slot(int, str)
    def report_progress(self, percent, message):
        if self.cancel_requested:
            return
        self.job_status.setText(message)
        if percent < 0:
            self.progress.setRange(0,0)
        else:
            self.progress.setRange(0,100)
            self.progress.setValue(percent)

    def cancel_job(self):
        if self.worker:
            self.cancel_requested=True
            self.worker.cancel_event.set()
            self.cancel_btn.setEnabled(False)
            self.job_status.setText("Cancelando al terminar el bloque actual…")

    @Slot(str, str)
    def job_failed(self, reason, details):
        self.job_status.setText("Error de procesamiento")
        self.error("No se pudo completar la tarea", reason, details)

    @Slot()
    def job_finished(self):
        if self.worker:
            self.worker.deleteLater()
            self.worker=None
        self.cancel_btn.hide()
        self.progress.setRange(0,100)
        self.progress.setValue(0)
        self._on_success = None
        self.sync_actions()

    def export_txt(self):
        name,_=QFileDialog.getSaveFileName(self,"Guardar transcripción","transcripcion.txt","Texto (*.txt)")
        if name:
            try:
                write_text(Path(name),self.transcript.toPlainText())
                self.job_status.setText("TXT guardado")
            except OSError as exc:
                self.error("Exportar",str(exc))

    def export_srt(self):
        original="\n".join(s.text for s in self.segments)
        if self.transcript.toPlainText() != original:
            answer=QMessageBox.question(self,"Subtítulos originales","El texto fue editado. El SRT mantendrá los segmentos y tiempos originales. ¿Continuar?")
            if answer!=QMessageBox.StandardButton.Yes:
                return
        name,_=QFileDialog.getSaveFileName(self,"Guardar subtítulos","subtitulos.srt","SubRip (*.srt)")
        if name:
            try:
                write_text(Path(name),srt_text(self.segments))
                self.job_status.setText("SRT guardado")
            except OSError as exc:
                self.error("Exportar",str(exc))

    def save_transcript_edit(self):
        if self.entry_id:
            try:
                self.history.update_text(self.entry_id,self.transcript.toPlainText())
                self.refresh_history()
                self.job_status.setText("Cambios guardados en el historial")
            except Exception as exc:
                self.error("Historial",str(exc))

    def send_to_voice(self):
        self.text_input.setPlainText(self.transcript.toPlainText())
        self.navigate(1)

    def set_audio(self,path):
        self.player.stop()
        self.audio_file=path
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        self.playing_path=path
        self.audio_status.setText(f"{path.name} · {path.stat().st_size/1048576:.2f} MB" if path.is_file() else "El archivo ya no existe.")
        self.sync_actions()

    def toggle_play(self):
        if not self.audio_file or not self.audio_file.is_file():
            return
        if self.player.playbackState()==QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            if self.playing_path!=self.audio_file:
                self.set_audio(self.audio_file)
            self.player.play()

    def update_play_button(self, state):
        if hasattr(self, "play_btn"):
            self.play_btn.setText("Pausar" if state==QMediaPlayer.PlaybackState.PlayingState else "Reproducir")

    @staticmethod
    def clock(ms):
        seconds=max(0,int(ms//1000))
        return f"{seconds//60:02}:{seconds%60:02}"

    def update_play_position(self,pos):
        if hasattr(self,"play_slider"):
            if not self.play_slider.isSliderDown():
                self.play_slider.setValue(pos)
            self.play_time.setText(f"{self.clock(pos)} / {self.clock(self.player.duration())}")

    def update_play_duration(self,duration):
        if hasattr(self,"play_slider"):
            self.play_slider.setRange(0,duration)
            self.update_play_position(self.player.position())

    def export_wav(self):
        if not self.audio_file or not self.audio_file.is_file():
            return
        name,_=QFileDialog.getSaveFileName(self,"Guardar audio","voz.wav","Audio WAV (*.wav)")
        if name:
            try:
                if Path(name).resolve()!=self.audio_file.resolve():
                    shutil.copy2(self.audio_file,name)
                self.job_status.setText("WAV guardado")
            except OSError as exc:
                self.error("Exportar WAV",str(exc))

    def refresh_history(self,*args):
        if not hasattr(self,"history_list"):
            return
        try:
            current=self.history_list.currentItem()
            current_id=current.data(Qt.ItemDataRole.UserRole) if current else None
            entries=self.history.list(self.search.text())
            self.history_entries={e.id:e for e in entries}
            self.history_list.clear()
            selected=None
            for e in entries:
                title=("Transcripción" if e.kind=="stt" else "Audio") + " · " + e.title
                item=QListWidgetItem(title[:85]+"\n"+e.created[:16].replace("T"," "))
                item.setData(Qt.ItemDataRole.UserRole,e.id)
                self.history_list.addItem(item)
                if e.id==current_id:
                    selected=item
            self.no_entries.setText("" if entries else "No hay trabajos que coincidan.")
            if selected:
                self.history_list.setCurrentItem(selected)
            self.history_selected(self.history_list.currentItem(),None)
        except Exception as exc:
            self.error("Historial",str(exc))

    def selected_entry(self):
        item=self.history_list.currentItem()
        return self.history_entries.get(item.data(Qt.ItemDataRole.UserRole)) if item else None

    def history_selected(self,*args):
        e=self.selected_entry()
        self.history_title.setText(e.title if e else "Selecciona un trabajo")
        self.history_meta.setText((e.created.replace("T"," ")+" · "+e.meta) if e else "")
        self.history_body.setPlainText(e.body if e else "")
        self.sync_actions()

    def restore_history(self):
        e=self.selected_entry()
        if not e or self.busy() or self.recorder.active:
            return
        if e.kind=="stt":
            self.entry_id=e.id
            self.segments=segments_from_json(e.segments)
            self.transcript.setPlainText(e.body)
            self.navigate(0)
        else:
            self.text_input.setPlainText(e.body)
            self.current_tts_entry=e.id
            path=Path(e.audio) if e.audio else None
            if path and path.is_file():
                self.set_audio(path)
            else:
                self.clear_audio()
                self.audio_status.setText("El WAV guardado ya no está disponible.")
            self.navigate(1)
        self.sync_actions()

    def clear_audio(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.audio_file=None
        self.playing_path=None
        self.audio_status.setText("Todavía no hay audio generado.")
        self.sync_actions()

    def delete_history(self):
        e=self.selected_entry()
        if not e or self.busy():
            return
        answer=QMessageBox.question(self,"Eliminar trabajo","¿Eliminar este registro y, si existe, su WAV generado por VozLocal? Los archivos exportados no se eliminan.")
        if answer!=QMessageBox.StandardButton.Yes:
            return
        try:
            if e.audio:
                p=Path(e.audio).resolve()
                managed=p.parent==config.AUDIO_DIR.resolve() and p.name.startswith("voz-") and p.suffix==".wav"
                if managed:
                    if self.audio_file and self.audio_file.resolve()==p:
                        self.clear_audio()
                    p.unlink(missing_ok=True)
            self.history.delete(e.id)
            if e.id==self.entry_id:
                self.entry_id=None
            if e.id==self.current_tts_entry:
                self.current_tts_entry=None
            self.refresh_history()
            self.sync_actions()
        except Exception as exc:
            self.error("Eliminar historial",str(exc))

    def error(self,title,message,details=""):
        msg=QMessageBox(self)
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setWindowTitle(title)
        msg.setText(message)
        if details:
            msg.setDetailedText(details)
        msg.exec()

    def closeEvent(self, event: QCloseEvent):
        if self.busy():
            QMessageBox.information(self,"Tarea activa","Cancela la tarea y espera a que termine antes de cerrar.")
            event.ignore()
            return
        if self.recorder.active:
            answer=QMessageBox.question(self,"Grabación activa","¿Detener y descartar esta grabación temporal?")
            if answer!=QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            try:
                self.recorder.stop()
            except Exception:
                pass
        self.player.stop()
        self.player.setSource(QUrl())
        try:
            self.temp.cleanup()
        except OSError:
            pass
        event.accept()


def launch():
    app=QApplication(sys.argv)
    app.setApplicationName("VozLocal")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    try:
        window=App()
    except Exception as exc:
        QMessageBox.critical(None,"VozLocal",f"No se pudo iniciar: {exc}")
        return 1
    window.show()
    return app.exec()
