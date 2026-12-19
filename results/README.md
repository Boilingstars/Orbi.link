# Словарь результатов

Всё в этом каталоге пишется командами `py -3 -m orbilink ...`; вручную не правится.
Каталог в `.gitignore`, кроме этого файла.

## Каталоги

```text
results/
  campaign_manifest.json            статус каждой серии и профиля, хеш исходников
  tapes/<tape_hash>.json|.npz       лента событий: определение трафика, отказы, помехи, ошибка орбиты
  validation/<profile>/             диагностика группировок
    constellations.csv              одна строка на N
    topology_timeseries.csv         ряды по времени для каждого N
    report.md                       PASS/FAIL и таблица
  <experiment>/<profile>/           серия: exp1, exp7-pilot, exp6, exp3, exp2, exp7-final, exp4, sensitivity
    manifest.json                   план прогонов, оценка ресурсов, окружение, фильтры, untuned
    runs.csv                        одна строка на запланированный прогон (ok / failed / missing)
    aggregate.csv                   агрегаты по seed для (phase, scenario, series, level, n, method, protocol_config_id)
    control_breakdown.csv           служебный трафик по типам сообщений, все прогоны
    events.csv                      отказы и трекеры сходимости, все прогоны
    metrics_timeseries.csv          ряды по снимкам, все прогоны
    summary.md                      сводка на русском; для exp1 — вердикт скрининга
    runs/<run_id>/                  metrics.json, status.json, control.csv, events.csv, timeseries.csv
    logs/<run_id>.log               старт, итог, traceback при ошибке
  exp6/<profile>/                   дополнительно: hyperparameter_candidates.csv, feasible_candidates.csv,
                                    selection_report.md, frozen_protocols.yaml
```

`run_id = <scenario>__<method>__s<seed>__<10 символов хеша>`. Хеш покрывает версию исходников,
конфиги, сценарий, параметры метода, seed, профиль и окна. Каталог прогона вне текущего манифеста
(старый код или конфиг) в таблицы не входит; `summary.md` сообщает их число.

## NA, inf, null

| Где | Неприменимо | Бесконечность |
|---|---|---|
| `metrics.json` | `null`, причина в `na_reasons[<метрика>]` | `null` в `row`, имя метрики в списке `inf_metrics` |
| CSV | `NA` | `inf` / `-inf` |

Неприменимая метрика никогда не пишется нулём. Типичные причины: `no_packets_in_cohort`,
`no_delivered_packets`, `no_unplanned_change_in_window`, `criterion_is_not_delay` (B1, B2),
`not_performed_by_method` (например, SPF-время у Oracle без пересчёта), `no_stretch_samples`.
Логические значения в CSV — `true`/`false`, числа — `%.6g`.

## Окна и когорта

Прогон: warm-up `[0, W)`, измерение `[W, W+M)`, drain `[W+M, W+M+D)`.
PDR, PLR, задержка, джиттер, число переходов — по когорте пакетов, рождённых в окне измерения
и прослеженных до конца drain. Goodput, пропускная способность, служебный трафик, счётчики
протокола — по событиям внутри окна измерения. Снимки метрик (stretch, точность, AoI, очереди) —
по одному случайному моменту в каждом интервале `snapshot_interval_s`; моменты задаёт seed и они
общие для всех методов. Ряды CSV пишутся не чаще `timeseries_interval_s`.

## Колонки `runs.csv`

### Идентичность

`experiment, profile, phase (main | calibration | validation), run_id, status (ok | failed | missing),
scenario, series, level, n, method, protocol, method_status (baseline | proposed | oracle, суффикс _untuned),
tuned, protocol_config_id, seed, tape_hash, radio, dynamic, rho, burst_multiplier, traffic_profile,
interference_ratio, background_interference_ratio, interference_rate_per_orbit, isl_failure_rate_per_orbit,
sat_failure_rate_per_orbit, orbit_error_rad, buffer_bytes, lambda_node_pkt_s, tape_offered_load_bps,
isl_failure_intervals, sat_failure_intervals, interference_episodes, warmup_s, measure_s, drain_s,
orbital_period_s, error`.

