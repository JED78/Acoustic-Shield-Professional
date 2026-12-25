"""Exportación de espectrograma/histograma a imagen."""

from __future__ import annotations


def export_spectrogram_image(hist, path: str, title: str = "Acoustic Shield") -> bool:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(8, 5))
        ax.imshow(hist, aspect="auto", origin="lower")
        ax.set_title(title)
        ax.set_xlabel("Tiempo / bins")
        ax.set_ylabel("Frecuencia")
        fig.tight_layout()
        fig.savefig(path, dpi=100)
        plt.close(fig)
        return True
    except Exception:
        return False
