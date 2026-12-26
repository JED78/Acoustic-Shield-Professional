from __future__ import annotations

import json
import math
import struct
import wave

import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox

from src.audio_analyzer import validate_derived_profile
from src.profiles import ProfileManager
from src.ui.dialogs.derive_dialog import DeriveProfileDialog
from src.ui.dialogs.profiles_dialog import ProfilesDialog
from src.ui.main_window import MainWindow


class FakeCtx:
    def __init__(self) -> None:
        self.profiles = ProfileManager()
        self.applied: list = []
        self.saves = 0

    def apply_profile(self, profile) -> None:
        self.applied.append(profile)

    def save_profiles(self) -> None:
        self.saves += 1


def _fill_new(dlg: ProfilesDialog, name: str = "Nuevo") -> None:
    dlg._new()
    dlg.txt_name.setText(name)
    dlg.txt_desc.setText("Descripción")
    dlg.txt_category.setText("Test")
    dlg.txt_tags.setText("a, b")
    dlg.spin_duration.setValue(60)
    dlg.txt_sources.setText("white")
    dlg.txt_proportions.setText('{"white": 1.0}')
    dlg.txt_eq.setText("{}")
    dlg.txt_dsp.setPlainText("{}")
    dlg.chk_favorite.setChecked(False)


def test_profiles_dialog_crud_apply_and_persist(qapp, monkeypatch) -> None:
    ctx = FakeCtx()
    dlg = ProfilesDialog(ctx, None, ctx.profiles)

    _fill_new(dlg, "Nuevo")
    assert dlg._save_current() is not None
    assert dlg._editing_id is not None
    created = ctx.profiles.get(dlg._editing_id)
    assert created is not None
    assert created.name == "Nuevo"
    assert created.sources == ["white"]
    assert created.proportions == {"white": 1.0}
    assert ctx.saves == 1

    dlg._load(created)
    dlg.txt_name.setText("Renombrado")
    assert dlg._save_current() is not None
    assert ctx.profiles.get(created.id).name == "Renombrado"
    assert len(ctx.profiles.all()) == 1

    dlg._load(created)
    dlg.txt_name.setText("Aplicado")
    dlg.btn_apply.click()
    assert len(ctx.applied) == 1
    assert ctx.applied[0].name == "Aplicado"
    assert dlg._editing_id == created.id

    before = len(ctx.profiles.all())
    dlg._load(created)
    dlg._duplicate()
    assert len(ctx.profiles.all()) == before + 1
    assert ctx.saves >= 2

    monkeypatch.setattr(
        QMessageBox,
        "question",
        staticmethod(lambda *_args, **_kwargs: QMessageBox.StandardButton.Yes),
    )
    dlg._load(created)
    dlg._delete()
    assert ctx.profiles.get(created.id) is None


def test_profiles_dialog_rejects_invalid_import(qapp, monkeypatch, tmp_path) -> None:
    ctx = FakeCtx()
    dlg = ProfilesDialog(ctx, None, ctx.profiles)
    bad = tmp_path / "bad.json"
    bad.write_text(
        json.dumps([{"id": "bad", "name": "", "sources": ["nope"], "proportions": {}}]),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileName",
        staticmethod(lambda *_args, **_kwargs: (str(bad), "")),
    )
    warnings: list[str] = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        staticmethod(lambda *_args, **_kwargs: warnings.append(" ".join(str(a) for a in _args))),
    )

    dlg._import()
    assert warnings
    assert len(ctx.profiles.all()) == 0


def _write_wav(path, seconds: float = 1.0) -> None:
    sample_rate = 44100
    frames = bytearray()
    for i in range(int(sample_rate * seconds)):
        value = int(0.2 * 32767 * math.sin(2 * math.pi * 440 * i / sample_rate))
        frames.extend(struct.pack("<h", value))
    with wave.open(str(path), "wb") as fh:
        fh.setnchannels(1)
        fh.setsampwidth(2)
        fh.setframerate(sample_rate)
        fh.writeframes(frames)


def test_derive_profile_dialog_creates_and_applies(qapp, tmp_path) -> None:
    path = tmp_path / "tono.wav"
    _write_wav(path)
    ctx = FakeCtx()

    dlg = DeriveProfileDialog(ctx, None, str(path))
    assert dlg.profile is not None
    dlg.txt_name.setText("Derivado test")
    dlg.btn_create_only.click()
    assert len(ctx.profiles.all()) == 1
    profile = ctx.profiles.all()[0]
    assert profile.name == "Derivado test"
    assert profile.sources
    assert abs(sum(profile.proportions.values()) - 1.0) < 1e-6
    assert validate_derived_profile(profile) == []
    assert ctx.saves == 1

    dlg2 = DeriveProfileDialog(ctx, None, str(path))
    dlg2.txt_name.setText("Derivado aplicado")
    dlg2.btn_create.click()
    assert ctx.applied
    assert ctx.applied[-1].name == "Derivado aplicado"


def test_apply_profile_updates_eq_and_mixer() -> None:
    class FakeEngine:
        def __init__(self) -> None:
            self.eq: list[tuple[float, float]] | None = None
            self.running = False

        def set_eq(self, bands) -> None:
            self.eq = list(bands)

        def set_mixer(self, mixer) -> None:
            self.mixer = mixer

    class FakeMixer:
        def __init__(self) -> None:
            self.sources: dict[str, float] = {}

        def source(self, source_id: str):
            outer = self

            class State:
                pass

            state = State()
            state.current_gain = outer.sources.get(source_id, 0.0)
            return state

        def add_source(self, source_id: str, intensity: float = 0.0, enabled: bool = True) -> None:
            self.sources[source_id] = intensity

        def set_source_intensity(self, source_id: str, value: float) -> None:
            self.sources[source_id] = value

        def set_source_enabled(self, source_id: str, value: bool) -> None:
            self.sources[source_id] = self.sources.get(source_id, 0.0) if value else 0.0

    class Ctx:
        def __init__(self) -> None:
            self.engine = FakeEngine()
            self.mixer = FakeMixer()
            self._eq: list[tuple[float, float]] = []
            self._profile_name = "—"
            self._level = 0.3

        def set_mixer_source(self, source_id: str, intensity: float) -> None:
            self.mixer.set_source_intensity(source_id, intensity)

        def play_mixer(self) -> None:
            self.engine.running = True
            self.engine.set_mixer(self.mixer)

        def set_eq(self, bands) -> None:
            self._eq = [(float(f), float(g)) for f, g in bands]
            self.engine.set_eq(self._eq)

    ctx = Ctx()
    profile = type(
        "P",
        (),
        {
            "name": "Test",
            "eq": {"1000": 2.0},
            "proportions": {"white": 1.0},
        },
    )()
    MainWindow.apply_profile(ctx, profile)
    assert ctx._eq == [(1000.0, 2.0)]
    assert ctx.engine.eq == [(1000.0, 2.0)]
    assert ctx.mixer.sources["white"] == 1.0