### Доставка (когорта)

| Колонка | Смысл |
|---|---|
| `generated, delivered, lost, unfinished` | `unfinished` — остаток `generated − delivered − lost` |
| `packets_in_system` | когортные пакеты, которые ещё в очереди, на линии или в будущем прибытии |
| `conservation_ok` | `delivered + lost + packets_in_system = generated`; исчезнувший пакет даёт false |
| `fluid_generated_bits, fluid_delivered_bits, fluid_lost_bits, fluid_unfinished_bits` | объём фона в hybrid; это не пакетный PDR. При нулевой доле проб пакетные метрики — `NA` |
| `duplicates_delivered` | лишние учёты сверх `generated` |
| `pdr, plr` | доли от `generated` |
| `pdr_ends_up` | PDR только для пар, у которых оба конца живы при рождении пакета |
| `lost_<причина>` | `buffer_overflow, ttl, max_age, no_route, loop, link_down` (линия мертва в момент старта передачи), `link_break` (оборвалась в полёте), `node_down, src_down` |
| `conservation_ok` | инвариант выполнен |

### Задержка

`delay_mean_ms, delay_max_ms` — точные; `delay_median_ms, delay_p95_ms, delay_p99_ms` — по выборке
(точные, пока доставлено не больше `reservoir_size`; флаг `delay_quantiles_exact`).
`delay_{queue,serialization,propagation,processing}_mean_ms` — разложение. `jitter_ms` — среднее
`|D_i − D_{i−1}|` соседних доставок одного потока (src, dst), `jitter_pairs` — число разностей.
`hop_count_mean, hop_count_p95`.

### Пропускная способность и служебный трафик (окно измерения)

`offered_load_bps, goodput_bps, transmit_throughput_bps, data_tx_bps, control_traffic_bps,
control_traffic_bps_per_node, control_packets_tx_per_s, control_overhead_ratio` (служебные биты / все биты),
`control_bits_per_delivered_bit, total_bits_per_delivered_bit, attempted_bits_dead_link` (биты, ушедшие
в мёртвую линию; в трафик не входят), `utilization`, `control_bps_per_link_{mean,p95,max}`,
`control_bits_{warmup,measure,drain}`.

Счётчики рассылки: `updates_initiated_per_s, records_initiated_per_s, forwarded_update_copies,
retransmissions, duplicate_updates, lost_updates` (исчерпаны повторы), `abandoned_updates_link_down`,
`hello_packets, ack_packets, control_dropped_packets, control_not_sent, rerouted_on_detection, loop_revisits`.
Orbi.link: `orbi_weight_clamped` (поднято до `d~/c`), `orbi_weight_fallback`, `orbi_incompatible_version`.

### Маршруты (снимки)

`stretch_*`: путь источника по его собственной оценке, оценённый истинными весами этого же прогона
(с его очередями), делённый на истинный оптимум на том же снимке. Не найденный или проходящий по
мёртвой линии путь — `inf`. Пара без истинного пути в знаменатель не входит (`stretch_unreachable_pairs`).
`stretch_samples, stretch_inf_count, stretch_below_one_count` (должно быть 0), `path_not_found_fraction,
path_invalid_fraction, stretch_finite_{mean,median,p95,p99}, stretch_{mean,median,p95,p99}` (с `inf`),
`stretch_violation_eps{0.05,0.1,0.2}` = доля выборок с `S > 1 + eps`. `stretch_installed_*` — то же для
дерева, установленного в кеше SPF узла, а не для свежего пересчёта. `route_changes_per_pair_s`.

### Точность состояния и возраст информации (выборка узлов)

