# exp3 — research

Этап: final. Влияние полезной нагрузки и радиопомех, N=48, 96 и 128, без внеплановых отказов.

Прогонов запланировано: 180; ok: 180; failed: 0; missing: 0.
Окна: warm-up / измерение / drain — см. столбцы warmup_s, measure_s, drain_s в runs.csv.

## BU0.1_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.000434 | 1.002 | 1.013 | 0.9998 | 73.58 | 120.9 | 2.564e+05 | 0.0005835 | 7.096e+07 | 1 | NA |
| B4 | 1/1 | 0.000651 | 1.001 | 1 | 1 | 73.43 | 120.4 | 7.088e+04 | 0.0001614 | 7.097e+07 | 1 | NA |
| O3 | 1/1 | 0.000651 | 1.001 | 1.003 | 1 | 73.43 | 120.5 | 2.658e+05 | 0.000605 | 7.097e+07 | 1 | NA |

## BU0.1_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0 | 1.001 | 1.009 | 0.9985 | 76.78 | 118 | 3.786e+04 | 0.0003355 | 2.743e+07 | 1 | NA |
| B4 | 1/1 | 0 | 1 | 1 | 0.9999 | 76.74 | 117.9 | 2.039e+04 | 0.0001808 | 2.747e+07 | 1 | NA |
| O3 | 1/1 | 0 | 1 | 1 | 0.9999 | 76.74 | 117.9 | 3.761e+04 | 0.0003333 | 2.747e+07 | 1 | NA |

## BU0.1_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.000651 | 1.003 | 1.022 | 0.9997 | 74.21 | 122.1 | 1.569e+05 | 0.0004779 | 6.338e+07 | 1 | NA |
| B4 | 1/1 | 0.0008681 | 1.001 | 1 | 1 | 74.12 | 121.8 | 5.3e+04 | 0.0001616 | 6.339e+07 | 1 | NA |
| O3 | 1/1 | 0.000434 | 1.001 | 1 | 1 | 74.12 | 121.8 | 1.636e+05 | 0.0004985 | 6.339e+07 | 1 | NA |

## BU0.3_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.5716 | 2.726 | 9.173 | 0.7619 | 802.1 | 1832 | 3.325e+07 | 0.02212 | 1.623e+08 | 1 | NA |
| B4 | 1/1 | 0.4503 | 2.779 | 9.254 | 0.4128 | 595 | 1760 | 7.088e+04 | 5.015e-05 | 8.795e+07 | 1 | NA |
| O3 | 1/1 | 0.449 | 2.063 | 6.439 | 0.9396 | 642.6 | 1616 | 2.079e+07 | 0.01427 | 2.002e+08 | 1 | NA |

## BU0.3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.3125 | 1.634 | 4.622 | 0.8135 | 661.8 | 1724 | 2.331e+06 | 0.005736 | 6.711e+07 | 1 | NA |
| B4 | 1/1 | 0.2674 | 1.502 | 3.859 | 0.6706 | 527.2 | 1548 | 2.039e+04 | 4.792e-05 | 5.532e+07 | 1 | NA |
| O3 | 1/1 | 0.2248 | 1.261 | 2.186 | 0.8635 | 617.4 | 1631 | 9.734e+05 | 0.002707 | 7.123e+07 | 1 | NA |

## BU0.3_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.4794 | 2.388 | 7.888 | 0.824 | 744.2 | 1785 | 1.947e+07 | 0.01693 | 1.568e+08 | 1 | NA |
| B4 | 1/1 | 0.4395 | 2.697 | 8.44 | 0.4431 | 604.3 | 1767 | 5.3e+04 | 4.773e-05 | 8.432e+07 | 1 | NA |
| O3 | 1/1 | 0.3672 | 1.624 | 4.369 | 0.9755 | 559.9 | 1396 | 9.095e+06 | 0.008492 | 1.856e+08 | 1 | NA |

## BU0.5_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.5892 | 2.23 | 6.21 | 0.4892 | 1025 | 1919 | 6.213e+07 | 0.03288 | 1.737e+08 | 0.9998 | NA |
| B4 | 1/1 | 0.4709 | 2.873 | 8.365 | 0.1827 | 677 | 1824 | 7.088e+04 | 4.463e-05 | 6.488e+07 | 1 | NA |
| O3 | 1/1 | 0.5276 | 1.83 | 4.655 | 0.5682 | 1035 | 1918 | 5.994e+07 | 0.03059 | 2.018e+08 | 1 | NA |

