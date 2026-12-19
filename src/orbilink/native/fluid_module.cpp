// pybind11 entry for the optional background-queue backend.
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <vector>

extern "C" void fluid_step(double rate_bps, double capacity_bps, double queue_bits, double buffer_bits, double dt_s,
                           double* arrived, double* served, double* dropped, double* queue_next);
extern "C" void fluid_steps(int n, const double* rate, const double* capacity, const double* queue, const double* buffer,
                            const double* dt, double* arrived, double* served, double* dropped, double* queue_next);

namespace py = pybind11;

static py::tuple one_step(double rate, double capacity, double queue, double buffer, double dt) {
    double arrived = 0.0, served = 0.0, dropped = 0.0, next = 0.0;
    fluid_step(rate, capacity, queue, buffer, dt, &arrived, &served, &dropped, &next);
    return py::make_tuple(arrived, served, dropped, next);
}

static py::tuple many_steps(const std::vector<double>& rate, const std::vector<double>& capacity, const std::vector<double>& queue,
                            const std::vector<double>& buffer, const std::vector<double>& dt) {
    int n = static_cast<int>(rate.size());
    std::vector<double> arrived(n), served(n), dropped(n), next(n);
    fluid_steps(n, rate.data(), capacity.data(), queue.data(), buffer.data(), dt.data(), arrived.data(), served.data(), dropped.data(), next.data());
    return py::make_tuple(arrived, served, dropped, next);
}

PYBIND11_MODULE(_fluid, m) {
    m.def("fluid_step", &one_step);
    m.def("fluid_steps", &many_steps);
}
