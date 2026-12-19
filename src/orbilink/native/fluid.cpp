// Optional C++17 background-queue step. No fast-math. Built only when a compiler is present.
#include <algorithm>
#include <vector>

extern "C" void fluid_step(double rate_bps, double capacity_bps, double queue_bits, double buffer_bits, double dt_s,
                           double* arrived, double* served, double* dropped, double* queue_next) {
    *arrived = rate_bps * dt_s;
    double offered = queue_bits + *arrived;
    double room = std::max(0.0, capacity_bps) * dt_s;
    *served = std::min(offered, room);
    *dropped = std::max(0.0, offered - *served - buffer_bits);
    *queue_next = offered - *served - *dropped;
}

extern "C" void fluid_steps(int n, const double* rate, const double* capacity, const double* queue, const double* buffer,
                            const double* dt, double* arrived, double* served, double* dropped, double* queue_next) {
    for (int i = 0; i < n; ++i) {
        fluid_step(rate[i], capacity[i], queue[i], buffer[i], dt[i], arrived + i, served + i, dropped + i, queue_next + i);
    }
}