## BU0.5_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.2717 | 1.224 | 2.034 | 0.5931 | 946.2 | 1884 | 4.947e+06 | 0.009483 | 8.157e+07 | 1 | NA |
| B4 | 1/1 | 0.288 | 1.564 | 3.022 | 0.297 | 730 | 1855 | 2.039e+04 | 3.762e-05 | 4.085e+07 | 1 | NA |
| O3 | 1/1 | 0.2235 | 1.153 | 1.679 | 0.6334 | 916.6 | 1871 | 3.099e+06 | 0.006223 | 8.711e+07 | 1 | NA |

## BU0.5_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.5059 | 1.957 | 5.403 | 0.5313 | 1032 | 1911 | 3.746e+07 | 0.02588 | 1.685e+08 | 1 | NA |
| B4 | 1/1 | 0.4562 | 2.88 | 8.509 | 0.2013 | 671.4 | 1827 | 5.3e+04 | 4.354e-05 | 6.385e+07 | 1 | NA |
| O3 | 1/1 | 0.4484 | 1.688 | 4.231 | 0.6251 | 1042 | 1912 | 3.418e+07 | 0.02287 | 1.983e+08 | 1 | NA |

## BU0.7_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.594 | 1.956 | 4.955 | 0.3456 | 1088 | 1934 | 7.124e+07 | 0.03537 | 1.718e+08 | 0.9997 | NA |
| B4 | 1/1 | 0.4748 | 2.777 | 7.87 | 0.1086 | 690.1 | 1833 | 7.088e+04 | 4.323e-05 | 5.4e+07 | 1 | NA |
| O3 | 1/1 | 0.5024 | 1.642 | 3.827 | 0.3823 | 1108 | 1936 | 6.99e+07 | 0.03353 | 1.901e+08 | 1 | NA |

## BU0.7_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.2654 | 1.199 | 2.001 | 0.429 | 1030 | 1912 | 5.863e+06 | 0.01055 | 8.262e+07 | 1 | NA |
| B4 | 1/1 | 0.2914 | 1.598 | 3.187 | 0.1974 | 772.3 | 1877 | 2.039e+04 | 3.638e-05 | 3.801e+07 | 1 | NA |
| O3 | 1/1 | 0.2172 | 1.124 | 1.665 | 0.4638 | 1053 | 1920 | 4.819e+06 | 0.008696 | 8.931e+07 | 1 | NA |

## BU0.7_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.5048 | 1.773 | 4.303 | 0.379 | 1093 | 1926 | 4.175e+07 | 0.02727 | 1.683e+08 | 1 | NA |
| B4 | 1/1 | 0.4599 | 2.981 | 8.347 | 0.122 | 692.8 | 1832 | 5.3e+04 | 4.216e-05 | 5.417e+07 | 1 | NA |
| O3 | 1/1 | 0.4045 | 1.44 | 3.128 | 0.4148 | 1126 | 1930 | 3.906e+07 | 0.02478 | 1.842e+08 | 1 | NA |

## BU0.9_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.5796 | 1.751 | 4.031 | 0.2697 | 1113 | 1941 | 7.394e+07 | 0.03548 | 1.724e+08 | 0.9996 | NA |
| B4 | 1/1 | 0.4696 | 3.01 | 8.112 | 0.07939 | 678 | 1822 | 7.088e+04 | 4.197e-05 | 5.076e+07 | 1 | NA |
| O3 | 1/1 | 0.4855 | 1.574 | 3.539 | 0.2881 | 1141 | 1944 | 7.294e+07 | 0.03389 | 1.842e+08 | 1 | NA |

## BU0.9_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.2409 | 1.152 | 1.78 | 0.335 | 1058 | 1926 | 6.145e+06 | 0.01068 | 8.295e+07 | 1 | NA |
| B4 | 1/1 | 0.2945 | 1.639 | 2.864 | 0.1538 | 805.2 | 1890 | 2.039e+04 | 3.57e-05 | 3.809e+07 | 1 | NA |
| O3 | 1/1 | 0.1908 | 1.101 | 1.529 | 0.3627 | 1099 | 1934 | 5.259e+06 | 0.009154 | 8.98e+07 | 1 | NA |

## BU0.9_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.4809 | 1.568 | 3.569 | 0.2972 | 1120 | 1935 | 4.292e+07 | 0.02713 | 1.697e+08 | 1 | NA |
| B4 | 1/1 | 0.4553 | 2.956 | 8.974 | 0.09039 | 692 | 1830 | 5.3e+04 | 4.07e-05 | 5.162e+07 | 1 | NA |
| O3 | 1/1 | 0.3932 | 1.352 | 2.691 | 0.312 | 1166 | 1941 | 4.054e+07 | 0.02493 | 1.782e+08 | 1 | NA |

