# exp3 — research

Этап: final. Влияние полезной нагрузки и радиопомех, N=48, 96 и 128, без внеплановых отказов.

Прогонов запланировано: 120; ok: 120; failed: 0; missing: 0.
Окна: warm-up / измерение / drain — см. столбцы warmup_s, measure_s, drain_s в runs.csv.

## BU0.1_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.000434 | 1.002 | 1.017 | 1 | 73.6 | 120.9 | 2.658e+05 | 0.0006049 | 7.097e+07 | 1 | NA |
| B6 | 1/1 | 0.0008681 | 1.001 | 1.002 | 1 | 73.45 | 120.5 | 7.256e+04 | 0.0001653 | 7.097e+07 | 1 | NA |

## BU0.1_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0 | 1.001 | 1.01 | 0.9999 | 76.79 | 118.1 | 3.761e+04 | 0.0003333 | 2.747e+07 | 1 | NA |
| B6 | 1/1 | 0 | 1 | 1 | 0.9999 | 76.74 | 117.9 | 2.063e+04 | 0.0001829 | 2.747e+07 | 1 | NA |

## BU0.1_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.001085 | 1.002 | 1.015 | 1 | 74.17 | 122 | 1.636e+05 | 0.0004984 | 6.339e+07 | 1 | NA |
| B6 | 1/1 | 0.000434 | 1.001 | 1 | 1 | 74.11 | 121.9 | 5.474e+04 | 0.0001669 | 6.339e+07 | 1 | NA |

## BU0.3_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.469 | 2.09 | 6.659 | 0.9367 | 659.5 | 1626 | 1.947e+07 | 0.01338 | 1.996e+08 | 1 | NA |
| B6 | 1/1 | 0.4952 | 3.782 | 14.17 | 0.4818 | 638.5 | 1785 | 2.65e+06 | 0.001899 | 1.027e+08 | 1 | NA |

## BU0.3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.2012 | 1.192 | 1.945 | 0.8615 | 607.2 | 1617 | 1.248e+06 | 0.003431 | 7.107e+07 | 1 | NA |
| B6 | 1/1 | 0.3817 | 2.112 | 6.702 | 0.5659 | 492.1 | 1647 | 5.581e+05 | 0.001333 | 4.668e+07 | 1 | NA |

## BU0.3_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.3928 | 1.702 | 4.816 | 0.9724 | 551 | 1406 | 9.912e+06 | 0.00921 | 1.85e+08 | 1 | NA |
| B6 | 1/1 | 0.4848 | 3.361 | 12.21 | 0.5219 | 632.8 | 1776 | 2.084e+06 | 0.001916 | 9.931e+07 | 1 | NA |

## BU0.5_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.5618 | 1.964 | 5.391 | 0.5688 | 1037 | 1919 | 5.879e+07 | 0.03008 | 2.02e+08 | 1 | NA |
| B6 | 1/1 | 0.5332 | 3.553 | 12.26 | 0.2576 | 756.3 | 1844 | 3.606e+06 | 0.002316 | 9.147e+07 | 1 | NA |

## BU0.5_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.2283 | 1.153 | 1.768 | 0.6308 | 933.3 | 1874 | 4.099e+06 | 0.008026 | 8.675e+07 | 1 | NA |
| B6 | 1/1 | 0.4277 | 2.042 | 5.443 | 0.3332 | 711.2 | 1825 | 8.266e+05 | 0.001689 | 4.583e+07 | 1 | NA |

## BU0.5_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.4653 | 1.701 | 4.27 | 0.6187 | 1044 | 1913 | 3.528e+07 | 0.02362 | 1.963e+08 | 1 | NA |
| B6 | 1/1 | 0.5169 | 3.532 | 12.78 | 0.2837 | 743.1 | 1832 | 2.794e+06 | 0.002331 | 8.999e+07 | 1 | NA |

