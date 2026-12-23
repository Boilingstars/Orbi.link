# exp0_scale_threshold — research

Этап: final. Масштабируемый порог O3 на BU0.7, N=48/96/128, окна 30/180/5 с, seeds 200–202.

Прогонов запланировано: 33; ok: 33; failed: 0; missing: 0.
Окна: warm-up / измерение / drain — см. столбцы warmup_s, measure_s, drain_s в runs.csv.
Каталогов прогонов вне текущего манифеста (другая версия кода/конфига): 4; они не входят в таблицы.

## BU0.7_N128 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 3/3 | 0.537 | 1.654 | 4.022 | 0.3816 | 1112 | 1935 | 6.794e+07 | 0.03269 | 1.898e+08 | 1 | NA |
| O3_legacy | 3/3 | 0.5138 | 1.638 | 3.82 | 0.3818 | 1108 | 1936 | 6.988e+07 | 0.03351 | 1.899e+08 | 1 | NA |
| O3_norm_a0 | 3/3 | 0.525 | 1.661 | 3.916 | 0.3905 | 1108 | 1935 | 6.454e+07 | 0.03086 | 1.942e+08 | 1 | NA |
| O3_norm_a05 | 3/3 | 0.5388 | 1.694 | 4.24 | 0.3942 | 1111 | 1935 | 6.067e+07 | 0.02902 | 1.961e+08 | 1 | NA |

## BU0.7_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 3/3 | 0.2037 | 1.129 | 1.692 | 0.4564 | 1051 | 1918 | 5.577e+06 | 0.01001 | 8.794e+07 | 1 | NA |
| O3_legacy | 3/3 | 0.2066 | 1.13 | 1.68 | 0.4632 | 1052 | 1920 | 4.803e+06 | 0.008665 | 8.925e+07 | 1 | NA |
| O3_norm_a0 | 3/3 | 0.2012 | 1.115 | 1.636 | 0.4545 | 1050 | 1918 | 5.623e+06 | 0.01009 | 8.758e+07 | 1 | NA |
| O3_norm_a05 | 3/3 | 0.2035 | 1.127 | 1.697 | 0.4464 | 1044 | 1915 | 6.219e+06 | 0.01111 | 8.602e+07 | 1 | NA |

## BU0.7_N96 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5 | 3/3 | 0.4643 | 1.507 | 3.345 | 0.4111 | 1123 | 1930 | 4.044e+07 | 0.0257 | 1.826e+08 | 1 | NA |
| O3_legacy | 3/3 | 0.4355 | 1.532 | 3.539 | 0.4144 | 1126 | 1931 | 3.906e+07 | 0.02478 | 1.841e+08 | 1 | NA |
| O3_norm_a0 | 3/3 | 0.4371 | 1.534 | 3.482 | 0.4149 | 1126 | 1930 | 3.926e+07 | 0.0249 | 1.843e+08 | 1 | NA |

Все метрики и знаменатели — в runs.csv и aggregate.csv; NA означает неприменимость, причина в runs/<run_id>/metrics.json (na_reasons).
