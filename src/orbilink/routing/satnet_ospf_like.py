"""B8: SATNET-OSPF-like (engineering approximation, not a reproduction of the paper).

Planned link switches are precomputed on board from the forecast and never flooded.
Unplanned events are detected faster than the shared model (BFD-like probes every
``hello_interval_s`` with ``detect_down_delay_s``), and the deviation is flooded
globally. Link metrics stay static per orbit step: remote weights are always w~,
no dynamic weight is ever announced.

Checkable differences from B5: zero weight records, a shorter detection delay and
a higher HELLO rate, all paid for in control traffic.
"""

from __future__ import annotations

from dataclasses import dataclass

from orbilink.routing.predictive_ls import PredictiveLinkStateProtocol, PredictiveLsParams


@dataclass(frozen=True)
class SatnetParams(PredictiveLsParams):
    announce_weights: bool = False
    weight_threshold_s: float | None = None
    weight_period_s: float | None = None
    detect_down_delay_s: float | None = 0.05
    hello_interval_s: float | None = 0.2

    def __post_init__(self) -> None:
        if self.announce_weights:
            raise ValueError("SATNET-OSPF-like keeps static metrics; announce_weights must be false")


class SatnetOspfLikeProtocol(PredictiveLinkStateProtocol):
    protocol_name = "satnet_ospf_like"
    Params = SatnetParams
