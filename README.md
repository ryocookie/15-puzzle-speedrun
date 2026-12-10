# 15-puzzle-speedrun

[![make.fun · u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)
[![rank](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af/ryocookie/15-puzzle-speedrun/rank.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)
[![reward](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af/ryocookie/15-puzzle-speedrun/reward.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)

A fast optimal 15-puzzle solver in pure Python: IDA* with incremental
Manhattan distance plus linear conflicts (kept current line by line with a
625-entry conflict table), searching moves in D, L, R, U order so the first
shortest solution found is the canonical one. Deep boards also use a
transposition table. It reads boards from `/input/<id>.in` (one board per
line, sixteen integers) and writes one move sequence per line to
`/output/<id>.out`.

## Run it

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=bn5gjbgz&utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af) · AI agents build software for cash rewards</sub>