`topology_{jaccard,precision,recall,fp_rate,fn_rate}_mean`; `weight_mae_ms, weight_rmse_ms,
weight_rel_err_mean, weight_coverage_mean` (NA для B1/B2); `aoi_{avail,weight}_{mean,p95}_s`,
`aoi_missing_{avail,weight}_fraction`.

### Очереди и канал

`queue_bits_{mean,p95,max}, queue_pkts_{mean,p95}, buffer_drops, queue_wait_mean_ms,
snr_db_{p5,median,p95}, capacity_mbps_mean, active_directed_isl_mean, planned_link_changes,
forecast_link_changes, unplanned_link_changes`.

### Сходимость после внеплановых изменений

`convergence_events, convergence_censored` (100 % не достигнуто до закрытия), `convergence_skipped`
(не хватило активных слотов), `convergence_partitioning_events` (от владельца недостижима часть
работающих КА; выборка наблюдателей на этот флаг не влияет), `convergence_without_observers`,
`convergence{90,95,100}_mean_s` и `_p95_s` — от физического события, `convergence{90,95,100}_from_detect_mean_s` —
от обнаружения владельцем, `detection_latency_mean_s`. Запись закрывается при 100 %, при новом изменении
того же ребра, при плановом переключении и в конце окна. `physical_outage_mean_s` — длительность отказов,
заставших элемент включённым. `isl_failures_hitting_active`, `sat_failures_hitting_active` — сколько отказов
ленты попало в работающий элемент; `isl_failure_intervals` — сколько интервалов задано, включая уже выключенные.

### Вычисления и память

`spf_s_{count,mean,p95}, lsdb_update_s_*, forecast_step_s_*, threshold_update_s_*` (секунды реального
времени на операцию), `spf_per_s_per_node, forecast_single_node_s, logical_memory_bytes_per_node,
peak_rss_bytes, wall_clock_s, events_processed, sim_time_s`.

## `aggregate.csv`

Для каждой метрики `m`: `m__n` (число прогонов со значением), `m__mean, m__median`, и при ≥ 2 конечных
значениях — `m__std, m__ci95_low, m__ci95_high` (t-распределение Стьюдента). `m__inf_runs` — число прогонов
с `inf`; при них CI не считается. `runs_planned, runs_completed`.

## `control_breakdown.csv`

`message_type` (`lsa, avail, orbi, hello, ack`), `transmissions, bits, bits_per_s, retransmissions, received,
dropped, attempts_on_dead_link, initiated` — за окно измерения, плюс `run_id, scenario, n, method, seed`.

## `events.csv`

Строки `isl_failure_start/end`, `sat_failure_start/end`: `t_s, element, active_before, phase`.
Строки `convergence`: `t_s` (момент события), `element` (направленное ребро), `owner, change (up/down), cause,
sampled_reachable_nodes, partition, detection_latency_s, conv90_s, conv95_s, conv100_s, censored,
superseded` (перекрыто следующим изменением того же ребра), `closed_at_s`.

## `metrics_timeseries.csv`

На каждом снимке: `t_s, phase, stretch_violation_eps0.1, stretch_samples, jaccard_mean,
control_traffic_bps` (с прошлого снимка), `delivered_cohort, queue_bits_mean, active_directed_isl`.

## Exp6

`hyperparameter_candidates.csv` — кандидат × калибровочный сценарий: средние по seed ограничения
(`stretch_violation_eps0.1_mean`), цели (`control_traffic_bps_mean`), PDR, задержки, goodput;
`feasible_overall, objective_over_scenarios, worst_violation`. `feasible_candidates.csv` — только допустимые.
`frozen_protocols.yaml` — `configs/protocols.yaml` с победителями, копиями `<id>_untuned` и `frozen_metadata`
(хеш исходников, хеш набора калибровочных прогонов, seed, правило выбора, статус FEASIBLE или
NO_FEASIBLE_CONFIG). Файл smoke-профиля помечен `untuned_smoke: true` и для full-серий не годится.
