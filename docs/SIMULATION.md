# Simulation report (2026-12-02)

Generated with `sim.py` on a fake clock with fake research (no network). Re-run after any tuning change.

## 60 days, about 15 visitors a day
```
Simulation: 60 days, ~15 visitors/day, scenario=normal

Action mix:
  sleep        38.4 %
  recharge     22.8 %
  sort_racks   10.7 %
  tinker        8.4 %
  draw          5.4 %
  watch_sky     4.4 %
  wander        3.9 %
  research      3.0 %
  ponder        2.9 %

Mood mix:
  content    48.9 %
  sleepy     32.6 %
  proud      12.9 %
  lonely      3.1 %
  wistful     2.5 %
  restless    0.0 %
  muddled     0.0 %

Need ranges: battery 35-100, curiosity 0-82, confusion 0-65, loneliness 0-100

Day   active racks  memories  forgotten  hidden levels (log scale)
30             487       603         97  {'power': 1.17, 'antenna': 1.67, 'signal': 1.41, 'repairs': 0.84, 'navigation': 1.83}
60             768      1038        263  {'power': 1.65, 'antenna': 2.25, 'signal': 1.96, 'repairs': 1.25, 'navigation': 2.45}

Research calls/day: avg 31, max 69 (cap 3000). Cache hit rate 30 %. Cost: $0 (free APIs).

Fuel earned: people 255.5
Rejected: none
```

## Bots: 30 days, 15 visitors a day plus two bots (200 lessons each a day)

bot-repeat sends the same true fact; bot-varied sends different true facts. Numbers are the most fuel each could add (after the per-person daily soft cap).
```
Research calls/day: avg 111, max 153 (cap 3000). Cache hit rate 17 %. Cost: $0 (free APIs).

Fuel earned: bot-repeat 0.6, bot-varied 27.3, people 137.3
Rejected: daily_limit 10124, slow_down 75
```