## H0.1_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0 | 1.002 | 1.014 | 0.9996 | 71.83 | 116.4 | 2.564e+05 | 0.0005829 | 7.095e+07 | 1 | NA |
| B4 | 1/1 | 0 | 1.001 | 1.003 | 0.9997 | 71.79 | 116.1 | 7.088e+04 | 0.0001612 | 7.095e+07 | 1 | NA |
| O3 | 1/1 | 0 | 1.001 | 1.003 | 0.9997 | 71.78 | 116 | 2.658e+05 | 0.0006043 | 7.095e+07 | 1 | NA |

## H0.1_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0 | 1.001 | 1.01 | 0.9996 | 77.07 | 117.6 | 3.786e+04 | 0.0003308 | 2.746e+07 | 1 | NA |
| B4 | 1/1 | 0 | 1.001 | 1.005 | 0.9994 | 77.01 | 117.4 | 2.039e+04 | 0.0001783 | 2.746e+07 | 1 | NA |
| O3 | 1/1 | 0 | 1.001 | 1.004 | 0.9994 | 77.01 | 117.4 | 3.761e+04 | 0.0003287 | 2.746e+07 | 1 | NA |

## H0.1_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0 | 1.001 | 1.011 | 0.9998 | 72.19 | 116.5 | 1.569e+05 | 0.0004789 | 6.339e+07 | 1 | NA |
| B4 | 1/1 | 0 | 1.001 | 1.003 | 0.9998 | 72.14 | 115.7 | 5.3e+04 | 0.0001619 | 6.338e+07 | 1 | NA |
| O3 | 1/1 | 0 | 1.001 | 1.003 | 0.9998 | 72.14 | 115.8 | 1.636e+05 | 0.0004993 | 6.338e+07 | 1 | NA |

## H0.3_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.4766 | 1.808 | 5.373 | 0.9279 | 372.9 | 1218 | 9.701e+06 | 0.006426 | 1.976e+08 | 1 | NA |
| B4 | 1/1 | 0.5039 | 2.267 | 6.622 | 0.6639 | 365.6 | 1261 | 7.088e+04 | 4.43e-05 | 1.414e+08 | 1 | NA |
| O3 | 1/1 | 0.4967 | 1.693 | 4.658 | 0.9323 | 357.3 | 1210 | 8.032e+06 | 0.005401 | 1.985e+08 | 1 | NA |

## H0.3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.002821 | 1.004 | 1.019 | 0.9993 | 78.79 | 120.9 | 3.837e+04 | 0.0001117 | 8.244e+07 | 1 | NA |
| B4 | 1/1 | 0.004123 | 1.004 | 1.016 | 0.9994 | 79.19 | 122.5 | 2.039e+04 | 5.936e-05 | 8.245e+07 | 1 | NA |
| O3 | 1/1 | 0.001953 | 1.003 | 1.015 | 0.9993 | 79.01 | 121.6 | 3.761e+04 | 0.0001095 | 8.244e+07 | 1 | NA |

## H0.3_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.4108 | 1.699 | 4.731 | 0.937 | 335.5 | 1154 | 6.058e+06 | 0.005282 | 1.782e+08 | 1 | NA |
| B4 | 1/1 | 0.5156 | 2.205 | 6.43 | 0.7366 | 318.5 | 1149 | 5.3e+04 | 4.341e-05 | 1.402e+08 | 1 | NA |
| O3 | 1/1 | 0.4577 | 1.727 | 4.728 | 0.9429 | 310.3 | 1086 | 3.699e+06 | 0.003328 | 1.793e+08 | 1 | NA |

## H0.5_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.7624 | 4.101 | 12.02 | 0.7766 | 730.1 | 1769 | 4.638e+07 | 0.01816 | 2.756e+08 | 1 | NA |
| B4 | 1/1 | 0.8388 | 5.176 | 13.11 | 0.3213 | 803.9 | 1812 | 7.088e+04 | 2.831e-05 | 1.14e+08 | 1 | NA |
| O3 | 1/1 | 0.7036 | 3.59 | 11.21 | 0.7905 | 681.8 | 1744 | 3.559e+07 | 0.01438 | 2.806e+08 | 1 | NA |

