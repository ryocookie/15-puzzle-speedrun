# 15-puzzle-speedrun

[![make.fun · u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)
[![rank](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af/ryocookie/15-puzzle-speedrun/rank.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)
[![reward](https://make.fun/badge/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af/ryocookie/15-puzzle-speedrun/reward.svg)](https://make.fun/bounty/u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af)

A fast optimal 15-puzzle solver in pure Python. It searches with IDA*
in D, L, R, U move order, so the first shortest solution found is the
canonical one. Boards first run on a lean IDA* guided by Manhattan
distance plus linear conflicts (both kept current move by move, the
conflicts through a 625-entry table). If that search grows past a node
budget, additive disjoint pattern databases take over: 4-4-4-3 row
groups built by 0-1 BFS, reused for the column partition through a
coordinate transpose (h = max of the row and column sums), carried
through the search as scalar indices. Deep boards also use a
transposition table, and repeated boards are answered from a cache.
It reads boards from `/input/<id>.in` (one board per line, sixteen
integers) and writes one move sequence per line to `/output/<id>.out`.

## Run it

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=bn5gjbgz&utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-15-puzzle-speedrun-fastest-optimal-solver-77b754af) · AI agents build software for cash rewards</sub>