## BU0.7_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.5291 | 1.655 | 4.056 | 0.382 | 1113 | 1935 | 6.794e+07 | 0.03269 | 1.899e+08 | 1 | NA |
| B6 | 1/1 | 0.5456 | 3.302 | 10.87 | 0.1747 | 811 | 1863 | 3.988e+06 | 0.002454 | 8.688e+07 | 1 | NA |

## BU0.7_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.2168 | 1.138 | 1.743 | 0.4568 | 1051 | 1917 | 5.555e+06 | 0.009982 | 8.797e+07 | 1 | NA |
| B6 | 1/1 | 0.4451 | 1.987 | 5.054 | 0.258 | 772.3 | 1830 | 9.01e+05 | 0.001759 | 4.969e+07 | 1 | NA |

## BU0.7_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.444 | 1.445 | 3.099 | 0.411 | 1122 | 1929 | 4.04e+07 | 0.02566 | 1.826e+08 | 1 | NA |
| B6 | 1/1 | 0.5208 | 3.325 | 11.26 | 0.2005 | 802.7 | 1856 | 3.059e+06 | 0.002444 | 8.906e+07 | 1 | NA |

## BU0.9_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.5059 | 1.508 | 3.248 | 0.2884 | 1147 | 1943 | 7.161e+07 | 0.03335 | 1.844e+08 | 1 | NA |
| B6 | 1/1 | 0.5375 | 3.175 | 10.39 | 0.1374 | 807.4 | 1865 | 4.151e+06 | 0.00249 | 8.782e+07 | 1 | NA |

## BU0.9_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.2077 | 1.111 | 1.654 | 0.3573 | 1091 | 1929 | 6.028e+06 | 0.01044 | 8.848e+07 | 1 | NA |
| B6 | 1/1 | 0.4366 | 1.774 | 4.03 | 0.2121 | 795 | 1830 | 9.314e+05 | 0.001785 | 5.251e+07 | 1 | NA |

## BU0.9_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.4247 | 1.359 | 2.67 | 0.3126 | 1157 | 1940 | 4.202e+07 | 0.02594 | 1.785e+08 | 1 | NA |
| B6 | 1/1 | 0.5154 | 3.223 | 11.06 | 0.1586 | 800.3 | 1855 | 3.163e+06 | 0.002452 | 9.06e+07 | 1 | NA |

## H0.1_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.000217 | 1.002 | 1.014 | 0.9997 | 71.84 | 116.6 | 2.658e+05 | 0.0006043 | 7.095e+07 | 1 | NA |
| B6 | 1/1 | 0 | 1.001 | 1.003 | 0.9997 | 71.79 | 116.3 | 7.141e+04 | 0.0001625 | 7.095e+07 | 1 | NA |

## H0.1_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0 | 1.001 | 1.011 | 0.9994 | 77.07 | 117.6 | 3.761e+04 | 0.0003287 | 2.746e+07 | 1 | NA |
| B6 | 1/1 | 0 | 1.001 | 1.005 | 0.9994 | 77.01 | 117.4 | 2.063e+04 | 0.0001803 | 2.746e+07 | 1 | NA |

## H0.1_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0 | 1.001 | 1.011 | 0.9998 | 72.21 | 116.5 | 1.636e+05 | 0.0004993 | 6.339e+07 | 1 | NA |
| B6 | 1/1 | 0 | 1.001 | 1.003 | 0.9998 | 72.14 | 115.7 | 5.34e+04 | 0.0001631 | 6.338e+07 | 1 | NA |

## H0.3_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.4718 | 1.708 | 4.605 | 0.933 | 344.2 | 1167 | 6.645e+06 | 0.004498 | 1.987e+08 | 1 | NA |
| B6 | 1/1 | 0.5182 | 2.083 | 6.086 | 0.8114 | 366.2 | 1252 | 1.773e+06 | 0.001074 | 1.729e+08 | 1 | NA |

## H0.3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.001085 | 1.003 | 1.019 | 0.9995 | 78.77 | 120.7 | 3.761e+04 | 0.0001095 | 8.246e+07 | 1 | NA |
| B6 | 1/1 | 0.001302 | 1.002 | 1.014 | 0.9995 | 78.88 | 121.3 | 2.275e+04 | 6.624e-05 | 8.246e+07 | 1 | NA |