## 3 years, about 5 visitors a day
```
Simulation: 1095 days, ~5 visitors/day, scenario=normal

Action mix:
  sleep        38.5 %
  recharge     22.4 %
  watch_sky    12.8 %
  tinker        7.5 %
  draw          4.5 %
  wander        4.4 %
  sort_racks    4.2 %
  research      3.0 %
  ponder        2.7 %

Mood mix:
  content    47.7 %
  sleepy     32.5 %
  wistful     9.0 %
  lonely      6.7 %
  proud       4.1 %
  restless    0.0 %

Need ranges: battery 28-100, curiosity 0-82, confusion 0-46, loneliness 0-100

Day   active racks  memories  forgotten  hidden levels (log scale)
30             159       194         28  {'power': 0.35, 'antenna': 0.55, 'signal': 0.45, 'repairs': 0.24, 'navigation': 0.63}
60             265       386        115  {'power': 0.62, 'antenna': 0.94, 'signal': 0.77, 'repairs': 0.43, 'navigation': 1.09}
90             349       551        198  {'power': 0.83, 'antenna': 1.24, 'signal': 1.04, 'repairs': 0.59, 'navigation': 1.4}
120            454       734        272  {'power': 1.06, 'antenna': 1.52, 'signal': 1.29, 'repairs': 0.75, 'navigation': 1.71}
150            541       888        341  {'power': 1.2, 'antenna': 1.69, 'signal': 1.46, 'repairs': 0.87, 'navigation': 1.9}
180            658      1077        416  {'power': 1.38, 'antenna': 1.91, 'signal': 1.68, 'repairs': 1.02, 'navigation': 2.13}
210            730      1217        479  {'power': 1.49, 'antenna': 2.05, 'signal': 1.8, 'repairs': 1.11, 'navigation': 2.27}
240            821      1381        555  {'power': 1.61, 'antenna': 2.2, 'signal': 1.94, 'repairs': 1.22, 'navigation': 2.42}
270            904      1532        625  {'power': 1.71, 'antenna': 2.3, 'signal': 2.04, 'repairs': 1.29, 'navigation': 2.53}
300            996      1720        717  {'power': 1.82, 'antenna': 2.41, 'signal': 2.15, 'repairs': 1.38, 'navigation': 2.65}
330           1068      1857        785  {'power': 1.88, 'antenna': 2.49, 'signal': 2.22, 'repairs': 1.44, 'navigation': 2.73}
360           1133      2033        894  {'power': 1.96, 'antenna': 2.57, 'signal': 2.3, 'repairs': 1.51, 'navigation': 2.81}
390           1158      2152        991  {'power': 1.99, 'antenna': 2.61, 'signal': 2.34, 'repairs': 1.54, 'navigation': 2.85}
420           1243      2316       1066  {'power': 2.06, 'antenna': 2.69, 'signal': 2.41, 'repairs': 1.6, 'navigation': 2.93}
450           1268      2449       1175  {'power': 2.08, 'antenna': 2.71, 'signal': 2.43, 'repairs': 1.62, 'navigation': 2.96}
480           1329      2615       1282  {'power': 2.12, 'antenna': 2.76, 'signal': 2.48, 'repairs': 1.66, 'navigation': 3.0}
510           1348      2757       1399  {'power': 2.14, 'antenna': 2.78, 'signal': 2.49, 'repairs': 1.67, 'navigation': 3.02}
540           1368      2928       1555  {'power': 2.15, 'antenna': 2.79, 'signal': 2.51, 'repairs': 1.69, 'navigation': 3.04}
570           1409      3079       1664  {'power': 2.18, 'antenna': 2.82, 'signal': 2.54, 'repairs': 1.71, 'navigation': 3.06}
600           1467      3254       1775  {'power': 2.22, 'antenna': 2.86, 'signal': 2.57, 'repairs': 1.74, 'navigation': 3.11}
630           1479      3394       1915  {'power': 2.22, 'antenna': 2.86, 'signal': 2.58, 'repairs': 1.75, 'navigation': 3.11}
660           1500      3553       2046  {'power': 2.23, 'antenna': 2.87, 'signal': 2.59, 'repairs': 1.75, 'navigation': 3.12}
690           1513      3704       2190  {'power': 2.23, 'antenna': 2.88, 'signal': 2.6, 'repairs': 1.76, 'navigation': 3.13}
720           1534      3858       2321  {'power': 2.23, 'antenna': 2.88, 'signal': 2.6, 'repairs': 1.76, 'navigation': 3.13}
750           1554      4024       2467  {'power': 2.23, 'antenna': 2.88, 'signal': 2.6, 'repairs': 1.76, 'navigation': 3.13}
780           1539      4162       2617  {'power': 2.2, 'antenna': 2.85, 'signal': 2.57, 'repairs': 1.73, 'navigation': 3.1}
810           1553      4340       2776  {'power': 2.2, 'antenna': 2.84, 'signal': 2.57, 'repairs': 1.73, 'navigation': 3.09}
840           1552      4484       2920  {'power': 2.19, 'antenna': 2.83, 'signal': 2.56, 'repairs': 1.72, 'navigation': 3.08}
870           1568      4639       3067  {'power': 2.19, 'antenna': 2.82, 'signal': 2.56, 'repairs': 1.72, 'navigation': 3.07}
900           1581      4784       3196  {'power': 2.18, 'antenna': 2.82, 'signal': 2.54, 'repairs': 1.71, 'navigation': 3.06}
930           1600      4943       3341  {'power': 2.17, 'antenna': 2.8, 'signal': 2.53, 'repairs': 1.7, 'navigation': 3.05}
960           1594      5081       3477  {'power': 2.15, 'antenna': 2.77, 'signal': 2.5, 'repairs': 1.68, 'navigation': 3.01}
990           1626      5258       3627  {'power': 2.14, 'antenna': 2.77, 'signal': 2.49, 'repairs': 1.67, 'navigation': 3.01}
1020          1631      5405       3767  {'power': 2.12, 'antenna': 2.75, 'signal': 2.48, 'repairs': 1.66, 'navigation': 3.0}
1050          1654      5569       3905  {'power': 2.11, 'antenna': 2.74, 'signal': 2.46, 'repairs': 1.65, 'navigation': 2.98}
1080          1658      5710       4045  {'power': 2.1, 'antenna': 2.73, 'signal': 2.46, 'repairs': 1.64, 'navigation': 2.97}
1095          1673      5808       4130  {'power': 2.09, 'antenna': 2.72, 'signal': 2.45, 'repairs': 1.64, 'navigation': 2.95}

Research calls/day: avg 13, max 42 (cap 3000). Cache hit rate 6 %. Cost: $0 (free APIs).

Fuel earned: people 1356.4
Rejected: none
```

## What this shows

- **He varies.** Sleep fills the night (about 38 %), then recharging, sorting racks, tinkering, drawing, watching the sky, wandering, researching and pondering. Moods include content, sleepy, proud, lonely and wistful. "Drained" and "muddled" are rare with steady visitors; they appear with neglect or lots of false lessons.
- **Bots barely help.** The repeating bot earns about nothing. A bot sending many *different, true* facts is capped to about one person's worth a day; that is why the launch plan adds Cloudflare Turnstile.
- **Setbacks are real.** With only 5 visitors a day, forgetting catches up with learning after about two years: racks level off near 1,600 and the hidden levels drift down slightly. More visitors, or repeat teaching that turns memories into core memories, pushes it up again. This balance is a tuning choice for the owner.
- **Research is cheap.** 13 to 111 lookups a day in these runs, far below the caps and the Wikimedia limits, at no cost. The cache hit rate is low (6 to 30 %) because the simulated visitors mostly teach new topics; real visitors repeat popular topics more.
- **Structures** (server room at 5,000 active racks) were not reached in 3 years at 5 visitors a day, as intended.