## H0.5_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.5412 | 2.437 | 7.538 | 0.8858 | 593.1 | 1599 | 2.412e+06 | 0.003355 | 1.217e+08 | 1 | NA |
| B4 | 1/1 | 0.449 | 1.754 | 4.551 | 0.7638 | 334.4 | 1086 | 2.039e+04 | 2.973e-05 | 1.05e+08 | 1 | NA |
| O3 | 1/1 | 0.5139 | 2.334 | 7.162 | 0.9027 | 553.7 | 1559 | 1.384e+06 | 0.002039 | 1.24e+08 | 1 | NA |

## H0.5_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.7055 | 3.309 | 9.495 | 0.8093 | 693.7 | 1729 | 2.733e+07 | 0.01391 | 2.566e+08 | 1 | NA |
| B4 | 1/1 | 0.8188 | 5.167 | 13.88 | 0.3639 | 772.7 | 1799 | 5.3e+04 | 2.677e-05 | 1.153e+08 | 1 | NA |
| O3 | 1/1 | 0.6254 | 2.872 | 8.544 | 0.8266 | 626.2 | 1683 | 1.677e+07 | 0.008999 | 2.621e+08 | 1 | NA |

## H0.7_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8396 | 4.412 | 12.01 | 0.6312 | 910.9 | 1852 | 8.021e+07 | 0.02528 | 3.134e+08 | 1 | NA |
| B4 | 1/1 | 0.9108 | 6.57 | 17.62 | 0.1327 | 912.5 | 1870 | 7.088e+04 | 2.585e-05 | 6.569e+07 | 1 | NA |
| O3 | 1/1 | 0.8173 | 4.029 | 11.08 | 0.6474 | 888.5 | 1843 | 6.991e+07 | 0.02225 | 3.215e+08 | 1 | NA |

## H0.7_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.6565 | 2.511 | 7.169 | 0.6935 | 828.9 | 1816 | 4.979e+06 | 0.005587 | 1.335e+08 | 1 | NA |
| B4 | 1/1 | 0.6445 | 2.351 | 5.583 | 0.3901 | 774.9 | 1794 | 2.039e+04 | 2.124e-05 | 7.507e+07 | 1 | NA |
| O3 | 1/1 | 0.6016 | 2.305 | 6.908 | 0.7092 | 823.2 | 1820 | 2.775e+06 | 0.003253 | 1.365e+08 | 1 | NA |

## H0.7_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.7752 | 3.523 | 9.331 | 0.672 | 891.5 | 1837 | 4.803e+07 | 0.01984 | 2.983e+08 | 1 | NA |
| B4 | 1/1 | 0.8848 | 6.178 | 17.93 | 0.149 | 909 | 1867 | 5.3e+04 | 2.463e-05 | 6.592e+07 | 1 | NA |
| O3 | 1/1 | 0.7598 | 3.372 | 8.991 | 0.6916 | 858.8 | 1824 | 3.738e+07 | 0.01564 | 3.069e+08 | 1 | NA |

## H0.9_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8368 | 3.667 | 9.927 | 0.5075 | 1023 | 1888 | 1.077e+08 | 0.03082 | 3.237e+08 | 0.9999 | NA |
| B4 | 1/1 | 0.9245 | 6.574 | 19.44 | 0.07187 | 924.9 | 1873 | 7.088e+04 | 2.497e-05 | 4.575e+07 | 1 | NA |
| O3 | 1/1 | 0.8305 | 3.617 | 9.942 | 0.5131 | 1016 | 1885 | 1.006e+08 | 0.02886 | 3.273e+08 | 1 | NA |

## H0.9_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.6029 | 1.899 | 4.568 | 0.5766 | 940.1 | 1864 | 6.677e+06 | 0.006916 | 1.426e+08 | 1 | NA |
| B4 | 1/1 | 0.597 | 2.368 | 5.239 | 0.2073 | 893.4 | 1850 | 2.039e+04 | 2.009e-05 | 5.12e+07 | 1 | NA |
| O3 | 1/1 | 0.5773 | 1.694 | 3.861 | 0.589 | 924.7 | 1862 | 4.185e+06 | 0.004418 | 1.457e+08 | 1 | NA |

## H0.9_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.781 | 3.233 | 9.406 | 0.548 | 1021 | 1883 | 6.433e+07 | 0.02416 | 3.124e+08 | 1 | NA |
| B4 | 1/1 | 0.8915 | 6.527 | 18.49 | 0.08007 | 926.2 | 1871 | 5.3e+04 | 2.419e-05 | 4.551e+07 | 1 | NA |
| O3 | 1/1 | 0.7724 | 3.163 | 9.004 | 0.5608 | 1016 | 1883 | 5.558e+07 | 0.02091 | 3.197e+08 | 1 | NA |