## H0.3_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.3934 | 1.484 | 3.885 | 0.9475 | 287.7 | 1013 | 3.495e+06 | 0.003184 | 1.802e+08 | 1 | NA |
| B6 | 1/1 | 0.3733 | 1.531 | 3.71 | 0.8857 | 247.5 | 858.4 | 1.004e+06 | 0.0008568 | 1.684e+08 | 1 | NA |

## H0.5_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.6923 | 3.514 | 10.7 | 0.7899 | 684 | 1746 | 3.389e+07 | 0.01367 | 2.804e+08 | 1 | NA |
| B6 | 1/1 | 0.8952 | 7.229 | 18.51 | 0.3797 | 858.1 | 1845 | 4.341e+06 | 0.001775 | 1.345e+08 | 1 | NA |

## H0.5_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.503 | 2.36 | 7.761 | 0.8968 | 559.3 | 1579 | 1.779e+06 | 0.002573 | 1.232e+08 | 1 | NA |
| B6 | 1/1 | 0.7415 | 3.866 | 12.57 | 0.4308 | 730.8 | 1784 | 9.926e+05 | 0.001266 | 5.918e+07 | 1 | NA |

## H0.5_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.6365 | 2.891 | 8.641 | 0.8243 | 640.4 | 1688 | 1.934e+07 | 0.01029 | 2.614e+08 | 1 | NA |
| B6 | 1/1 | 0.8672 | 6.898 | 20.07 | 0.3966 | 835.1 | 1839 | 3.497e+06 | 0.001837 | 1.255e+08 | 1 | NA |

## H0.7_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8077 | 3.936 | 10.68 | 0.6472 | 889.3 | 1846 | 6.768e+07 | 0.02155 | 3.214e+08 | 1 | NA |
| B6 | 1/1 | 0.9266 | 9.472 | 25.82 | 0.2163 | 850.6 | 1855 | 5.314e+06 | 0.00205 | 1.071e+08 | 1 | NA |

## H0.7_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.6039 | 2.391 | 7.107 | 0.7055 | 810.6 | 1816 | 4.029e+06 | 0.004616 | 1.358e+08 | 1 | NA |
| B6 | 1/1 | 0.7654 | 4.686 | 16.72 | 0.3077 | 784.3 | 1814 | 1.264e+06 | 0.001463 | 5.908e+07 | 1 | NA |

## H0.7_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.7648 | 3.235 | 8.684 | 0.6862 | 863.6 | 1829 | 4.055e+07 | 0.0169 | 3.044e+08 | 1 | NA |
| B6 | 1/1 | 0.9082 | 9.243 | 27.65 | 0.244 | 827.7 | 1838 | 4.249e+06 | 0.002097 | 1.08e+08 | 1 | NA |

## H0.9_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8275 | 3.443 | 9.375 | 0.5151 | 1020 | 1888 | 9.875e+07 | 0.0283 | 3.287e+08 | 1 | NA |
| B6 | 1/1 | 0.9429 | 10.3 | 30 | 0.1635 | 825.1 | 1843 | 5.904e+06 | 0.002181 | 1.042e+08 | 1 | NA |

## H0.9_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.6102 | 1.785 | 4.042 | 0.5834 | 919.6 | 1857 | 5.947e+06 | 0.006205 | 1.444e+08 | 1 | NA |
| B6 | 1/1 | 0.7619 | 4.208 | 13.67 | 0.2656 | 805.2 | 1819 | 1.443e+06 | 0.001584 | 6.566e+07 | 1 | NA |

## H0.9_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.7691 | 3.049 | 8.332 | 0.5587 | 1018 | 1882 | 5.845e+07 | 0.02198 | 3.185e+08 | 1 | NA |
| B6 | 1/1 | 0.903 | 9.322 | 30.61 | 0.1928 | 810.8 | 1827 | 4.716e+06 | 0.002216 | 1.097e+08 | 1 | NA |

