import numpy as np

from src.audio.conditioning import duty_cycle, zero_cross_pulse_count


def test_zero_cross_basic():
    x = np.array([0.1, -0.1, 0.1, -0.1], dtype=np.float32)
    assert zero_cross_pulse_count(x) == 3


def test_duty_cycle_zero_signal():
    x = np.zeros(1000, dtype=np.float32)
    assert duty_cycle(x, 100, 48000) == 0.0
