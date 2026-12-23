# exp2 — research

Этап: choice. Исторический выбор параметров, N=48, окна 30/60/5 с, seeds 204, 206, 207.

Прогонов запланировано: 3; ok: 3; failed: 0; missing: 0.
Окна: warm-up / измерение / drain — см. столбцы warmup_s, measure_s, drain_s в runs.csv.

## RF3_N48 (main)

| метод | прогонов | stretch_violation_eps0.1 | stretch_mean | stretch_p95 | pdr | delay_mean_ms | delay_p95_ms | control_traffic_bps | control_overhead_ratio | goodput_bps | topology_jaccard_mean | convergence100_mean_s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| O3_P60 | 3/3 | 0.1888 | 1.117 | 1.528 | 0.7027 | 822.1 | 1907 | 6.138e+05 | 0.0008269 | 1.528e+08 | 1 | NA |

Все метрики и знаменатели — в runs.csv и aggregate.csv; NA означает неприменимость, причина в runs/<run_id>/metrics.json (na_reasons).