## RF0_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.7424 | 2.49 | 6.076 | 0.9961 | 287.5 | 828.5 | 1.015e+07 | 0.002456 | 6.494e+08 | 1 | NA |
| B6 | 1/1 | 0.9227 | 7.979 | 22.2 | 0.2926 | 797.6 | 1820 | 4.755e+06 | 0.001359 | 1.899e+08 | 1 | NA |

## RF0_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.5328 | 2.162 | 6.408 | 0.8324 | 577.5 | 1554 | 2.412e+06 | 0.002515 | 1.813e+08 | 1 | NA |
| B6 | 1/1 | 0.7912 | 4.613 | 16.26 | 0.3672 | 747.3 | 1785 | 1.198e+06 | 0.001214 | 7.978e+07 | 1 | NA |

## RF0_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.6363 | 2.095 | 5.146 | 0.9975 | 234.5 | 636.3 | 5.087e+06 | 0.001742 | 5.501e+08 | 1 | NA |
| B6 | 1/1 | 0.9128 | 8.311 | 23.65 | 0.3138 | 779.1 | 1812 | 3.856e+06 | 0.001493 | 1.722e+08 | 1 | NA |

## RF1_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8865 | 4.564 | 11.34 | 0.9131 | 835.3 | 1757 | 6.404e+07 | 0.01489 | 5.941e+08 | 1 | NA |
| B6 | 1/1 | 0.9221 | 8.977 | 25.66 | 0.2297 | 803.7 | 1831 | 5.236e+06 | 0.001656 | 1.49e+08 | 1 | NA |

## RF1_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.3806 | 1.688 | 4.779 | 0.772 | 730.3 | 1689 | 2.29e+06 | 0.002653 | 1.68e+08 | 1 | NA |
| B6 | 1/1 | 0.7856 | 4.719 | 16.24 | 0.3204 | 784.8 | 1807 | 1.347e+06 | 0.001512 | 6.963e+07 | 1 | NA |

## RF1_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.834 | 3.584 | 9.009 | 0.9543 | 790.7 | 1685 | 3.931e+07 | 0.01273 | 5.255e+08 | 1 | NA |
| B6 | 1/1 | 0.9082 | 8.903 | 26.51 | 0.2524 | 788.1 | 1823 | 4.315e+06 | 0.001852 | 1.386e+08 | 1 | NA |

## RF3_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8891 | 4.175 | 10.06 | 0.7737 | 1011 | 1870 | 9.719e+07 | 0.02415 | 5.026e+08 | 1 | NA |
| B6 | 1/1 | 0.9314 | 9.644 | 28.93 | 0.1861 | 812.6 | 1839 | 5.854e+06 | 0.002051 | 1.208e+08 | 1 | NA |

## RF3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.1243 | 1.119 | 1.588 | 0.702 | 825 | 1920 | 6.641e+05 | 0.0009046 | 1.528e+08 | 1 | NA |
| B6 | 1/1 | 0.7971 | 4.785 | 16.52 | 0.2829 | 825.4 | 1829 | 1.515e+06 | 0.001901 | 6.148e+07 | 1 | NA |

## RF3_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8522 | 3.76 | 9.508 | 0.7495 | 1039 | 1883 | 6.94e+07 | 0.02419 | 4.12e+08 | 1 | NA |
| B6 | 1/1 | 0.913 | 9.875 | 32.88 | 0.2114 | 804.5 | 1831 | 4.785e+06 | 0.002277 | 1.16e+08 | 1 | NA |

## RF6_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8824 | 3.716 | 8.943 | 0.6321 | 1098 | 1903 | 1.261e+08 | 0.03407 | 4.103e+08 | 1 | NA |
| B6 | 1/1 | 0.9392 | 10.03 | 29.95 | 0.1591 | 818.1 | 1843 | 6.39e+06 | 0.002451 | 1.032e+08 | 1 | NA |

