# exp0 — research

Этап: final. Сверка шести окон с непрерывным оборотом после аналитической фиксации.

Прогонов запланировано: 21; ok: 21; failed: 0; missing: 0.
Окна: warm-up / измерение / drain — см. столбцы warmup_s, measure_s, drain_s в runs.csv.

## Скрининг: **PASS**

| сценарий | метод | вердикт | причины / замечания |
|---|---|---|---|
| rf0.3_W0 | B3_balanced | PASS |  |
| rf0.3_W1 | B3_balanced | PASS |  |
| rf0.3_W2 | B3_balanced | PASS |  |
| rf0.3_W3 | B3_balanced | PASS |  |
| rf0.3_W4 | B3_balanced | PASS |  |
| rf0.3_W5 | B3_balanced | PASS |  |
| rf0.3_W0 | B5_balanced | PASS |  |
| rf0.3_W1 | B5_balanced | PASS |  |
| rf0.3_W2 | B5_balanced | PASS |  |
| rf0.3_W3 | B5_balanced | PASS |  |
| rf0.3_W4 | B5_balanced | PASS |  |
| rf0.3_W5 | B5_balanced | PASS |  |
| rf0.3_W0 | O3_balanced | PASS |  |
| rf0.3_W1 | O3_balanced | PASS |  |
| rf0.3_W2 | O3_balanced | PASS |  |
| rf0.3_W3 | O3_balanced | PASS |  |
| rf0.3_W4 | O3_balanced | PASS |  |
| rf0.3_W5 | O3_balanced | PASS |  |
| rf0.3 | B3_balanced | PASS |  |
| rf0.3 | B5_balanced | PASS |  |
| rf0.3 | O3_balanced | PASS |  |

## rf0.3_W0 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3_balanced | 1/1 | 0 | 1.002 | 1.013 | 0.9996 | 76.18 | 117.3 | 3.533e+05 | 0.0009211 | 9.33e+07 | 1 | NA |
| B5_balanced | 1/1 | 0 | 1.002 | 1.012 | 0.9996 | 76.17 | 117.2 | 4.477e+05 | 0.001167 | 9.33e+07 | 1 | NA |
| O3_balanced | 1/1 | 0 | 1.002 | 1.014 | 0.9996 | 76.17 | 117.2 | 8.145e+05 | 0.002121 | 9.33e+07 | 1 | NA |

## rf0.3_W1 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3_balanced | 1/1 | 0 | 1.002 | 1.012 | 0.9996 | 76.22 | 117.2 | 3.543e+05 | 0.0009222 | 9.337e+07 | 1 | NA |
| B5_balanced | 1/1 | 0 | 1.002 | 1.013 | 0.9997 | 76.23 | 117.3 | 4.453e+05 | 0.001159 | 9.338e+07 | 1 | NA |
| O3_balanced | 1/1 | 0 | 1.002 | 1.013 | 0.9996 | 76.22 | 117.2 | 8.146e+05 | 0.002118 | 9.337e+07 | 1 | NA |

## rf0.3_W2 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3_balanced | 1/1 | 0 | 1.002 | 1.012 | 0.9996 | 76.19 | 117.2 | 3.549e+05 | 0.0009245 | 9.334e+07 | 1 | NA |
| B5_balanced | 1/1 | 0 | 1.002 | 1.013 | 0.9996 | 76.19 | 117.1 | 4.528e+05 | 0.001179 | 9.334e+07 | 1 | NA |
| O3_balanced | 1/1 | 0 | 1.002 | 1.012 | 0.9997 | 76.19 | 117.2 | 8.111e+05 | 0.002111 | 9.334e+07 | 1 | NA |

## rf0.3_W3 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3_balanced | 1/1 | 0 | 1.002 | 1.013 | 0.9996 | 76.16 | 117.2 | 3.543e+05 | 0.0009231 | 9.335e+07 | 1 | NA |
| B5_balanced | 1/1 | 0 | 1.002 | 1.012 | 0.9996 | 76.16 | 117.2 | 4.464e+05 | 0.001163 | 9.336e+07 | 1 | NA |
| O3_balanced | 1/1 | 0 | 1.002 | 1.014 | 0.9997 | 76.16 | 117.2 | 8.136e+05 | 0.002118 | 9.336e+07 | 1 | NA |

## rf0.3_W4 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3_balanced | 1/1 | 0 | 1.002 | 1.012 | 0.9997 | 76.2 | 117.2 | 3.538e+05 | 0.0009218 | 9.333e+07 | 1 | NA |
| B5_balanced | 1/1 | 0 | 1.001 | 1.012 | 0.9996 | 76.2 | 117.3 | 4.464e+05 | 0.001162 | 9.333e+07 | 1 | NA |
| O3_balanced | 1/1 | 0.0001302 | 1.002 | 1.012 | 0.9995 | 76.21 | 117.3 | 8.118e+05 | 0.002112 | 9.332e+07 | 1 | NA |

## rf0.3_W5 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3_balanced | 1/1 | 0 | 1.002 | 1.011 | 0.9996 | 76.22 | 117.2 | 3.55e+05 | 0.0009244 | 9.336e+07 | 1 | NA |
| B5_balanced | 1/1 | 0 | 1.001 | 1.011 | 0.9997 | 76.21 | 117.2 | 4.593e+05 | 0.001196 | 9.337e+07 | 1 | NA |
| O3_balanced | 1/1 | 0 | 1.002 | 1.013 | 0.9996 | 76.21 | 117.3 | 8.14e+05 | 0.002117 | 9.336e+07 | 1 | NA |

## rf0.3 (orbit)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B3_balanced | 1/1 | 0.0003554 | inf (1 inf) | 1.012 | 0.9995 | 76.26 | 117.3 | 3.562e+05 | 0.0009269 | 9.334e+07 | 0.9999 | NA |
| B5_balanced | 1/1 | 8.401e-05 | 1.002 | 1.012 | 0.9995 | 76.26 | 117.3 | 5.656e+05 | 0.001471 | 9.334e+07 | 1 | NA |
| O3_balanced | 1/1 | 1.292e-05 | 1.002 | 1.012 | 0.9995 | 76.26 | 117.3 | 8.17e+05 | 0.002123 | 9.334e+07 | 1 | NA |

Все метрики и знаменатели — в runs.csv и aggregate.csv; NA означает неприменимость, причина в runs/<run_id>/metrics.json (na_reasons).
