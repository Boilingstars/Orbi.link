"""Routing methods. ``protocol_class`` maps the ``protocol`` name used in protocols.yaml to a class."""

from __future__ import annotations


def protocol_class(name: str):
    from orbilink.routing.distance_spf import DistanceSpfProtocol
    from orbilink.routing.link_state import LinkStateProtocol
    from orbilink.routing.lofi import LofiProtocol
    from orbilink.routing.min_hop import MinHopProtocol
    from orbilink.routing.oracle import OracleProtocol
    from orbilink.routing.orbilink import OrbiLinkProtocol
    from orbilink.routing.predictive_ls import PredictiveLinkStateProtocol
    from orbilink.routing.predictive_spf import PredictiveSpfProtocol
    from orbilink.routing.satnet_ospf_like import SatnetOspfLikeProtocol

    registry = {
        "min_hop": MinHopProtocol,
        "distance_spf": DistanceSpfProtocol,
        "link_state": LinkStateProtocol,
        "predictive_spf": PredictiveSpfProtocol,
        "predictive_ls": PredictiveLinkStateProtocol,
        "lofi": LofiProtocol,
        "oracle": OracleProtocol,
        "satnet_ospf_like": SatnetOspfLikeProtocol,
        "orbilink": OrbiLinkProtocol,
    }
    if name not in registry:
        raise KeyError(f"unknown protocol {name!r}; known: {sorted(registry)}")

    return registry[name]
