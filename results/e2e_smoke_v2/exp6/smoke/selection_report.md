# Exp6 — подбор гиперпараметров (smoke)

Критерий: минимум `control_traffic_bps_per_node` (среднее по калибровочным сценариям), ограничение: среднее по seed `stretch_violation_eps0.1` ≤ 0.05 в каждом калибровочном сценарии.
Калибровочные seed: [100]; валидационные seed: [150].

**Профиль smoke: укороченные прогоны, параметры не считаются оптимизированными.**

## O1 (база O1)

Кандидатов: 4, допустимых: 4. Статус выбора: **FEASIBLE**.
Выбран `O1#003`: threshold.theta_s=0.003, period_s=10.0; среднее control_traffic_bps_per_node = 1381, худшее нарушение = 0.

| кандидат | параметры | допустим | среднее R_ctrl, bit/s | худшее нарушение |
|---|---|---|---:|---:|
| O1#003 | threshold.theta_s=0.003, period_s=10.0 | да | 1381 | 0 |
| O1#002 | threshold.theta_s=0.003, period_s=2.0 | да | 3.133e+04 | 0 |
| O1#001 | threshold.theta_s=0.0003, period_s=10.0 | да | 4.257e+04 | 0 |
| O1#000 | threshold.theta_s=0.0003, period_s=2.0 | да | 6.12e+04 | 0 |

Валидация выбранной конфигурации (среднее по seed):

| сценарий | нарушение | R_ctrl, bit/s | PDR |
|---|---:|---:|---:|
| failures_N48 | 0 | 1691 | 0.9931 |
| moderate_N48 | 0 | 1070 | 0.9999 |

## B3_threshold (база B3_threshold)

Кандидатов: 2, допустимых: 2. Статус выбора: **FEASIBLE**.
Выбран `B3_threshold#001`: weight_threshold_s=0.002, refresh_s=30.0; среднее control_traffic_bps_per_node = 2868, худшее нарушение = 0.

| кандидат | параметры | допустим | среднее R_ctrl, bit/s | худшее нарушение |
|---|---|---|---:|---:|
| B3_threshold#001 | weight_threshold_s=0.002, refresh_s=30.0 | да | 2868 | 0 |
| B3_threshold#000 | weight_threshold_s=0.001 | да | 1.147e+04 | 0 |

Валидация выбранной конфигурации (среднее по seed):

| сценарий | нарушение | R_ctrl, bit/s | PDR |
|---|---:|---:|---:|
| failures_N48 | 0 | 3999 | 0.9929 |
| moderate_N48 | 0 | 4115 | 0.9999 |

## B5 (база B5)

Кандидатов: 2, допустимых: 2. Статус выбора: **FEASIBLE**.
Выбран `B5#001`: weight_threshold_s=0.002, weight_period_s=5.0; среднее control_traffic_bps_per_node = 1.22e+04, худшее нарушение = 0.

| кандидат | параметры | допустим | среднее R_ctrl, bit/s | худшее нарушение |
|---|---|---|---:|---:|
| B5#001 | weight_threshold_s=0.002, weight_period_s=5.0 | да | 1.22e+04 | 0 |
| B5#000 | weight_threshold_s=0.001 | да | 1.876e+04 | 0 |

Валидация выбранной конфигурации (среднее по seed):

| сценарий | нарушение | R_ctrl, bit/s | PDR |
|---|---:|---:|---:|
| failures_N48 | 0 | 1.22e+04 | 0.993 |
| moderate_N48 | 0 | 1.249e+04 | 1 |

## O2 (база O2)

Кандидатов: 8, допустимых: 8. Статус выбора: **FEASIBLE**.
Выбран `O2#000`: threshold.alpha=0.0, threshold.beta=0.0, threshold.gamma=0.0; среднее control_traffic_bps_per_node = 1381, худшее нарушение = 0.

| кандидат | параметры | допустим | среднее R_ctrl, bit/s | худшее нарушение |
|---|---|---|---:|---:|
| O2#000 | threshold.alpha=0.0, threshold.beta=0.0, threshold.gamma=0.0 | да | 1381 | 0 |
| O2#001 | threshold.alpha=0.0, threshold.beta=0.0, threshold.gamma=1.0 | да | 1381 | 0 |
| O2#004 | threshold.alpha=1.0, threshold.beta=0.0, threshold.gamma=0.0 | да | 1381 | 0 |
| O2#005 | threshold.alpha=1.0, threshold.beta=0.0, threshold.gamma=1.0 | да | 1381 | 0 |
| O2#002 | threshold.alpha=0.0, threshold.beta=1.0, threshold.gamma=0.0 | да | 1693 | 0 |
| O2#003 | threshold.alpha=0.0, threshold.beta=1.0, threshold.gamma=1.0 | да | 1693 | 0 |
| O2#006 | threshold.alpha=1.0, threshold.beta=1.0, threshold.gamma=0.0 | да | 1693 | 0 |
| O2#007 | threshold.alpha=1.0, threshold.beta=1.0, threshold.gamma=1.0 | да | 1693 | 0 |

Валидация выбранной конфигурации (среднее по seed):

| сценарий | нарушение | R_ctrl, bit/s | PDR |
|---|---:|---:|---:|
| failures_N48 | 0 | 1691 | 0.9931 |
| moderate_N48 | 0 | 1070 | 0.9999 |

## O2 против O1

Лучший фиксированный: O1#003 (threshold.theta_s=0.003, period_s=10.0), статус FEASIBLE, R_ctrl = 1381, нарушение = 0.

| кандидат | параметры | R_ctrl, bit/s | худшее нарушение |
|---|---|---:|---:|
| O2#000 | threshold.alpha=0.0, threshold.beta=0.0, threshold.gamma=0.0 | 1381 | 0 |
| O2#001 | threshold.alpha=0.0, threshold.beta=0.0, threshold.gamma=1.0 | 1381 | 0 |
| O2#002 | threshold.alpha=0.0, threshold.beta=1.0, threshold.gamma=0.0 | 1693 | 0 |
| O2#003 | threshold.alpha=0.0, threshold.beta=1.0, threshold.gamma=1.0 | 1693 | 0 |
| O2#004 | threshold.alpha=1.0, threshold.beta=0.0, threshold.gamma=0.0 | 1381 | 0 |
| O2#005 | threshold.alpha=1.0, threshold.beta=0.0, threshold.gamma=1.0 | 1381 | 0 |
| O2#006 | threshold.alpha=1.0, threshold.beta=1.0, threshold.gamma=0.0 | 1693 | 0 |
| O2#007 | threshold.alpha=1.0, threshold.beta=1.0, threshold.gamma=1.0 | 1693 | 0 |

