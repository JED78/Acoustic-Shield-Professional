"""Biblioteca de Videos: descarga desde YouTube y reproducción local."""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import threading

from PySide6.QtCore import QThread, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..i18n import translator_for

VIDEOS_DIR = pathlib.Path("videos")


class DownloadWorker(QThread):
    progress = Signal(int)
    finished = Signal(str, str)  # (title, path)
    error = Signal(str)

    def __init__(self, url: str, parent=None) -> None:
        super().__init__(parent)
        self.url = url
        self._stop = False

    def run(self) -> None:
        try:
            import yt_dlp
        except ImportError:
            self.error.emit("yt-dlp no instalado. Ejecuta: pip install yt-dlp")
            return
        VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        opts = {
            "outtmpl": str(VIDEOS_DIR / "%(title)s.%(ext)s"),
            "format": "bestvideo+bestaudio/best",
            "merge_output_format": "mp4",
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "js_runtimes": {"node": {}},
            "remote_components": ["ejs:github"],
            "progress_hooks": [self._hook],
        }

        def _run():
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(self.url, download=True)
                title = info.get("title", "video")
                path = ydl.prepare_filename(info)
                self.finished.emit(title, path)

        try:
            _run()
        except Exception as exc:
            self.error.emit(str(exc))

    def _hook(self, d) -> None:
        if self._stop:
            raise Exception("cancelado")
        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes", 0)
            if total:
                self.progress.emit(int(downloaded * 100 / total))

    def cancel(self) -> None:
        self._stop = True


