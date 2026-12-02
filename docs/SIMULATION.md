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

## 3 years, about 5 visitors a day (after slowing fading, 2026-12-02)
```
Simulation: 1095 days, ~5 visitors/day, scenario=normal

Action mix:
  sleep        38.7 %
  recharge     22.2 %
  watch_sky    12.9 %
  tinker        7.6 %
  wander        4.4 %
  draw          4.3 %
  sort_racks    4.1 %
  research      3.0 %
  ponder        2.7 %

Mood mix:
  content    47.6 %
  sleepy     32.5 %
  wistful     9.2 %
  lonely      6.6 %
  proud       4.1 %
  restless    0.0 %

Need ranges: battery 28-100, curiosity 0-82, confusion 0-52, loneliness 0-100

Day   active racks  memories  forgotten  hidden levels (log scale)
30             166       194         19  {'power': 0.35, 'antenna': 0.55, 'signal': 0.45, 'repairs': 0.24, 'navigation': 0.63}
60             327       383         48  {'power': 0.62, 'antenna': 0.95, 'signal': 0.78, 'repairs': 0.43, 'navigation': 1.09}
90             443       547         99  {'power': 0.84, 'antenna': 1.24, 'signal': 1.04, 'repairs': 0.59, 'navigation': 1.41}
120            559       731        163  {'power': 1.06, 'antenna': 1.52, 'signal': 1.3, 'repairs': 0.76, 'navigation': 1.71}
150            639       886        239  {'power': 1.2, 'antenna': 1.7, 'signal': 1.47, 'repairs': 0.87, 'navigation': 1.91}
180            752      1073        318  {'power': 1.38, 'antenna': 1.92, 'signal': 1.68, 'repairs': 1.02, 'navigation': 2.13}
210            823      1212        380  {'power': 1.5, 'antenna': 2.06, 'signal': 1.8, 'repairs': 1.12, 'navigation': 2.27}
240            924      1379        449  {'power': 1.63, 'antenna': 2.21, 'signal': 1.96, 'repairs': 1.23, 'navigation': 2.44}
270           1019      1529        506  {'power': 1.74, 'antenna': 2.33, 'signal': 2.07, 'repairs': 1.32, 'navigation': 2.57}
300           1139      1715        569  {'power': 1.87, 'antenna': 2.48, 'signal': 2.22, 'repairs': 1.43, 'navigation': 2.72}
330           1236      1855        615  {'power': 1.96, 'antenna': 2.58, 'signal': 2.31, 'repairs': 1.51, 'navigation': 2.82}
360           1356      2031        668  {'power': 2.07, 'antenna': 2.7, 'signal': 2.42, 'repairs': 1.61, 'navigation': 2.95}
390           1425      2151        723  {'power': 2.14, 'antenna': 2.77, 'signal': 2.49, 'repairs': 1.67, 'navigation': 3.02}
420           1530      2314        776  {'power': 2.23, 'antenna': 2.88, 'signal': 2.59, 'repairs': 1.75, 'navigation': 3.12}
450           1611      2448        831  {'power': 2.3, 'antenna': 2.95, 'signal': 2.66, 'repairs': 1.81, 'navigation': 3.2}
480           1727      2612        880  {'power': 2.38, 'antenna': 3.04, 'signal': 2.75, 'repairs': 1.89, 'navigation': 3.29}
510           1816      2754        928  {'power': 2.45, 'antenna': 3.12, 'signal': 2.82, 'repairs': 1.95, 'navigation': 3.37}
540           1920      2925       1000  {'power': 2.52, 'antenna': 3.19, 'signal': 2.89, 'repairs': 2.02, 'navigation': 3.45}
570           2015      3076       1055  {'power': 2.58, 'antenna': 3.26, 'signal': 2.96, 'repairs': 2.07, 'navigation': 3.51}
600           2134      3252       1106  {'power': 2.65, 'antenna': 3.33, 'signal': 3.03, 'repairs': 2.14, 'navigation': 3.59}
630           2223      3393       1170  {'power': 2.7, 'antenna': 3.39, 'signal': 3.09, 'repairs': 2.18, 'navigation': 3.65}
660           2335      3553       1211  {'power': 2.77, 'antenna': 3.45, 'signal': 3.15, 'repairs': 2.24, 'navigation': 3.71}
690           2431      3705       1271  {'power': 2.82, 'antenna': 3.51, 'signal': 3.21, 'repairs': 2.29, 'navigation': 3.77}
720           2539      3857       1313  {'power': 2.87, 'antenna': 3.57, 'signal': 3.27, 'repairs': 2.34, 'navigation': 3.83}
750           2638      4022       1380  {'power': 2.92, 'antenna': 3.62, 'signal': 3.32, 'repairs': 2.39, 'navigation': 3.88}
780           2710      4159       1441  {'power': 2.96, 'antenna': 3.66, 'signal': 3.36, 'repairs': 2.42, 'navigation': 3.92}
810           2815      4338       1511  {'power': 3.01, 'antenna': 3.71, 'signal': 3.41, 'repairs': 2.47, 'navigation': 3.98}
840           2896      4483       1575  {'power': 3.05, 'antenna': 3.76, 'signal': 3.45, 'repairs': 2.51, 'navigation': 4.02}
870           2982      4636       1649  {'power': 3.09, 'antenna': 3.8, 'signal': 3.5, 'repairs': 2.55, 'navigation': 4.06}
900           3069      4781       1704  {'power': 3.13, 'antenna': 3.84, 'signal': 3.54, 'repairs': 2.58, 'navigation': 4.1}
930           3169      4942       1770  {'power': 3.17, 'antenna': 3.88, 'signal': 3.58, 'repairs': 2.62, 'navigation': 4.14}
960           3227      5078       1839  {'power': 3.2, 'antenna': 3.91, 'signal': 3.6, 'repairs': 2.65, 'navigation': 4.17}
990           3334      5254       1914  {'power': 3.24, 'antenna': 3.95, 'signal': 3.64, 'repairs': 2.68, 'navigation': 4.21}
1020          3410      5400       1982  {'power': 3.26, 'antenna': 3.98, 'signal': 3.67, 'repairs': 2.71, 'navigation': 4.24}
1050          3486      5562       2065  {'power': 3.29, 'antenna': 4.01, 'signal': 3.7, 'repairs': 2.74, 'navigation': 4.27}
1080          3552      5703       2142  {'power': 3.32, 'antenna': 4.04, 'signal': 3.73, 'repairs': 2.76, 'navigation': 4.3}
1095          3611      5800       2183  {'power': 3.34, 'antenna': 4.06, 'signal': 3.75, 'repairs': 2.78, 'navigation': 4.32}

Research calls/day: avg 13, max 42 (cap 3000). Cache hit rate 6 %. Cost: $0 (free APIs).

Fuel earned: people 1342.7
Rejected: none
```

## What this shows

- **He varies.** Sleep fills the night (about 38 %), then recharging, sorting racks, tinkering, drawing, watching the sky, wandering, researching and pondering. Moods include content, sleepy, proud, lonely and wistful. "Drained" and "muddled" are rare with steady visitors; they appear with neglect or lots of false lessons.
- **Bots barely help.** The repeating bot earns about nothing. A bot sending many *different, true* facts is capped to about one person's worth a day; that is why the launch plan adds Cloudflare Turnstile.
- **Setbacks are real but gentle.** After the owner asked for slower fading (half-lives about 3x longer), 5 visitors a day still grows him steadily: about 3,500 active racks after 3 years, with hidden levels still rising. Forgotten memories still happen (about a third), mostly hearsay and unsure lessons.
- **Research is cheap.** 13 to 111 lookups a day in these runs, far below the caps and the Wikimedia limits, at no cost. The cache hit rate is low (6 to 30 %) because the simulated visitors mostly teach new topics; real visitors repeat popular topics more.
- **Structures** (server room at 5,000 active racks) were not reached in 3 years at 5 visitors a day, as intended.