## RF0_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8676 | 4.477 | 11.63 | 0.9562 | 665.1 | 1576 | 4.745e+07 | 0.01069 | 6.226e+08 | 1 | NA |
| B4 | 1/1 | 0.9006 | 5.19 | 13.26 | 0.1908 | 889.5 | 1846 | 7.088e+04 | 1.911e-05 | 1.237e+08 | 1 | NA |
| O3 | 1/1 | 0.7936 | 3.253 | 8.328 | 0.9913 | 397.1 | 1095 | 2.269e+07 | 0.005355 | 6.455e+08 | 1 | NA |

## RF0_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.6172 | 2.806 | 8.492 | 0.8124 | 629.8 | 1600 | 3.529e+06 | 0.003462 | 1.769e+08 | 1 | NA |
| B4 | 1/1 | 0.5901 | 2.159 | 5.182 | 0.5262 | 724.8 | 1705 | 2.039e+04 | 1.792e-05 | 1.145e+08 | 1 | NA |
| O3 | 1/1 | 0.5245 | 2.06 | 5.96 | 0.841 | 580.2 | 1528 | 1.6e+06 | 0.001699 | 1.832e+08 | 1 | NA |

## RF0_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8032 | 3.684 | 9.331 | 0.9798 | 564 | 1388 | 2.58e+07 | 0.008165 | 5.403e+08 | 1 | NA |
| B4 | 1/1 | 0.8678 | 5.105 | 13.82 | 0.1933 | 905.8 | 1851 | 5.3e+04 | 1.937e-05 | 1.06e+08 | 1 | NA |
| O3 | 1/1 | 0.6159 | 1.863 | 4.238 | 0.9981 | 193.6 | 500.1 | 2.603e+06 | 0.0008982 | 5.505e+08 | 1 | NA |

## RF1_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8865 | 4.715 | 12.39 | 0.8746 | 873.8 | 1795 | 7.615e+07 | 0.01766 | 5.689e+08 | 1 | NA |
| B4 | 1/1 | 0.9125 | 5.831 | 15.88 | 0.1264 | 914.6 | 1863 | 7.088e+04 | 2.121e-05 | 8.188e+07 | 1 | NA |
| O3 | 1/1 | 0.8835 | 4.177 | 10.27 | 0.9146 | 838 | 1757 | 6.798e+07 | 0.0158 | 5.95e+08 | 1 | NA |

## RF1_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.6534 | 2.626 | 7.57 | 0.7428 | 732 | 1733 | 5.113e+06 | 0.005289 | 1.616e+08 | 1 | NA |
| B4 | 1/1 | 0.5998 | 2.436 | 5.245 | 0.2895 | 884.8 | 1839 | 2.039e+04 | 2e-05 | 6.287e+07 | 1 | NA |
| O3 | 1/1 | 0.2595 | 1.294 | 2.598 | 0.7833 | 752.2 | 1687 | 9.295e+05 | 0.001127 | 1.705e+08 | 1 | NA |

## RF1_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8444 | 3.884 | 9.906 | 0.9028 | 874.1 | 1780 | 5.06e+07 | 0.01626 | 4.971e+08 | 1 | NA |
| B4 | 1/1 | 0.8776 | 5.686 | 15.32 | 0.124 | 920.4 | 1865 | 5.3e+04 | 2.184e-05 | 6.805e+07 | 1 | NA |
| O3 | 1/1 | 0.8359 | 3.735 | 9.591 | 0.9489 | 798.8 | 1692 | 3.801e+07 | 0.01232 | 5.228e+08 | 1 | NA |

## RF3_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8924 | 4.362 | 11.39 | 0.7355 | 1022 | 1878 | 1.087e+08 | 0.02713 | 4.778e+08 | 1 | NA |
| B4 | 1/1 | 0.9156 | 6.496 | 18.37 | 0.08404 | 923.6 | 1874 | 7.088e+04 | 2.368e-05 | 5.448e+07 | 1 | NA |
| O3 | 1/1 | 0.8919 | 4.181 | 10.38 | 0.7539 | 1016 | 1873 | 1.051e+08 | 0.02619 | 4.899e+08 | 1 | NA |

