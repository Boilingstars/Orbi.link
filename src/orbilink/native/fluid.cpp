// Optional C++17 background-queue step. No fast-math. Built only when a compiler is present.
#include <algorithm>

extern "C" void fluid_step(double rate_bps, double capacity_bps, double queue_bits, double buffer_bits, double dt_s,
                           double* arrived, double* served, double* dropped, double* queue_next) {
    *arrived = rate_bps * dt_s;
    double offered = queue_bits + *arrived;
    double room = std::max(0.0, capacity_bps) * dt_s;
    *served = std::min(offered, room);
    *dropped = std::max(0.0, offered - *served - buffer_bits);
    *queue_next = offered - *served - *dropped;
}
