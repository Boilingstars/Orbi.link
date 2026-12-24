# Пилот модели

Выбор: queue=raw, coalesce=False, high_rho=0.3
Опорная область подтверждена: True

- O1: EMA did not reduce loop-loss share (0.5 -> 0.5)

## Прогоны

smooth smooth_b1.0 B3_threshold s90 ema pdr=1.0 viol=0.00185546875 loop=0 upd/s=8.3 rec/s=30.6
repro repro_b1.0_k0.0 B3_threshold s90 raw pdr=1.0 viol=0.004296875 loop=0 upd/s=21.2 rec/s=81.45
repro repro_b1.0_k0.1 B3_threshold s90 raw pdr=1.0 viol=0.0068359375 loop=0 upd/s=22.15 rec/s=84.85
smooth smooth_b1.0 B3_threshold s90 raw pdr=1.0 viol=0.0068359375 loop=0 upd/s=22.15 rec/s=84.85
smooth smooth_b1.25 B3_threshold s90 ema pdr=0.9960943621108014 viol=0.11865234375 loop=1645 upd/s=29.05 rec/s=113.15
smooth smooth_b1.0 O1 s90 ema pdr=1.0 viol=0.00107421875 loop=0 upd/s=33.9 rec/s=74.45
repro repro_b1.25_k0.0 B3_threshold s90 raw pdr=0.9776322099974833 viol=0.1203125 loop=9421 upd/s=42.05 rec/s=161.7
repro repro_b1.25_k0.1 B3_threshold s90 raw pdr=0.9767204987820108 viol=0.14248046875 loop=9805 upd/s=45.85 rec/s=175.8
smooth smooth_b1.25 B3_threshold s90 raw pdr=0.9767204987820108 viol=0.14248046875 loop=9805 upd/s=45.85 rec/s=175.8
smooth smooth_b1.25 O1 s90 ema pdr=0.9975379048686328 viol=0.11015625 loop=1037 upd/s=65.4 rec/s=109.5
repro repro_b1.0_k0.0 O1 s90 raw pdr=1.0 viol=0.005078125 loop=0 upd/s=76.8 rec/s=110.9
repro repro_b1.0_k0.1 O1 s90 raw pdr=1.0 viol=0.005859375 loop=0 upd/s=80.55 rec/s=113.65
smooth smooth_b1.0 O1 s90 raw pdr=1.0 viol=0.005859375 loop=0 upd/s=80.55 rec/s=113.65
repro repro_b1.25_k0.0 O1 s90 raw pdr=0.9791398574501526 viol=0.13046875 loop=8786 upd/s=91.7 rec/s=132.8
smooth smooth_b1.25 O1 s90 raw pdr=0.9747451244818204 viol=0.142578125 loop=10637 upd/s=95.05 rec/s=141.9
repro repro_b1.25_k0.1 O1 s90 raw pdr=0.9747451244818204 viol=0.142578125 loop=10637 upd/s=95.05 rec/s=141.9
smooth smooth_b1.0 B3_threshold s91 ema pdr=1.0 viol=0.00400390625 loop=0 upd/s=7.8 rec/s=28.6
smooth smooth_b1.0 B3_threshold s91 raw pdr=0.999964393043825 viol=0.00625 loop=15 upd/s=20.65 rec/s=77.75
smooth smooth_b1.25 B3_threshold s91 ema pdr=0.9981270741051972 viol=0.10146484375 loop=789 upd/s=27.9 rec/s=108.8
smooth smooth_b1.0 O1 s91 ema pdr=1.0 viol=0.004296875 loop=0 upd/s=33.9 rec/s=74.5
smooth smooth_b1.25 B3_threshold s91 raw pdr=0.9755237783253337 viol=0.16953125 loop=10311 upd/s=43.5 rec/s=166.65
smooth smooth_b1.0 O1 s91 raw pdr=1.0 viol=0.0080078125 loop=0 upd/s=80.1 rec/s=113.7
smooth smooth_b1.25 O1 s91 ema pdr=0.9981080837285705 viol=0.11455078125 loop=797 upd/s=65.2 rec/s=108.8
smooth smooth_b1.25 O1 s91 raw pdr=0.9768554784862771 viol=0.17294921875 loop=9750 upd/s=96.65 rec/s=143.75
coalesce smooth_b1.0 O1 s91 raw pdr=1.0 viol=0.0080078125 loop=0 upd/s=80.1 rec/s=113.7
coalesce smooth_b1.0 O1 s90 raw pdr=1.0 viol=0.005859375 loop=0 upd/s=80.55 rec/s=113.65
coalesce smooth_b1.25 O1 s90 raw pdr=0.9747451244818204 viol=0.142578125 loop=10637 upd/s=95.05 rec/s=141.9
coalesce smooth_b1.25 O1 s91 raw pdr=0.9768554784862771 viol=0.17294921875 loop=9750 upd/s=96.65 rec/s=143.75
range range_r0.2 B3_threshold s91 raw pdr=1.0 viol=0.0 loop=0 upd/s=8.25 rec/s=30.15
range range_r0.2 B3_threshold s90 raw pdr=1.0 viol=0.00029296875 loop=0 upd/s=8.35 rec/s=30.6
range range_r0.2 B5 s90 raw pdr=1.0 viol=0.0001953125 loop=0 upd/s=26.4 rec/s=69.4
range range_r0.3 B3_threshold s90 raw pdr=1.0 viol=0.0068359375 loop=0 upd/s=22.15 rec/s=84.85
range range_r0.2 O1 s90 raw pdr=1.0 viol=0.0001953125 loop=0 upd/s=54.05 rec/s=84.95
range range_r0.3 B5 s90 raw pdr=0.9998979073378508 viol=0.0064453125 loop=43 upd/s=41.9 rec/s=80.75
range range_r0.35 B3_threshold s90 raw pdr=0.99750522458066 viol=0.0708984375 loop=1226 upd/s=36.9 rec/s=141.75
range range_r0.2 B5 s91 raw pdr=1.0 viol=0.0 loop=0 upd/s=22.9 rec/s=67.55
range range_r0.3 O1 s90 raw pdr=1.0 viol=0.005859375 loop=0 upd/s=80.55 rec/s=113.65
range range_r0.35 B5 s90 raw pdr=0.9978816792728117 viol=0.076953125 loop=1041 upd/s=61.65 rec/s=97.7
range range_r0.2 O1 s91 raw pdr=1.0 viol=0.0 loop=0 upd/s=50.6 rec/s=83.25
range range_r0.4 B3_threshold s90 raw pdr=0.992438647466849 viol=0.212890625 loop=4247 upd/s=63.9 rec/s=246.8
range range_r0.3 B3_threshold s91 raw pdr=0.999964393043825 viol=0.00625 loop=15 upd/s=20.65 rec/s=77.75
range range_r0.35 O1 s90 raw pdr=0.9966078379901796 viol=0.08564453125 loop=1667 upd/s=99.6 rec/s=141.3
range range_r0.4 B5 s90 raw pdr=0.9930956145223547 viol=0.210546875 loop=3878 upd/s=81.95 rec/s=124.0
range range_r0.3 B5 s91 raw pdr=1.0 viol=0.00654296875 loop=0 upd/s=42.5 rec/s=80.65
range range_r0.4 O1 s90 raw pdr=0.992522326197496 viol=0.2181640625 loop=4200 upd/s=117.1 rec/s=177.75
range range_r0.3 O1 s91 raw pdr=1.0 viol=0.0080078125 loop=0 upd/s=80.1 rec/s=113.7
range range_r0.35 B3_threshold s91 raw pdr=0.996990936187095 viol=0.1078125 loop=1479 upd/s=37.75 rec/s=145.35
range range_r0.35 B5 s91 raw pdr=0.9964395796669481 viol=0.0998046875 loop=1750 upd/s=61.15 rec/s=99.7
range range_r0.35 O1 s91 raw pdr=0.9975728105958109 viol=0.09169921875 loop=1193 upd/s=97.95 rec/s=140.95
range range_r0.4 B3_threshold s91 raw pdr=0.992153302537538 viol=0.24716796875 loop=4408 upd/s=61.85 rec/s=235.5
range range_r0.4 O1 s91 raw pdr=0.9929240874742997 viol=0.2595703125 loop=3975 upd/s=116.5 rec/s=176.8
range range_r0.4 B5 s91 raw pdr=0.991305973138234 viol=0.262109375 loop=4884 upd/s=84.45 rec/s=128.7
range range_r0.5 B3_threshold s90 raw pdr=0.5053420264096342 viol=0.89755859375 loop=139335 upd/s=192.6 rec/s=671.85
range range_r0.5 O1 s90 raw pdr=0.4962174294470839 viol=0.899609375 loop=132367 upd/s=189.35 rec/s=503.75
range range_r0.5 B5 s90 raw pdr=0.5105273951532966 viol=0.90947265625 loop=144186 upd/s=188.5 rec/s=481.9
range range_r0.5 B3_threshold s91 raw pdr=0.5329060534949421 viol=0.88681640625 loop=133829 upd/s=193.15 rec/s=672.6
range range_r0.5 B5 s91 raw pdr=0.49473850587806434 viol=0.88330078125 loop=144437 upd/s=188.8 rec/s=482.7
range range_r0.5 O1 s91 raw pdr=0.5092129545247426 viol=0.89853515625 loop=142933 upd/s=188.85 rec/s=504.05
confirm confirm_r0.3 B3_threshold s90 raw pdr=0.9998601884691032 viol=0.010416666666666666 loop=149 upd/s=24.366666666666667 rec/s=93.66666666666667
confirm confirm_r0.3 O1 s90 raw pdr=0.9998744065908893 viol=0.0078125 loop=133 upd/s=87.26666666666667 rec/s=117.85
confirm confirm_r0.3 B3_threshold s91 raw pdr=0.9998505002309732 viol=0.010416666666666666 loop=155 upd/s=24.166666666666668 rec/s=93.56666666666666
confirm confirm_r0.3 O1 s91 raw pdr=0.9998781853733856 viol=0.018229166666666668 loop=127 upd/s=87.88333333333334 rec/s=118.96666666666667