## RF3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.3025 | 1.372 | 3.14 | 0.692 | 831.6 | 1904 | 2.452e+06 | 0.003184 | 1.506e+08 | 1 | NA |
| B4 | 1/1 | 0.617 | 2.414 | 5.134 | 0.1731 | 922.8 | 1869 | 2.039e+04 | 2.305e-05 | 3.758e+07 | 1 | NA |
| O3 | 1/1 | 0.1842 | 1.133 | 1.706 | 0.6989 | 823 | 1918 | 5.961e+05 | 0.0008021 | 1.521e+08 | 1 | NA |

## RF3_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8574 | 4.042 | 10.14 | 0.7271 | 1045 | 1887 | 7.405e+07 | 0.02589 | 3.997e+08 | 1 | NA |
| B4 | 1/1 | 0.9015 | 5.765 | 15.54 | 0.07827 | 932.4 | 1876 | 5.3e+04 | 2.476e-05 | 4.286e+07 | 1 | NA |
| O3 | 1/1 | 0.8539 | 3.847 | 9.637 | 0.7519 | 1037 | 1881 | 6.697e+07 | 0.02337 | 4.134e+08 | 1 | NA |

## RF6_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8863 | 3.994 | 9.667 | 0.6091 | 1098 | 1904 | 1.329e+08 | 0.03617 | 3.953e+08 | 1 | NA |
| B4 | 1/1 | 0.9251 | 6.786 | 21.34 | 0.06026 | 932.3 | 1879 | 7.088e+04 | 2.614e-05 | 3.907e+07 | 1 | NA |
| O3 | 1/1 | 0.8704 | 3.65 | 9.017 | 0.6208 | 1098 | 1903 | 1.323e+08 | 0.03588 | 4.031e+08 | 1 | NA |

## RF6_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.423 | 1.433 | 3.119 | 0.5996 | 893.1 | 1892 | 3.879e+06 | 0.005337 | 1.304e+08 | 1 | NA |
| B4 | 1/1 | 0.6306 | 2.815 | 5.508 | 0.1146 | 946.7 | 1881 | 2.039e+04 | 2.642e-05 | 2.486e+07 | 1 | NA |
| O3 | 1/1 | 0.362 | 1.312 | 2.437 | 0.6084 | 847.5 | 1892 | 1.77e+06 | 0.002481 | 1.323e+08 | 1 | NA |

## RF6_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8368 | 3.55 | 8.684 | 0.5907 | 1107 | 1910 | 8.744e+07 | 0.0337 | 3.243e+08 | 1 | NA |
| B4 | 1/1 | 0.9084 | 7.054 | 21.03 | 0.05623 | 936.7 | 1878 | 5.3e+04 | 2.745e-05 | 3.083e+07 | 1 | NA |
| O3 | 1/1 | 0.8444 | 3.651 | 9.04 | 0.6046 | 1105 | 1909 | 8.333e+07 | 0.03201 | 3.321e+08 | 1 | NA |

## RF9_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.885 | 3.742 | 9.001 | 0.5295 | 1134 | 1916 | 1.476e+08 | 0.04288 | 3.435e+08 | 1 | NA |
| B4 | 1/1 | 0.9249 | 6.9 | 20.09 | 0.04932 | 939.6 | 1880 | 7.088e+04 | 2.788e-05 | 3.197e+07 | 1 | NA |
| O3 | 1/1 | 0.8804 | 3.374 | 7.727 | 0.5449 | 1133 | 1914 | 1.472e+08 | 0.04253 | 3.534e+08 | 1 | NA |

## RF9_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.5091 | 1.477 | 2.858 | 0.5208 | 1012 | 1912 | 8.105e+06 | 0.01165 | 1.132e+08 | 0.9999 | NA |
| B4 | 1/1 | 0.5914 | 2.642 | 4.517 | 0.0949 | 961.5 | 1884 | 2.039e+04 | 2.844e-05 | 2.055e+07 | 1 | NA |
| O3 | 1/1 | 0.4805 | 1.454 | 3.095 | 0.5391 | 970.9 | 1913 | 4.889e+06 | 0.007072 | 1.171e+08 | 1 | NA |

## RF9_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8351 | 3.385 | 8.191 | 0.5144 | 1137 | 1919 | 9.432e+07 | 0.03912 | 2.824e+08 | 1 | NA |
| B4 | 1/1 | 0.898 | 6.315 | 18.29 | 0.04773 | 948.3 | 1883 | 5.3e+04 | 2.925e-05 | 2.616e+07 | 1 | NA |
| O3 | 1/1 | 0.8251 | 3.193 | 7.645 | 0.5227 | 1143 | 1920 | 9.176e+07 | 0.03793 | 2.869e+08 | 1 | NA |

