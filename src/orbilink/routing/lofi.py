"""B6: LoFi-like (engineering approximation; the LoFi paper text is not in this repository).

Forecast topology as in B5. Load/cost updates of an owned ISL are absolute weights
sent only when they move more than ``weight_threshold_s`` and only within
``weight_hop_limit`` hops of the owner (limited flooding radius); there is no periodic
weight refresh. Unplanned unavailability is flooded globally: this global part is our
modification for comparability and may differ from the original LoFi design.
Nodes outside the radius route on w~.
"""

from __future__ import annotations

from dataclasses import dataclass

from orbilink.routing.predictive_ls import PredictiveLinkStateProtocol, PredictiveLsParams


@dataclass(frozen=True)
class LofiParams(PredictiveLsParams):
    weight_threshold_s: float | None = 0.005
    weight_period_s: float | None = None
    weight_hop_limit: int | None = 2

    def __post_init__(self) -> None:
        if self.weight_hop_limit is None or self.weight_hop_limit < 1:
            raise ValueError("LoFi-like needs a finite weight_hop_limit >= 1")


class LofiProtocol(PredictiveLinkStateProtocol):
    protocol_name = "lofi"
    Params = LofiParams
