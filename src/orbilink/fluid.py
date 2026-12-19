"""Background-queue integration for the hybrid traffic model.

The Python functions are the reference. ``backend: cpp`` calls the optional
``orbilink._fluid`` extension and refuses to fall back if it is missing.
"""

from __future__ import annotations

# Counts real queue steps so a test can prove the selected backend ran.
FLUID_STEPS = 0
FLUID_CPP_STEPS = 0


def fluid_step(rate_bps: float, capacity_bps: float, queue_bits: float, buffer_bits: float, dt_s: float) -> tuple[float, float, float, float]:
    """Advance one constant-rate background queue by ``dt_s``.

    Returns ``(arrived, served, dropped, queue_next)`` in bits.
    """
    global FLUID_STEPS
    FLUID_STEPS += 1
    arrived = rate_bps * dt_s
    served = min(queue_bits + arrived, max(0.0, capacity_bps) * dt_s)
    dropped = max(0.0, queue_bits + arrived - served - buffer_bits)
    queue_next = queue_bits + arrived - served - dropped
    return arrived, served, dropped, queue_next


def fluid_steps(rate, capacity, queue, buffer, dt) -> tuple:
    """Advance many independent background queues in one call."""
    out = [fluid_step(float(r), float(c), float(q), float(b), float(d)) for r, c, q, b, d in zip(rate, capacity, queue, buffer, dt)]
    if not out:
        return (), (), (), ()

    arrived, served, dropped, nxt = zip(*out)
    return arrived, served, dropped, nxt


def require_cpp() -> None:
    try:
        from orbilink import _fluid  # noqa: F401
    except ImportError as exc:
        raise RuntimeError("backend cpp was requested but orbilink._fluid is not built") from exc


def fluid_step_cpp(rate_bps: float, capacity_bps: float, queue_bits: float, buffer_bits: float, dt_s: float) -> tuple[float, float, float, float]:
    global FLUID_CPP_STEPS
    require_cpp()
    from orbilink import _fluid

    FLUID_CPP_STEPS += 1
    return tuple(_fluid.fluid_step(rate_bps, capacity_bps, queue_bits, buffer_bits, dt_s))


def fluid_steps_cpp(rate, capacity, queue, buffer, dt) -> tuple:
    global FLUID_CPP_STEPS
    require_cpp()
    from orbilink import _fluid

    FLUID_CPP_STEPS += len(rate)
    return tuple(_fluid.fluid_steps(list(rate), list(capacity), list(queue), list(buffer), list(dt)))