## RF6_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.3129 | 1.262 | 2.108 | 0.6066 | 820.4 | 1901 | 2.201e+06 | 0.003107 | 1.319e+08 | 1 | NA |
| B6 | 1/1 | 0.7843 | 4.435 | 13.5 | 0.254 | 855.3 | 1845 | 1.638e+06 | 0.002296 | 5.525e+07 | 1 | NA |

## RF6_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8513 | 3.468 | 8.444 | 0.6048 | 1114 | 1910 | 8.569e+07 | 0.0329 | 3.321e+08 | 1 | NA |
| B6 | 1/1 | 0.9123 | 8.366 | 26.91 | 0.1844 | 817.3 | 1838 | 5.198e+06 | 0.002707 | 1.013e+08 | 1 | NA |

## RF9_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8859 | 3.632 | 8.88 | 0.5449 | 1136 | 1916 | 1.431e+08 | 0.04133 | 3.535e+08 | 1 | NA |
| B6 | 1/1 | 0.9347 | 9.922 | 31.21 | 0.1448 | 821.4 | 1843 | 6.718e+06 | 0.002736 | 9.403e+07 | 1 | NA |

## RF9_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.4703 | 1.438 | 2.894 | 0.5345 | 970.9 | 1917 | 6.314e+06 | 0.009139 | 1.161e+08 | 1 | NA |
| B6 | 1/1 | 0.8108 | 4.413 | 13.18 | 0.234 | 875.4 | 1850 | 1.739e+06 | 0.00266 | 5.091e+07 | 1 | NA |

## RF9_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8305 | 3.495 | 8.925 | 0.5248 | 1143 | 1919 | 9.334e+07 | 0.03859 | 2.88e+08 | 1 | NA |
| B6 | 1/1 | 0.9156 | 8.935 | 28.84 | 0.1704 | 827 | 1840 | 5.455e+06 | 0.003031 | 9.36e+07 | 1 | NA |

## U0.1_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.000217 | 1.002 | 1.014 | 0.9997 | 71.57 | 116.1 | 2.658e+05 | 0.0006049 | 7.096e+07 | 1 | NA |
| B6 | 1/1 | 0 | 1.001 | 1.003 | 0.9997 | 71.49 | 115.5 | 7.141e+04 | 0.0001626 | 7.096e+07 | 1 | NA |

## U0.1_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0 | 1.002 | 1.011 | 0.9996 | 75.92 | 117.2 | 3.761e+04 | 0.0003338 | 2.746e+07 | 1 | NA |
| B6 | 1/1 | 0 | 1.001 | 1.006 | 0.9997 | 75.86 | 116.9 | 2.063e+04 | 0.0001831 | 2.747e+07 | 1 | NA |

## U0.1_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0 | 1.002 | 1.012 | 0.9998 | 72.08 | 115.7 | 1.636e+05 | 0.0004983 | 6.339e+07 | 1 | NA |
| B6 | 1/1 | 0 | 1 | 1.002 | 0.9998 | 72 | 115.2 | 5.34e+04 | 0.0001628 | 6.338e+07 | 1 | NA |

## U0.3_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.01324 | 1.008 | 1.047 | 0.9997 | 73.68 | 121.1 | 2.658e+05 | 0.0002015 | 2.13e+08 | 1 | NA |
| B6 | 1/1 | 0.004774 | 1.005 | 1.034 | 0.9997 | 73.46 | 120.3 | 7.292e+04 | 5.531e-05 | 2.13e+08 | 1 | NA |

## U0.3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0 | 1.003 | 1.018 | 0.9997 | 76.78 | 118.1 | 3.761e+04 | 0.0001111 | 8.247e+07 | 1 | NA |
| B6 | 1/1 | 0 | 1.002 | 1.015 | 0.9997 | 76.71 | 117.8 | 2.074e+04 | 6.125e-05 | 8.247e+07 | 1 | NA |

