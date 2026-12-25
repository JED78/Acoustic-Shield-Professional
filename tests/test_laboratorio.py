from __future__ import annotations

from src.ui.pages.laboratorio import LaboratorioPage


class FakeCtx:
    research = None


def test_laboratorio_analysis_runs(qapp) -> None:
    page = LaboratorioPage(FakeCtx())
    page.spin_freq.setValue(440)
    page.spin_duration.setValue(0.5)
    page.cmb_eq.setCurrentText("Alta")
    page.cmb_mask.setCurrentText("Banda 300–3000")
    page._analyze()
    text = page.txt_analysis.toPlainText()
    assert "Análisis de audio propio" in text
    assert "RMS:" in text
    assert "Frecuencia dominante:" in text
