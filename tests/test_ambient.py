from __future__ import annotations

import pytest

from src.ui.pages.ambient import PRESETS, AmbientPage


class FakeSource:
    def __init__(self, source_id: str, gain: float = 0.0) -> None:
        self.source_id = source_id
        self.current_gain = gain
        self.target_gain = gain
        self.fade_remaining = 0


class FakeMixer:
    def __init__(self) -> None:
        self._sources: dict[str, FakeSource] = {}

    def source(self, source_id: str) -> FakeSource | None:
        return self._sources.get(source_id)

    def set_source_intensity(self, source_id: str, value: float) -> None:
        state = self._sources.setdefault(source_id, FakeSource(source_id))
        state.current_gain = value
        state.target_gain = value


class FakeEngine:
    def __init__(self) -> None:
        self.running = True

    def set_level(self, _level: float) -> None:
        pass

    def set_mixer_source(self, _sid: str, _value: float) -> None:
        pass


class FakeDB:
    def __init__(self) -> None:
        self.prefs: dict = {}

    def list_preferences(self) -> dict:
        return self.prefs

    def set_preference(self, key: str, value) -> None:
        self.prefs[key] = value


class FakeCtx:
    def __init__(self) -> None:
        self.engine = FakeEngine()
        self.mixer = FakeMixer()
        self.db = FakeDB()
        self.play_count = 0
        self.stop_count = 0

    def set_mixer_source(self, source_id: str, value: float) -> None:
        self.mixer.set_source_intensity(source_id, value)

    def play_mixer(self) -> None:
        self.play_count += 1

    def stop_all(self) -> None:
        self.stop_count += 1

    def export_wav(self, path: str) -> None:
        with open(path, "wb") as fh:
            fh.write(b"RIFF")


def _advance(page: AmbientPage, limit: int = 30) -> None:
    steps = 0
    while page._fade_timer.isActive() and steps < limit:
        page._fade_step()
        steps += 1
    assert not page._fade_timer.isActive()


def test_ambient_history_and_preferences(qapp) -> None:
    page = AmbientPage(FakeCtx())
    page.limit_edit.setText("0.25")
    assert page._limit_from_edit() == 0.25
    page.spin_min.setText("7")
    assert page._timer_min_from_edit() == 7

    page._record_history(120, False)
    assert len(page._history) == 1
    assert page._history[0]["duration_s"] == 120
    assert "ambient_history" in page._db().prefs
    assert page._db().prefs["ambient_history"][0]["duration_s"] == 120


def test_ambient_invalid_values_fall_back(qapp) -> None:
    page = AmbientPage(FakeCtx())
    page.limit_edit.setText("no")
    assert page._limit_from_edit() == 0.5
    page.spin_min.setText("no")
    assert page._timer_min_from_edit() == 0


def test_ambient_crossfade_between_presets(qapp) -> None:
    page = AmbientPage(FakeCtx())
    page.limit_edit.setText("0")
    old = {"rain": 0.8, "ocean": 0.7, "wind": 0.6, "forest": 0.5}
    page._levels = dict(old)
    for sid, level in old.items():
        page.ctx.set_mixer_source(sid, page._log_gain(level))

    page._fade_to([0.2, 0.4, 0.6, 0.8], steps=4)
    page._fade_step()
    gains = [page.ctx.mixer.source(sid).current_gain for sid, _ in page.sliders.items()]
    assert all(0.0 < gain < 1.0 for gain in gains)
    assert any(gain < 0.99 for gain in gains)

    for _ in range(4):
        page._fade_step()
    expected = [page._log_gain(v) for v in (0.2, 0.4, 0.6, 0.8)]
    actual = [page.ctx.mixer.source(sid).current_gain for sid, _ in page.sliders.items()]
    assert actual == pytest.approx(expected)
    assert page._levels == {"rain": 0.2, "ocean": 0.4, "wind": 0.6, "forest": 0.8}


def test_ambient_limit_and_logarithmic_gain(qapp) -> None:
    page = AmbientPage(FakeCtx())
    page.limit_edit.setText("0.25")
    page._set_sources([1.0, 1.0, 1.0, 1.0])
    assert page._levels == {"rain": 0.25, "ocean": 0.25, "wind": 0.25, "forest": 0.25}
    assert page.ctx.mixer.source("rain").current_gain == page._log_gain(0.25)
    assert page.ctx.mixer.source("rain").current_gain < 0.25


def test_ambient_always_low_caps_at_035(qapp) -> None:
    page = AmbientPage(FakeCtx())
    page.always_low_check.setChecked(True)
    assert page._limit == 0.35
    page._set_sources([1.0, 1.0, 1.0, 1.0])
    assert page._levels["rain"] == 0.35
    assert page.ctx.mixer.source("rain").current_gain == page._log_gain(0.35)


def test_ambient_timer_reduces_levels(qapp) -> None:
    page = AmbientPage(FakeCtx())
    page._levels = {"rain": 1.0, "ocean": 1.0, "wind": 1.0, "forest": 1.0}
    for sid, level in page._levels.items():
        page.ctx.set_mixer_source(sid, page._log_gain(level))
    page._remaining = 100
    page._break_at = 0
    page._tick()
    assert page._remaining == 99
    assert page.ctx.mixer.source("rain").current_gain < page._log_gain(1.0)