class BibliotecaVideosPage(QWidget):
    conversion_done = Signal(str)
    conversion_progress = Signal(int)

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._worker: DownloadWorker | None = None
        VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        outer.addWidget(self.scroll)

        content = QWidget()
        self.scroll.setWidget(content)
        lay = QVBoxLayout(content)
        lay.setContentsMargins(12, 12, 12, 12)

        title = QLabel("Biblioteca de Videos")
        title.setObjectName("Title")
        lay.addWidget(title)

        bar = QHBoxLayout()
        self.txt_url = QLineEdit()
        self.txt_url.setPlaceholderText("URL de YouTube…")
        self.txt_url.setAccessibleName("URL de video")
        bar.addWidget(self.txt_url, 1)
        self.btn_download = QPushButton("Descargar")
        bar.addWidget(self.btn_download)
        lay.addLayout(bar)

        self.lbl_status = QLabel("")
        lay.addWidget(self.lbl_status)

        self.lst = QListWidget()
        self.lst.setAccessibleName("Videos descargados")
        lay.addWidget(self.lst, 1)

        actions = QHBoxLayout()
        self.btn_play = QPushButton("Reproducir")
        self.btn_pause = QPushButton("Pausar")
        self.btn_stop = QPushButton("Parar")
        self.btn_delete = QPushButton("Eliminar")
        self.btn_folder = QPushButton("Abrir carpeta")
        for b in (self.btn_play, self.btn_pause, self.btn_stop, self.btn_delete, self.btn_folder):
            actions.addWidget(b)
        actions.addStretch(1)
        lay.addLayout(actions)

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.video_widget = QVideoWidget(self)
        self.video_widget.setMinimumHeight(240)
        lay.addWidget(self.video_widget, 2)
        self.player.setVideoOutput(self.video_widget)
        self.progress = QProgressBar(self)
        self.progress.setRange(0, 100)
        self.progress.setVisible(False)
        lay.addWidget(self.progress)
        self.player.errorOccurred.connect(self._on_player_error)
        self.player.playbackStateChanged.connect(self._on_player_state)
        self.conversion_done.connect(self._on_conversion_done)

        self.btn_download.clicked.connect(self._start_download)
        self.btn_play.clicked.connect(self._play_selected)
        self.btn_pause.clicked.connect(self._pause_selected)
        self.btn_stop.clicked.connect(self._stop_selected)
        self.btn_delete.clicked.connect(self._delete_selected)
        self.btn_folder.clicked.connect(self._open_folder)
        self.lst.itemDoubleClicked.connect(lambda _i: self._play_selected())

        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)
        self.refresh()

    # -- datos ---------------------------------------------------------------
    def _videos(self) -> list[pathlib.Path]:
        if not VIDEOS_DIR.exists():
            return []
        exts = {".mp4", ".mkv", ".webm", ".avi", ".mov"}
        return sorted(p for p in VIDEOS_DIR.iterdir() if p.is_file() and p.suffix.lower() in exts)

    def refresh(self) -> None:
        self.lst.clear()
        for p in self._videos():
            it = QListWidgetItem(p.stem)
            it.setData(256, str(p))
            self.lst.addItem(it)

    def _selected_path(self) -> str | None:
        item = self.lst.currentItem()
        if item is None:
            return None
        return item.data(256)

    # -- descarga ------------------------------------------------------------
    def _start_download(self) -> None:
        url = self.txt_url.text().strip()
        if not url:
            self.lbl_status.setText(self.tr.t("Introduce una URL.", "Enter a URL."))
            return
        self.btn_download.setEnabled(False)
        self.lbl_status.setText(self.tr.t("Descargando… 0%", "Downloading… 0%"))
        self._worker = DownloadWorker(url)
        self._worker.progress.connect(
            lambda p: self.lbl_status.setText(self.tr.t(f"Descargando… {p}%", f"Downloading… {p}%"))
        )
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_finished(self, title: str, path: str) -> None:
        self.btn_download.setEnabled(True)
        self.lbl_status.setText(self.tr.t(f"Descargado: {title}", f"Downloaded: {title}"))
        self.txt_url.clear()
        self.refresh()

    def _on_error(self, msg: str) -> None:
        self.btn_download.setEnabled(True)
        self.lbl_status.setText(self.tr.t(f"Error: {msg}", f"Error: {msg}"))

    # -- reproducción --------------------------------------------------------
    def _pause_selected(self) -> None:
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
            self.lbl_status.setText(self.tr.t("En pausa…", "Paused…"))

    def _stop_selected(self) -> None:
        self.player.stop()
        self.lbl_status.setText(self.tr.t("Detenido", "Stopped"))

    def _play_selected(self) -> None:
        path = self._selected_path()
        if not path:
            self.lbl_status.setText(
                self.tr.t("Selecciona un video de la lista.", "Select a video from the list.")
            )
            return
        if not pathlib.Path(path).exists():
            self.lbl_status.setText(
                self.tr.t(f"El archivo no existe: {path}", f"The file does not exist: {path}")
            )
            return
        self.lbl_status.setText(self.tr.t("Abriendo reproductor…", "Opening player…"))
        src = pathlib.Path(path).resolve()
        if src.suffix.lower() in (".webm", ".mkv"):
            out = src.with_suffix(".mp4")
            self.progress.setVisible(True)
            self.progress.setValue(0)
            self.lbl_status.setText(self.tr.t("Convirtiendo formato… 0%", "Converting format… 0%"))
            threading.Thread(target=self._convert, args=(src, out), daemon=True).start()
            return
        self.player.setSource(src.as_uri())
        self.player.play()

    def _duration(self, path: pathlib.Path) -> float:
        try:
            out = subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=nw=1:nk=1",
                    str(path),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            return float(out.stdout.strip())
        except Exception:
            return 0.0

    def _convert(self, src: pathlib.Path, out: pathlib.Path) -> None:
        self.conversion_progress.emit(0)
        total = self._duration(src)
        try:
            if shutil.which("ffmpeg"):
                proc = subprocess.Popen(
                    [
                        "ffmpeg",
                        "-y",
                        "-i",
                        str(src),
                        "-c:v",
                        "libx264",
                        "-c:a",
                        "aac",
                        "-movflags",
                        "+faststart",
                        str(out),
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    universal_newlines=True,
                )
                for line in proc.stderr:
                    if "time=" in line:
                        try:
                            t = line.split("time=")[1].split()[0]
                            h, m, s = t.split(":")
                            elapsed = int(h) * 3600 + int(m) * 60 + float(s)
                            pct = int(elapsed / total * 99) if total > 0 else 0
                            self.conversion_progress.emit(max(0, min(99, pct)))
                        except Exception:
                            pass
                proc.wait()
        except Exception:
            pass
        self.conversion_done.emit(str(out))

    def _on_conversion_progress(self, value: int) -> None:
        self.progress.setVisible(True)
        self.progress.setValue(value)
        self.lbl_status.setText(self.tr.t(f"Convirtiendo… {value}%", f"Converting… {value}%"))

    def _on_conversion_done(self, path: str) -> None:
        self.progress.setVisible(False)
        self.lbl_status.setText(self.tr.t("Conversión completada", "Conversion complete"))
        self.player.setSource(pathlib.Path(path).resolve().as_uri())
        self.player.play()

    def _on_player_error(self, *_args) -> None:
        self.lbl_status.setText(
            self.tr.t(
                "Error al reproducir: backend de multimedia no disponible o archivo no compatible.",
                "Playback error: multimedia backend unavailable or unsupported file.",
            )
        )

    def _on_player_state(self, state) -> None:
        if state == QMediaPlayer.PlayingState:
            self.lbl_status.setText(self.tr.t("Reproduciendo…", "Playing…"))

    def _delete_selected(self) -> None:
        path = self._selected_path()
        if not path:
            return
        try:
            os.remove(path)
        except Exception:
            pass
        self.refresh()

    def _open_folder(self) -> None:
        try:
            os.startfile(str(VIDEOS_DIR.resolve()))
        except Exception:
            pass