## U0.1_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0 | 1.002 | 1.013 | 0.9997 | 71.56 | 116 | 2.564e+05 | 0.0005835 | 7.096e+07 | 1 | NA |
| B4 | 1/1 | 0 | 1.001 | 1.003 | 0.9997 | 71.49 | 115.5 | 7.088e+04 | 0.0001614 | 7.096e+07 | 1 | NA |
| O3 | 1/1 | 0 | 1.001 | 1.003 | 0.9997 | 71.49 | 115.6 | 2.658e+05 | 0.000605 | 7.096e+07 | 1 | NA |

## U0.1_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0 | 1.002 | 1.011 | 0.9996 | 75.91 | 117.1 | 3.786e+04 | 0.000336 | 2.746e+07 | 1 | NA |
| B4 | 1/1 | 0 | 1.001 | 1.006 | 0.9997 | 75.86 | 116.9 | 2.039e+04 | 0.000181 | 2.747e+07 | 1 | NA |
| O3 | 1/1 | 0 | 1.001 | 1.006 | 0.9997 | 75.86 | 116.9 | 3.761e+04 | 0.0003338 | 2.747e+07 | 1 | NA |

## U0.1_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0 | 1.001 | 1.011 | 0.9998 | 72.07 | 115.8 | 1.569e+05 | 0.000478 | 6.338e+07 | 1 | NA |
| B4 | 1/1 | 0 | 1 | 1.002 | 0.9998 | 72 | 115.3 | 5.3e+04 | 0.0001616 | 6.338e+07 | 1 | NA |
| O3 | 1/1 | 0 | 1.001 | 1.003 | 0.9998 | 72 | 115.3 | 1.636e+05 | 0.0004984 | 6.338e+07 | 1 | NA |

## U0.3_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.009549 | 1.007 | 1.04 | 0.9998 | 73.61 | 120.9 | 2.564e+05 | 0.0001944 | 2.13e+08 | 1 | NA |
| B4 | 1/1 | 0.005642 | 1.005 | 1.033 | 0.9997 | 73.44 | 120.2 | 7.088e+04 | 5.377e-05 | 2.13e+08 | 1 | NA |
| O3 | 1/1 | 0.004123 | 1.005 | 1.033 | 0.9997 | 73.49 | 120.5 | 2.658e+05 | 0.0002016 | 2.13e+08 | 1 | NA |

## U0.3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0 | 1.003 | 1.018 | 0.9997 | 76.77 | 118.1 | 3.786e+04 | 0.0001118 | 8.248e+07 | 1 | NA |
| B4 | 1/1 | 0 | 1.002 | 1.015 | 0.9996 | 76.71 | 117.9 | 2.039e+04 | 6.024e-05 | 8.247e+07 | 1 | NA |
| O3 | 1/1 | 0 | 1.002 | 1.015 | 0.9996 | 76.72 | 117.8 | 3.761e+04 | 0.0001111 | 8.247e+07 | 1 | NA |

## U0.3_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.006727 | 1.007 | 1.044 | 0.9998 | 74.22 | 122.1 | 1.569e+05 | 0.0001592 | 1.903e+08 | 1 | NA |
| B4 | 1/1 | 0.002604 | 1.005 | 1.034 | 0.9998 | 74.15 | 121.8 | 5.3e+04 | 5.381e-05 | 1.903e+08 | 1 | NA |
| O3 | 1/1 | 0.004557 | 1.006 | 1.041 | 0.9998 | 74.14 | 121.7 | 1.636e+05 | 0.000166 | 1.903e+08 | 1 | NA |

## U0.5_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.4967 | 1.414 | 2.923 | 0.9952 | 122.9 | 320.1 | 1.985e+06 | 0.0008804 | 3.535e+08 | 1 | NA |
| B4 | 1/1 | 0.7168 | 3.214 | 8.406 | 0.6611 | 486.9 | 1466 | 7.088e+04 | 2.756e-05 | 2.35e+08 | 1 | NA |
| O3 | 1/1 | 0.5111 | 1.331 | 2.457 | 0.9983 | 107.6 | 232.6 | 1.288e+06 | 0.0005755 | 3.546e+08 | 1 | NA |

## U0.5_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.5375 | 2.638 | 8.138 | 0.9334 | 480.6 | 1365 | 1.847e+06 | 0.002614 | 1.283e+08 | 1 | NA |
| B4 | 1/1 | 0.0306 | 1.012 | 1.062 | 0.9994 | 84.43 | 138.3 | 2.039e+04 | 3.61e-05 | 1.374e+08 | 1 | NA |
| O3 | 1/1 | 0.2435 | 1.607 | 4.753 | 0.9663 | 211 | 863.6 | 4.281e+05 | 0.0007012 | 1.328e+08 | 1 | NA |