def test_ambient_layer_slider_change_crossfades(qapp) -> None:
    page = AmbientPage(FakeCtx())
    page.limit_edit.setText("0")
    page.always_low_check.setChecked(False)
    old = {"rain": 0.7, "ocean": 0.5, "wind": 0.6, "forest": 0.4}
    page._levels = dict(old)
    for sid, level in old.items():
        page.ctx.set_mixer_source(sid, page._log_gain(level))

    page.sliders["rain"].setValue(20)
    assert page._fade_timer.isActive()
    page._fade_step()
    rain_gain = page.ctx.mixer.source("rain").current_gain
    ocean_gain = page.ctx.mixer.source("ocean").current_gain
    assert page._log_gain(0.2) < rain_gain < page._log_gain(0.7)
    assert ocean_gain == pytest.approx(page._log_gain(0.5))
    _advance(page)
    assert page._levels == {"rain": 0.2, "ocean": 0.5, "wind": 0.6, "forest": 0.4}
    assert page.ctx.mixer.source("rain").current_gain == pytest.approx(page._log_gain(0.2))
    assert page.ctx.mixer.source("wind").current_gain == pytest.approx(page._log_gain(0.6))


def test_ambient_fades_on_start_pause_resume_stop_and_close(qapp) -> None:
    class Event:
        def __init__(self) -> None:
            self.accepted = False

        def accept(self) -> None:
            self.accepted = True

    ctx = FakeCtx()
    ctx.engine.running = False
    page = AmbientPage(ctx)
    page.limit_edit.setText("0")
    page.always_low_check.setChecked(False)
    for slider in page.sliders.values():
        slider.setValue(40)
    ctx.engine.running = True

    page._start_session()
    assert page._fade_timer.isActive()
    _advance(page)
    assert ctx.mixer.source("rain").current_gain == pytest.approx(page._log_gain(0.4))
    assert ctx.play_count == 1

    page._toggle_pause()
    assert page._fade_timer.isActive()
    _advance(page)
    assert ctx.stop_count == 1
    assert all(ctx.mixer.source(sid).current_gain == 0.0 for sid, _ in page.sliders.items())

    page._toggle_pause()
    assert page._fade_timer.isActive()
    _advance(page)
    assert ctx.play_count == 2
    assert ctx.mixer.source("rain").current_gain == pytest.approx(page._log_gain(0.4))

    page._stop_session()
    assert page._fade_timer.isActive()
    _advance(page)
    assert ctx.stop_count == 2
    assert len(page._history) == 1
    assert not page._timer.isActive()

    page._start_session()
    _advance(page)
    event = Event()
    page.closeEvent(event)
    assert page._fade_timer.isActive()
    _advance(page)
    assert event.accepted is True
    assert ctx.stop_count == 3


def test_ambient_notifications_can_be_disabled_and_show_message(qapp, monkeypatch) -> None:
    from PySide6.QtWidgets import QApplication

    beeps: list[int] = []
    monkeypatch.setattr(QApplication, "beep", staticmethod(lambda: beeps.append(1)))
    page = AmbientPage(FakeCtx())
    page.lbl_status.setText("Listo")
    page.notif_check.setChecked(False)
    page._notify("No debe sonar")
    assert beeps == []
    assert page.lbl_status.text() == "Listo"

    page.notif_check.setChecked(True)
    page._notify("Descanso recomendado")
    assert beeps == [1]
    assert page.lbl_status.text() == "Descanso recomendado"


def test_ambient_export_errors_show_warning(qapp, monkeypatch, tmp_path) -> None:
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    warnings: list[tuple[str, str]] = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        staticmethod(lambda _parent, title, text: warnings.append((title, text))),
    )
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        staticmethod(lambda *_a, **_k: (str(tmp_path / "salida.wav"), "WAV (*.wav)")),
    )
    page = AmbientPage(FakeCtx())

    def fail(_path: str) -> None:
        raise RuntimeError("sin audio")

    page.ctx.export_wav = fail  # type: ignore[method-assign]
    page._export_mix()
    assert warnings and warnings[0][0] == "Exportar"
    assert "sin audio" in warnings[0][1]


def test_ambient_start_sleep_uses_preset_and_break(qapp) -> None:
    ctx = FakeCtx()
    page = AmbientPage(ctx)
    page.start_sleep(5, 10)

    assert page._sleep_mode is True
    assert page._remaining == 300
    assert page._break_at == 600
    assert page._timer is not None and page._timer.isActive()

    _advance(page)
    for sid, _ in page.sliders.items():
        assert page.ctx.mixer.source(sid).current_gain == pytest.approx(
            page._log_gain(PRESETS["Sueño"][sid])
        )
    assert ctx.play_count == 1


def test_ambient_sleep_pause_resume_and_stop(qapp) -> None:
    ctx = FakeCtx()
    page = AmbientPage(ctx)
    page.start_sleep(2, 0)
    _advance(page)

    page.pause_sleep()
    assert page._paused is True
    _advance(page)
    assert ctx.stop_count == 1

    page.resume_sleep()
    assert page._paused is False
    _advance(page)
    assert ctx.play_count == 2

    page.stop_sleep()
    _advance(page)
    assert page._session_started is None
    assert len(page._history) == 1
