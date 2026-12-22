"""O1/O2: Orbi.link, forecast on board plus flooded residuals of owned ISLs.

Owner side, for every owned ISL at every local measurement:

    da = a - a~  in {-1, 0, +1}             dw = w - w~ (live ISL only)

* any change of ``da`` against the last announced value is sent at once, without a
  weight threshold; a failure is announced even though it has no weight;
* ``dw`` is sent when |dw - dw_last_announced| > theta (strictly), or when the last
  weight announcement is older than ``period_s`` (T_w = T);
* a live ISL or a standing deviation is re-confirmed at least every ``avail_period_s``
  (T_a, equal to T by default);
* if w~ is undefined (C~ = 0) the absolute weight is sent in a separate field kind;
* a new prediction interval (planned switch) resets both residuals; the owner then
  re-announces a live ISL's residual (including a zero) and any persisting mismatch.

Receiver side: a record applies only to the same edge, the same prediction interval
and the same model version, and only until ``expiry_factor * period_s``:

    a^ = clip(a~ + da, 0, 1),     w^ = max(w~ + dw, d~ / c)

The lower bound d~/c (physical propagation floor) is stricter than the article's
max{0, .}; every clamp is counted. Without a valid record the forecast is used.

The threshold is a policy: ``FixedThreshold`` (O1) or ``AdaptiveThreshold`` (O2).
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

from orbilink.config import ConfigError
from orbilink.control.lsdb import EdgeLsdb
from orbilink.control.messages import MSG_ORBI, WEIGHT_ABSOLUTE, WEIGHT_NONE, WEIGHT_RESIDUAL, EdgeEntry, FloodMessage
from orbilink.control.timers import TIMER_FEATURES, TIMER_WEIGHT
from orbilink.orbit import SPEED_OF_LIGHT_M_S
from orbilink.routing.base import RoutingProtocol


@dataclass(frozen=True)
class OrbiLinkParams:
    period_s: float = 5.0
    avail_period_s: float | None = None
    expiry_factor: float = 3.0
    hop_limit: int | None = None
    confirm_live_availability: bool = True
    threshold: dict = field(default_factory=lambda: {"kind": "fixed", "theta_s": 0.001})


@dataclass(slots=True)
class _OwnEdge:
    interval: int = -1
    da: int = 0
    t_avail: float = -math.inf
    weight_kind: int = WEIGHT_NONE
    value: float = 0.0
    t_weight: float = -math.inf


class OrbiLinkProtocol(RoutingProtocol):
    protocol_name = "orbilink"
    uses_forecast = True
    Params = OrbiLinkParams

    def __init__(self, view, method, flooding) -> None:
        super().__init__(view, method, flooding)
        self.table = EdgeLsdb()
        self.threshold = make_threshold(self.params.threshold, view)
        if isinstance(self.threshold, (DualAdaptiveThreshold, ScaledForecastThreshold)):
            self.threshold._protocol = self
        self.avail_period_s = self.params.avail_period_s or self.params.period_s
        self.expiry_s = self.params.expiry_factor * max(self.params.period_s, self.avail_period_s)
        self._own = {e: _OwnEdge() for e in view.own_edges}
        self._rel_residual = {e: 0.0 for e in view.own_edges}
        self._clamped: set = set()

    def on_init(self) -> None:
        self.threshold.start(self)
        self.on_local_observation(list(self.view.own_edges), "init")

    def on_local_observation(self, edges: list[int], reason: str) -> None:
        self.mark_dirty(edges)
        view, forecast = self.view, self.view.forecast
        now = view.now()
        entries = []
        causes = []

        for e in edges:
            st = self._own[e]
            a = 1 if view.local_up(e) else 0
            a_pred = 1 if forecast.avail(e) else 0
            da = a - a_pred
            interval = forecast.interval_id(e)

            # A planned switch resets both residuals on every node, the owner included.
            new_interval = st.interval != interval
            if new_interval:
                st.interval = interval
                st.da = 0
                st.weight_kind = WEIGHT_NONE
                st.value = 0.0

            # Availability: any change of da, a mismatch in a new interval, or the T_a confirmation.
            da_changed = da != st.da
            interval_send = new_interval and (da != 0 or a == 1) and st.t_avail > -math.inf
            if self.params.confirm_live_availability:
                confirm_due = (a == 1 or da != 0) and now - st.t_avail >= self.avail_period_s
            else:
                confirm_due = da != 0 and now - st.t_avail >= self.avail_period_s

            send = da_changed or interval_send or confirm_due
            moved = False
            stale = False

            # Weight residual against the last announced residual, strictly above theta.
            kind, value = self._weight_residual(e, a)
            period = self._period_s(e)
            recovered = bool(a) and st.weight_kind == WEIGHT_NONE and st.t_weight > -math.inf
            if kind != WEIGHT_NONE:
                self.threshold.observe(e, kind, value, now, new_interval, recovered=recovered)
                theta = self.threshold.value(e)
                period = self._period_s(e)
                moved = kind != st.weight_kind or abs(value - st.value) > theta
                stale = now - st.t_weight >= period
                send = send or moved or stale

            # A shorter period must move the deadline even when this observation sends nothing.
            if not send:
                if kind != WEIGHT_NONE and st.t_weight > -math.inf:
                    remain = st.t_weight + period - now
                    if remain <= 0.0:
                        send = True
                        stale = True
                    else:
                        view.set_timer(remain, (TIMER_WEIGHT, e))

                if not send:
                    continue

            if reason == "init":
                cause = "init"
            elif interval_send:
                cause = "interval"
            elif da_changed:
                cause = "avail_change"
            elif confirm_due:
                cause = "avail_confirm"
            elif moved:
                cause = "threshold"
            else:
                cause = "period"

            entries.append(EdgeEntry(e, da, kind, interval, value))
            causes.append(cause)
            st.da, st.t_avail = da, now
            st.weight_kind, st.value = kind, value
            if kind != WEIGHT_NONE:
                st.t_weight = now
                view.set_timer(period, (TIMER_WEIGHT, e))
            elif st.t_weight > -math.inf:
                # Recheck the deadline even when this observation did not send a weight.
                remain = st.t_weight + period - now
                if remain <= 0.0:
                    self.on_local_observation([e], "period")
                else:
                    view.set_timer(remain, (TIMER_WEIGHT, e))

        if entries:
            msg = FloodMessage(MSG_ORBI, view.node, view.epoch, self.next_seq(), view.model_version, 0, now, tuple(entries))
            view.count(f"origination_reason_{_primary_cause(causes)}")
            self.flooder.originate(msg, self.params.hop_limit)

    def on_control_message(self, msg: FloodMessage, in_edge: int) -> None:
        if msg.msg_type != MSG_ORBI:
            return

        # Records built on another catalog/model version are never applied.
        if msg.model_version != self.view.model_version:
            self.view.count("orbi_incompatible_version")
            return

        changed = self.table.install(msg, self.view.now())
        if changed:
            self.mark_dirty(changed)

    def _period_s(self, e: int) -> float:
        getter = getattr(self.threshold, "period_of", None)
        return self.params.period_s if getter is None else getter(e)

    def reschedule_weight_timers(self) -> None:
        now = self.view.now()
        for e, st in self._own.items():
            if st.t_weight <= -math.inf:
                continue

            remain = st.t_weight + self._period_s(e) - now
            if remain <= 0.0:
                self.on_local_observation([e], "period")
            else:
                self.view.set_timer(remain, (TIMER_WEIGHT, e))

    def on_timer(self, key) -> None:
        if key == TIMER_FEATURES:
            self.threshold.on_timer(self)
        elif isinstance(key, tuple) and key and key[0] == TIMER_WEIGHT:
            # T is measured from the announcement, not from the observation grid.
            if getattr(self.view, "orbi_coalesce", False):
                self._on_weight_deadline(key[1])
            else:
                self.on_local_observation([key[1]], "period")
        else:
            super().on_timer(key)

    def _on_weight_deadline(self, fired: int) -> None:
        now = self.view.now()
        due = []
        for e, st in self._own.items():
            if st.t_weight <= -math.inf:
                continue

            if now + 1e-12 >= st.t_weight + self._period_s(e):
                due.append(e)

        if fired not in due:
            due.append(fired)

        # Drop stale copies of the timers that are already due; no extra wait window.
        for e in due:
            self.view.cancel_timer((TIMER_WEIGHT, e))

        self.on_local_observation(list(self.view.own_edges), "period")

    def info_times(self, e: int) -> tuple[float | None, float | None]:
        rec = self._valid_record(e)
        if rec is None:
            return None, None

        return rec.t_gen, rec.t_gen if rec.entry.weight_kind != WEIGHT_NONE else None

    def _remote_estimate(self, e: int) -> float | None:
        forecast = self.view.forecast
        rec = self._valid_record(e)

        # a^ = clip(a~ + da, 0, 1).
        a_pred = 1 if forecast.avail(e) else 0
        da = rec.entry.avail if rec is not None else 0
        if min(1, max(0, a_pred + da)) == 0:
            return None

        # w^ = w~ + dw, or the absolute exception, or w~ without a record.
        w_pred = forecast.weight(e)
        if rec is not None and rec.entry.weight_kind == WEIGHT_ABSOLUTE:
            w = rec.entry.value
        elif rec is not None and rec.entry.weight_kind == WEIGHT_RESIDUAL and w_pred is not None:
            w = w_pred + rec.entry.value
        else:
            w = w_pred

        floor = forecast.distance(e) / SPEED_OF_LIGHT_M_S
        if w is None:
            self.view.count_once(("weight_fallback", e, rec.seq if rec else -1, forecast.step), "orbi_weight_fallback")
            return floor + self.view.processing_s

        if w < floor:
            self.view.count_once(("weight_clamp", e, rec.seq if rec else -1, forecast.step), "orbi_weight_clamped")
            return floor

        return w

    def _valid_record(self, e: int):
        rec = self.table.get(e)
        if rec is None:
            return None

        # Same prediction interval and not expired; otherwise the forecast stands.
        if rec.entry.interval_id != self.view.forecast.interval_id(e):
            return None

        if self.view.now() - rec.t_gen > self.expiry_s:
            return None

        return rec

    def _weight_residual(self, e: int, a: int) -> tuple[int, float]:
        if not a:
            return WEIGHT_NONE, 0.0

        w = self.view.measured_weight(e)
        if w is None:
            return WEIGHT_NONE, 0.0

        # No defined w~ (C~ = 0): send the absolute value as an explicit exception.
        w_pred = self.view.forecast.weight(e)
        if w_pred is None:
            return WEIGHT_ABSOLUTE, w

        dw = w - w_pred
        self._rel_residual[e] = abs(dw) / w_pred
        return WEIGHT_RESIDUAL, dw

    def _state_bytes(self) -> int:
        return self.table.size_bytes() + 40 * len(self._own)


class FixedThreshold:
    """O1: theta is a constant in seconds."""

    def __init__(self, theta_s: float) -> None:
        if theta_s < 0.0:
            raise ConfigError("theta_s must be >= 0")

        self.theta_s = theta_s

    def start(self, protocol: OrbiLinkProtocol) -> None:
        pass

    def value(self, e: int) -> float:
        return self.theta_s

    def on_timer(self, protocol: OrbiLinkProtocol) -> None:
        pass

    def observe(self, e: int, kind: int, value: float, now: float, new_interval: bool, recovered: bool = False) -> None:
        pass


class AdaptiveThreshold:
    """O2: theta = clip(theta0 / (1 + alpha*u + beta*v + gamma*e), theta_min, theta_max).

    Features, all local to the owner and recomputed every ``feature_interval_s``:
      u: EMA of own transmit backlog / buffer size, in [0, 1];
      v: share of destinations whose current first hop is this ISL, from the node's own
         routing tree (no extra SPF), in [0, 1];
      e: EMA of |dw| / w~ from own measurements, clipped to [0, 1].
    EMA weight per update is 1 - exp(-dt / ema_tau_s). With ``max_step_ratio`` theta
    may change at most by that factor per update. Availability is never delayed.
    """

    def __init__(self, theta0_s: float, alpha: float, beta: float, gamma: float, theta_min_s: float, theta_max_s: float,
                 feature_interval_s: float = 1.0, ema_tau_s: float = 5.0, max_step_ratio: float | None = None) -> None:
        if min(alpha, beta, gamma) < 0.0:
            raise ConfigError("adaptive threshold coefficients must be non-negative")

        if not 0.0 <= theta_min_s <= theta_max_s:
            raise ConfigError("need 0 <= theta_min_s <= theta_max_s")

        self.theta0_s = theta0_s
        self.alpha = alpha
        self.beta = beta
        self.gamma = gamma
        self.theta_min_s = theta_min_s
        self.theta_max_s = theta_max_s
        self.feature_interval_s = feature_interval_s
        self.ema_tau_s = ema_tau_s
        self.max_step_ratio = max_step_ratio
        self.features: dict[int, list[float]] = {}
        self.theta: dict[int, float] = {}

    def start(self, protocol: OrbiLinkProtocol) -> None:
        for e in protocol.view.own_edges:
            self.features[e] = [0.0, 0.0, 0.0]
            self.theta[e] = self.formula(0.0, 0.0, 0.0)

        protocol.view.set_timer(self.feature_interval_s, TIMER_FEATURES)

    def value(self, e: int) -> float:
        return self.theta[e]

    def formula(self, u: float, v: float, e_unc: float) -> float:
        raw = self.theta0_s / (1.0 + self.alpha * u + self.beta * v + self.gamma * e_unc)
        return min(self.theta_max_s, max(self.theta_min_s, raw))

    def on_timer(self, protocol: OrbiLinkProtocol) -> None:
        started = time.perf_counter()
        view = protocol.view
        weight = 1.0 - math.exp(-self.feature_interval_s / self.ema_tau_s)

        # Importance from the node's current routing tree, counted once for all own edges.
        first_hop_share = {e: 0 for e in view.own_edges}
        if protocol._spf is not None:
            for dst, e in enumerate(protocol._spf.first_edge):
                if e in first_hop_share and dst != view.node:
                    first_hop_share[e] += 1

        # Update the three EMAs and the threshold of every owned ISL.
        for e in view.own_edges:
            u_raw = min(1.0, view.queue_bits(e) / view.buffer_bits)
            v_raw = first_hop_share[e] / max(1, view.num_nodes - 1)
            e_raw = min(1.0, protocol._rel_residual.get(e, 0.0))
            feats = self.features[e]
            feats[0] += weight * (u_raw - feats[0])
            feats[1] += weight * (v_raw - feats[1])
            feats[2] += weight * (e_raw - feats[2])

            theta = self.formula(*feats)
            if self.max_step_ratio is not None:
                prev = self.theta[e]
                theta = min(prev * self.max_step_ratio, max(prev / self.max_step_ratio, theta))

            self.theta[e] = theta

        view.record_time("threshold_update_s", time.perf_counter() - started)
        view.set_timer(self.feature_interval_s, TIMER_FEATURES)

    def observe(self, e: int, kind: int, value: float, now: float, new_interval: bool, recovered: bool = False) -> None:
        pass


class ScaledForecastThreshold:
    """O3 Exp3: θ_e = clip(θ0 · w_pred / w_ref, 0, 3θ0). Fixed period, no residual-speed EMA."""

    def __init__(self, theta0_s: float, w_ref_s: float, theta_max_s: float | None = None,
                 period0_s: float | None = None, theta_min_s: float = 0.0) -> None:
        if theta0_s < 0.0:
            raise ConfigError("theta0_s must be >= 0")

        if w_ref_s <= 0.0:
            raise ConfigError("w_ref_s must be positive")

        self.theta0_s = theta0_s
        self.w_ref_s = w_ref_s
        self.theta_min_s = theta_min_s
        self.theta_max_s = 3.0 * theta0_s if theta_max_s is None else theta_max_s
        self.period0_s = period0_s
        self.theta: dict[int, float] = {}
        self.period: dict[int, float] = {}
        self._protocol = None

    def start(self, protocol: OrbiLinkProtocol) -> None:
        self._protocol = protocol
        period = self.period0_s if self.period0_s is not None else protocol.params.period_s
        for e in protocol.view.own_edges:
            self.theta[e] = self._theta_of(e, protocol)
            self.period[e] = period

    def value(self, e: int) -> float:
        if self._protocol is not None:
            self.theta[e] = self._theta_of(e, self._protocol)

        return self.theta.get(e, self.theta0_s)

    def period_of(self, e: int) -> float:
        if self.period0_s is not None:
            return self.period0_s

        protocol = self._protocol
        return protocol.params.period_s if protocol is not None else 0.0

    def observe(self, e: int, kind: int, value: float, now: float, new_interval: bool, recovered: bool = False) -> None:
        if self._protocol is not None:
            self.theta[e] = self._theta_of(e, self._protocol)

    def on_timer(self, protocol: OrbiLinkProtocol) -> None:
        pass

    def _theta_of(self, e: int, protocol: OrbiLinkProtocol) -> float:
        w_pred = protocol.view.forecast.weight(e)
        if w_pred is None or w_pred <= 0.0:
            return self.theta0_s

        raw = self.theta0_s * w_pred / self.w_ref_s
        return min(self.theta_max_s, max(self.theta_min_s, raw))


class DualAdaptiveThreshold(AdaptiveThreshold):
    """O3: O2 threshold scaled by the forecast weight, plus a residual-speed period."""

    def __init__(self, theta0_s: float, alpha: float, beta: float, gamma: float, theta_min_s: float, theta_max_s: float,
                 period0_s: float, w_ref_s: float, feature_interval_s: float = 1.0, ema_tau_s: float = 5.0,
                 max_step_ratio: float | None = None, period_min_s: float = 0.5) -> None:
        super().__init__(theta0_s, alpha, beta, gamma, theta_min_s, theta_max_s, feature_interval_s, ema_tau_s, max_step_ratio)
        if w_ref_s <= 0.0:
            raise ConfigError("w_ref_s must be positive")

        if period0_s <= 0.0:
            raise ConfigError("period0_s must be positive")

        self.period0_s = period0_s
        self.w_ref_s = w_ref_s
        self.period_min_s = period_min_s
        self.period: dict[int, float] = {}
        self.speed: dict[int, float] = {}
        self._residual: dict[int, float] = {}
        self._residual_t: dict[int, float] = {}
        self._kind: dict[int, int] = {}
        self.no_period_range = period0_s <= period_min_s

    def start(self, protocol: OrbiLinkProtocol) -> None:
        super().start(protocol)
        for e in protocol.view.own_edges:
            self.period[e] = self.period0_s
            self.speed[e] = 0.0
            self._residual_t[e] = -math.inf
            if self.no_period_range:
                protocol.view.count("o3_no_period_range")

    def period_of(self, e: int) -> float:
        return self.period.get(e, self.period0_s)

    def observe(self, e: int, kind: int, value: float, now: float, new_interval: bool, recovered: bool = False) -> None:
        # Reset the speed history when the prediction interval, weight type or ISL recovery changes.
        if new_interval or recovered or self._kind.get(e) not in (None, kind):
            self.speed[e] = 0.0
            self._residual_t[e] = -math.inf
            self.period[e] = self.period0_s

        self._kind[e] = kind
        prev_t = self._residual_t.get(e, -math.inf)
        if prev_t == now:
            return

        if prev_t > -math.inf and now > prev_t:
            sample = abs(value - self._residual[e]) / (now - prev_t)
            weight = 1.0 - math.exp(-(now - prev_t) / self.ema_tau_s)
            self.speed[e] = self.speed.get(e, 0.0) + weight * (sample - self.speed.get(e, 0.0))

        self._residual[e] = value
        self._residual_t[e] = now
        self._refresh_edge(e)

    def on_timer(self, protocol: OrbiLinkProtocol) -> None:
        super().on_timer(protocol)
        for e in protocol.view.own_edges:
            self._refresh_edge(e, protocol)

        protocol.reschedule_weight_timers()

    def _refresh_edge(self, e: int, protocol: OrbiLinkProtocol | None = None) -> None:
        protocol = protocol or getattr(self, "_protocol", None)
        if protocol is None:
            return

        view = protocol.view
        w_pred = view.forecast.weight(e)
        feats = self.features.get(e, [0.0, 0.0, 0.0])
        if self.theta0_s == 0.0:
            self.theta[e] = 0.0
            self.period[e] = self.period0_s
            return

        if w_pred is None or w_pred <= 0.0:
            self.theta[e] = self.theta0_s
            self.period[e] = self.period0_s
            return

        scale = (w_pred / self.w_ref_s) / (1.0 + self.alpha * feats[0] + self.beta * feats[1] + self.gamma * feats[2])
        self.theta[e] = min(self.theta_max_s, max(self.theta_min_s, self.theta0_s * scale))
        denom = self.theta0_s / self.period0_s + self.speed.get(e, 0.0)
        raw = self.theta[e] / denom if denom > 0.0 else self.period0_s
        self.period[e] = min(self.period0_s, max(self.period_min_s, raw))

    def start_protocol(self, protocol: OrbiLinkProtocol) -> None:
        self._protocol = protocol
        self.start(protocol)


_CAUSE_ORDER = ("init", "interval", "avail_change", "avail_confirm", "threshold", "period")


def _primary_cause(causes: list[str]) -> str:
    rank = {name: i for i, name in enumerate(_CAUSE_ORDER)}
    return min(causes, key=lambda name: rank.get(name, len(rank)))


def make_threshold(spec: dict, view=None):
    spec = dict(spec)
    kind = spec.pop("kind", None)
    if kind == "fixed":
        return FixedThreshold(**spec)

    if kind == "adaptive":
        return AdaptiveThreshold(**spec)

    if kind == "scaled":
        return ScaledForecastThreshold(**spec)

    if kind == "dual":
        return DualAdaptiveThreshold(**spec)

    raise ConfigError(f"threshold kind must be 'fixed', 'adaptive', 'scaled' or 'dual', got {kind!r}")