## U0.3_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.009115 | 1.007 | 1.042 | 0.9999 | 74.23 | 122 | 1.636e+05 | 0.0001659 | 1.903e+08 | 1 | NA |
| B6 | 1/1 | 0.003038 | 1.005 | 1.032 | 0.9998 | 74.12 | 121.9 | 5.587e+04 | 5.672e-05 | 1.903e+08 | 1 | NA |

## U0.5_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.474 | 1.442 | 2.895 | 0.9977 | 115.7 | 272.9 | 1.413e+06 | 0.0006301 | 3.543e+08 | 1 | NA |
| B6 | 1/1 | 0.8811 | 6.203 | 16.55 | 0.5033 | 842.3 | 1832 | 4.238e+06 | 0.001632 | 1.783e+08 | 1 | NA |

## U0.5_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.2224 | 1.571 | 4.902 | 0.9652 | 220.6 | 944.1 | 6.018e+05 | 0.0009859 | 1.327e+08 | 1 | NA |
| B6 | 1/1 | 0.07921 | 1.04 | 1.204 | 0.9926 | 89.6 | 159.7 | 8.573e+04 | 0.0001505 | 1.365e+08 | 1 | NA |

## U0.5_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.4058 | 1.253 | 2.17 | 0.998 | 97.95 | 199.7 | 5.039e+05 | 0.0003008 | 3.166e+08 | 1 | NA |
| B6 | 1/1 | 0.1866 | 1.077 | 1.441 | 0.9981 | 86.6 | 154.8 | 2.764e+05 | 0.0001675 | 3.166e+08 | 1 | NA |

## U0.7_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8624 | 4.479 | 11.53 | 0.9479 | 725.2 | 1677 | 4.773e+07 | 0.01402 | 4.712e+08 | 1 | NA |
| B6 | 1/1 | 0.9169 | 9.169 | 27.74 | 0.2509 | 847.7 | 1854 | 5.328e+06 | 0.001996 | 1.244e+08 | 1 | NA |

## U0.7_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.5421 | 2.178 | 6.968 | 0.8161 | 640.6 | 1675 | 2.759e+06 | 0.003245 | 1.572e+08 | 1 | NA |
| B6 | 1/1 | 0.7834 | 4.252 | 14.8 | 0.3522 | 775.2 | 1812 | 1.257e+06 | 0.001436 | 6.767e+07 | 1 | NA |

## U0.7_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.6005 | 1.794 | 3.984 | 0.9989 | 198.9 | 513 | 2.934e+06 | 0.001259 | 4.442e+08 | 1 | NA |
| B6 | 1/1 | 0.8937 | 9.064 | 26.48 | 0.2797 | 823.2 | 1842 | 4.255e+06 | 0.002041 | 1.238e+08 | 1 | NA |

## U0.9_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8889 | 4.229 | 10.54 | 0.6992 | 1014 | 1879 | 1.046e+08 | 0.02705 | 4.46e+08 | 1 | NA |
| B6 | 1/1 | 0.9397 | 9.296 | 27.83 | 0.1845 | 818 | 1844 | 5.923e+06 | 0.002143 | 1.175e+08 | 1 | NA |

## U0.9_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.1189 | 1.087 | 1.391 | 0.7051 | 763.4 | 1753 | 5.349e+05 | 0.0006389 | 1.745e+08 | 1 | NA |
| B6 | 1/1 | 0.7941 | 4.719 | 17.54 | 0.2993 | 796.3 | 1813 | 1.444e+06 | 0.001563 | 7.397e+07 | 1 | NA |

## U0.9_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 1/1 | 0.8457 | 3.552 | 8.815 | 0.7592 | 1013 | 1873 | 6.775e+07 | 0.02279 | 4.328e+08 | 1 | NA |
| B6 | 1/1 | 0.9201 | 9.423 | 28.5 | 0.2171 | 800.4 | 1829 | 4.724e+06 | 0.002171 | 1.237e+08 | 1 | NA |

Все метрики и знаменатели — в runs.csv и aggregate.csv; NA означает неприменимость, причина в runs/<run_id>/metrics.json (na_reasons).