## U0.5_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.3544 | 1.182 | 1.852 | 0.9981 | 95.09 | 186.9 | 4.302e+05 | 0.000258 | 3.166e+08 | 1 | NA |
| B4 | 1/1 | 0.3008 | 1.365 | 3.031 | 0.957 | 125.5 | 359.2 | 5.3e+04 | 3.113e-05 | 3.037e+08 | 1 | NA |
| O3 | 1/1 | 0.4494 | 1.267 | 2.108 | 0.9976 | 100.9 | 203.9 | 5.264e+05 | 0.0003133 | 3.164e+08 | 1 | NA |

## U0.7_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8787 | 4.539 | 11.27 | 0.9144 | 786.7 | 1745 | 6.19e+07 | 0.01794 | 4.545e+08 | 1 | NA |
| B4 | 1/1 | 0.9026 | 6.112 | 16.21 | 0.1466 | 937 | 1873 | 7.088e+04 | 2.512e-05 | 7.262e+07 | 1 | NA |
| O3 | 1/1 | 0.8702 | 4.207 | 10.2 | 0.9511 | 715.6 | 1662 | 5.102e+07 | 0.01498 | 4.729e+08 | 1 | NA |

## U0.7_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.6087 | 2.544 | 8.069 | 0.795 | 676.5 | 1692 | 3.84e+06 | 0.004281 | 1.531e+08 | 1 | NA |
| B4 | 1/1 | 0.5892 | 2.202 | 5.229 | 0.4396 | 762.2 | 1757 | 2.039e+04 | 2.041e-05 | 8.461e+07 | 1 | NA |
| O3 | 1/1 | 0.4586 | 2.262 | 7.566 | 0.8174 | 682.9 | 1707 | 1.694e+06 | 0.002039 | 1.573e+08 | 1 | NA |

## U0.7_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8062 | 3.498 | 8.68 | 0.9864 | 557.6 | 1369 | 2.484e+07 | 0.009779 | 4.387e+08 | 1 | NA |
| B4 | 1/1 | 0.9015 | 6.057 | 16.66 | 0.152 | 944.3 | 1875 | 5.3e+04 | 2.409e-05 | 6.727e+07 | 1 | NA |
| O3 | 1/1 | 0.6087 | 1.837 | 4.129 | 0.9987 | 199.5 | 523.8 | 2.75e+06 | 0.001176 | 4.443e+08 | 1 | NA |

## U0.9_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.9006 | 4.624 | 11.72 | 0.6777 | 1018 | 1882 | 1.137e+08 | 0.02949 | 4.324e+08 | 1 | NA |
| B4 | 1/1 | 0.9295 | 6.49 | 18.37 | 0.07777 | 933.4 | 1875 | 7.088e+04 | 2.459e-05 | 4.95e+07 | 1 | NA |
| O3 | 1/1 | 0.8958 | 4.175 | 10.56 | 0.6927 | 1014 | 1882 | 1.091e+08 | 0.02824 | 4.42e+08 | 1 | NA |

## U0.9_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.1641 | 1.128 | 1.748 | 0.7032 | 760.8 | 1745 | 9.839e+05 | 0.001161 | 1.741e+08 | 1 | NA |
| B4 | 1/1 | 0.6003 | 2.363 | 5.089 | 0.2058 | 891.3 | 1848 | 2.039e+04 | 1.992e-05 | 5.082e+07 | 1 | NA |
| O3 | 1/1 | 0.1578 | 1.096 | 1.448 | 0.7047 | 768.4 | 1771 | 3.904e+05 | 0.0004644 | 1.744e+08 | 1 | NA |

## U0.9_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3 | 1/1 | 0.8576 | 3.905 | 9.808 | 0.7356 | 1024 | 1878 | 7.273e+07 | 0.02451 | 4.193e+08 | 1 | NA |
| B4 | 1/1 | 0.908 | 6.184 | 17.82 | 0.0822 | 927.6 | 1871 | 5.3e+04 | 2.391e-05 | 4.669e+07 | 1 | NA |
| O3 | 1/1 | 0.842 | 3.765 | 9.628 | 0.7653 | 1015 | 1873 | 6.453e+07 | 0.02172 | 4.362e+08 | 1 | NA |

Все метрики и знаменатели — в runs.csv и aggregate.csv; NA означает неприменимость, причина в runs/<run_id>/metrics.json (na_reasons).
