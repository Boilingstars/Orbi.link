# exp2 — research

Этап: choice. Исторический выбор параметров, N=48, окна 30/60/5 с, seeds 204, 206, 207.

Прогонов запланировано: 12; ok: 12; failed: 0; missing: 0.
Окна: warm-up / измерение / drain — см. столбцы warmup_s, measure_s, drain_s в runs.csv.

## BU0.3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5_P60 | 3/3 | 0.2654 | 1.339 | 3.055 | 0.8605 | 608.8 | 1623 | 1.508e+06 | 0.003974 | 7.106e+07 | 1 | NA |

## H0.7_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5_P60 | 3/3 | 0.5545 | 2.109 | 6.54 | 0.7185 | 756.8 | 1761 | 3.654e+06 | 0.004287 | 1.379e+08 | 1 | NA |

## RF3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5_P60 | 3/3 | 0.08832 | 1.052 | 1.201 | 0.7098 | 817.9 | 1915 | 4.692e+05 | 0.0006455 | 1.544e+08 | 1 | NA |

## U0.3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B5_P60 | 3/3 | 0 | 1.002 | 1.015 | 1 | 76.4 | 117.7 | 1.193e+05 | 0.0003536 | 8.259e+07 | 1 | NA |

Все метрики и знаменатели — в runs.csv и aggregate.csv; NA означает неприменимость, причина в runs/<run_id>/metrics.json (na_reasons).
