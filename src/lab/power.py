"""Cálculo de potencia/energía por sesión."""

from __future__ import annotations


def total_energy_joules(pulse_count: int, pulse_width_us: float, power_w: float = 1500.0) -> float:
    return pulse_count * (pulse_width_us * 1e-6) * power_w


def per_pulse_joules(pulse_width_us: float, power_w: float = 1500.0) -> float:
    return pulse_width_us * 1e-6 * power_w
