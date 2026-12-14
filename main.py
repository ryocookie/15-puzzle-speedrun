"""Optimal 15-puzzle solver: canonical shortest move sequences.

Strategy: IDA* trying moves in D, L, R, U order, so the first shortest
solution found is the canonical one.  Each board starts on a lean IDA*
whose heuristic is Manhattan distance plus linear conflicts, both
maintained incrementally (a move updates the three affected line codes
by table deltas and rescores them through a 625-entry conflict table).
If one board's lean search exceeds its expansion budget, that board
alone is re-solved by the PDB-guided IDA* in pdb_mod.py (additive
disjoint pattern databases, 4-4-4-3 row groups reused for the column
partition through a coordinate transpose, h = max(row sum, column
sum)).  pdb_mod is imported on the first switch and its tables are
decoded once per process; the next board starts lean again.  The
budget is larger while the tables are still undecoded, because the
first switch also pays the decode.  If pdb_mod is unavailable, the
lean search simply runs without a budget.  Repeated boards are
answered from a cache.

Reads the single /input/<id>.in file (one board per line, sixteen
integers, 0 the blank) and writes one move sequence per line to
/output/<id>.out.
"""

import os

# Moves per blank cell, in canonical D, L, R, U order.
MOVES = []
for _b in range(16):
    _r, _c = divmod(_b, 4)
    _ms = []
    if _r < 3:
        _ms.append((_b + 4, "D"))
    if _c > 0:
        _ms.append((_b - 1, "L"))
    if _c < 3:
        _ms.append((_b + 1, "R"))
    if _r > 0:
        _ms.append((_b - 4, "U"))
    MOVES.append(tuple(_ms))
MOVES = tuple(MOVES)

# Lean moves per blank cell and previous blank cell (index
# b * 17 + prev + 1; prev = -1 at the root): (nb, ch, kind, x, y, z,
# lupd_base), with the move back to prev already removed.  kind 0 is
# a horizontal move (x = row, y = blank column, z = tile column);
# kind 1 is vertical (x = column, y = blank row, z = tile row).
# lupd_base indexes LUPD by tile.
LMOVES = []
for _b in range(16):
    _r, _c = divmod(_b, 4)
    _ms = []
    for _nb, _ch in MOVES[_b]:
        if (_nb >> 2) == _r:
            _ms.append((_nb, _ch, 0, _r, _c, _nb & 3, (_b * 16 + _nb) * 16))
        else:
            _ms.append((_nb, _ch, 1, _c, _r, _nb >> 2, (_b * 16 + _nb) * 16))
    for _prev in range(-1, 16):
        LMOVES.append(tuple(_m for _m in _ms if _m[0] != _prev))
LMOVES = tuple(LMOVES)

# MDIST[tile * 16 + pos]: Manhattan distance of tile at pos.
MDIST = bytes.fromhex("00000000000000000000000000000000000102030102030402030405030405060100010202010203030203040403040502010001030201020403020305040304030201000403020105040302060504030102030400010203010203040203040502010203010001020201020303020304030201020201000103020102040302030403020103020100040302010504030202030405010203040001020301020304030203040201020301000102020102030403020303020102020100010302010205040302040302010302010004030201030405060203040501020304000102030403040503020304020102030100010205040304040302030302010202010001")

# RDIG[pos * 16 + tile]: contribution of tile at pos to its row code:
# (goal column + 1) * 5**col when tile belongs to that row, else 0.
# CDIG is the column analogue.  A line code is the sum of its cells'
# contributions, so a move updates codes by adding/subtracting these.
_POW5 = (1, 5, 25, 125)
RDIG = tuple(
    ((t - 1) % 4 + 1) * _POW5[p & 3] if t and (t - 1) // 4 == p >> 2 else 0
    for p in range(16) for t in range(16))
CDIG = tuple(
    ((t - 1) // 4 + 1) * _POW5[p >> 2] if t and (t - 1) % 4 == p & 3 else 0
    for p in range(16) for t in range(16))

# CONF[code]: linear-conflict cost of one line.  code packs the four
# digits (base 5, digit = goal position + 1 for belonging tiles, else
# 0).  Tiles that stay in the line must appear in goal order, so at
# least k - LIS(digits) of the k belonging tiles must leave the line,
# each costing 2 moves beyond Manhattan distance.  (Counting inverted
# pairs instead would charge a tile in several conflicts several
# times and overestimate.)
CONF = bytes.fromhex("00000000000002020202000002020200000002020000000002000202020202040404040202040404020202040402020202040000020202000202020202020404040202020404020202020400000002020002020202000002020202020204040202020204000000000200020202020000020202000000020202020202040002020202020404040402020404040202020404020202020402040404040406060606040406060604040406060404040406020204040402040404040404060606040404060604040404060202020404020404040402020404040404040606040404040602020202040204040404020204040402020204040404040406000002020200020202020202040404020202040402020202040002020202020404040402040404040204040404020404040402020404040204040404040406060604040406060404040406020202040402040404040202040404040404060604040404060202020204020404040402020404040202020404040404040600000002020002020202000002020202020204040202020204000202020202040404040202040404020404040402040404040000020202000202020202020404040202040404020204040402020204040204040404020204040404040406060404040406020202020402040404040202040404020202040404040404060000000002000202020200000202020000000202020202020400020202020204040404020204040402020204040204040404000002020200020202020202040404020202040402020404040000000202000202020200000202020202020404020202040402020202040204040404020204040402020204040404040406")

# LUPD[(blank * 16 + nb) * 16 + tile]: (Manhattan delta, code delta 1,
# code delta 2, code delta 3) for moving tile from nb into blank.
# Horizontal move: deltas apply to rowcode[row], colcode[blank col],
# colcode[tile col].  Vertical: colcode[col], rowcode[blank row],
# rowcode[tile row].
LUPD = [None] * (16 * 16 * 16)
for _b in range(16):
    for _nb, _ch, _kind, _x, _y, _z, _base in LMOVES[_b * 17]:
        for _t in range(1, 16):
            _mdd = MDIST[_t * 16 + _b] - MDIST[_t * 16 + _nb]
            if _kind == 0:
                LUPD[_base + _t] = (_mdd,
                                    RDIG[_b * 16 + _t] - RDIG[_nb * 16 + _t],
                                    CDIG[_b * 16 + _t],
                                    -CDIG[_nb * 16 + _t])
            else:
                LUPD[_base + _t] = (_mdd,
                                    CDIG[_b * 16 + _t] - CDIG[_nb * 16 + _t],
                                    RDIG[_b * 16 + _t],
                                    -RDIG[_nb * 16 + _t])

INF = 1 << 30
NODE = [0]
LIMIT = [0]


class _Switch(Exception):
    """Raised when the lean search should hand over to the PDB search."""


def solve_lean(board, blank):
    lmoves = LMOVES
    lupd = LUPD
    mdist = MDIST
    rdig = RDIG
    cdig = CDIG
    conf = CONF
    node = NODE
    lim = LIMIT[0]

    md = 0
    for p in range(16):
        md += mdist[board[p] * 16 + p]
    if md == 0:
        return ""
    rowcode = [0, 0, 0, 0]
    colcode = [0, 0, 0, 0]
    lc = 0
    for r in range(4):
        base = r * 4
        code = (rdig[base * 16 + board[base]]
                + rdig[(base + 1) * 16 + board[base + 1]]
                + rdig[(base + 2) * 16 + board[base + 2]]
                + rdig[(base + 3) * 16 + board[base + 3]])
        rowcode[r] = code
        lc += conf[code]
    for c in range(4):
        code = (cdig[c * 16 + board[c]]
                + cdig[(c + 4) * 16 + board[c + 4]]
                + cdig[(c + 8) * 16 + board[c + 8]]
                + cdig[(c + 12) * 16 + board[c + 12]])
        colcode[c] = code
        lc += conf[code]

    path = [None] * 128
    sol = [0]
    bound = md + lc

    def dfs(b, g, md, lc, prev):
        node[0] += 1
        if node[0] > lim:
            raise _Switch
        best = INF
        g1 = g + 1
        for nb, ch, kind, x, y, z, base in lmoves[b * 17 + prev + 1]:
            t = board[nb]
            mdd, d1, d2, d3 = lupd[base + t]
            nmd = md + mdd
            if nmd == 0:
                if g1 > bound:
                    if g1 < best:
                        best = g1
                    continue
                path[g] = ch
                sol[0] = g1
                return -1
            if g1 + nmd > bound:
                # Manhattan distance alone already exceeds the bound;
                # g1 + nmd is a lower bound of the child's f, so using
                # it as the next-bound candidate stays correct.
                if g1 + nmd < best:
                    best = g1 + nmd
                continue
            if kind == 0:
                oc1 = rowcode[x]
                oc2 = colcode[y]
                oc3 = colcode[z]
                nc1 = oc1 + d1
                nc2 = oc2 + d2
                nc3 = oc3 + d3
                nlc = lc - conf[oc1] - conf[oc2] - conf[oc3] \
                    + conf[nc1] + conf[nc2] + conf[nc3]
                f = g1 + nmd + nlc
                if f > bound:
                    if f < best:
                        best = f
                    continue
                path[g] = ch
                rowcode[x] = nc1
                colcode[y] = nc2
                colcode[z] = nc3
                board[b] = t
                board[nb] = 0
                res = dfs(nb, g1, nmd, nlc, b)
                if res == -1:
                    return -1
                board[b] = 0
                board[nb] = t
                rowcode[x] = oc1
                colcode[y] = oc2
                colcode[z] = oc3
            else:
                oc1 = colcode[x]
                oc2 = rowcode[y]
                oc3 = rowcode[z]
                nc1 = oc1 + d1
                nc2 = oc2 + d2
                nc3 = oc3 + d3
                nlc = lc - conf[oc1] - conf[oc2] - conf[oc3] \
                    + conf[nc1] + conf[nc2] + conf[nc3]
                f = g1 + nmd + nlc
                if f > bound:
                    if f < best:
                        best = f
                    continue
                path[g] = ch
                colcode[x] = nc1
                rowcode[y] = nc2
                rowcode[z] = nc3
                board[b] = t
                board[nb] = 0
                res = dfs(nb, g1, nmd, nlc, b)
                if res == -1:
                    return -1
                board[b] = 0
                board[nb] = t
                colcode[x] = oc1
                rowcode[y] = oc2
                rowcode[z] = oc3
            if res < best:
                best = res
        return best

    while True:
        res = dfs(blank, 0, md, lc, -1)
        if res == -1:
            return "".join(path[:sol[0]])
        bound = res


# Per-board lean expansion budgets.  Every board starts on the lean
# search; only a board whose lean search exceeds its budget is
# re-solved by the PDB search.  COLD applies while the pattern
# databases are still undecoded (the first switch pays the decode on
# top of the wasted lean work, so the budget is large); WARM applies
# once they are in memory.  The tables are decoded at most once per
# process, and the next board starts lean again even after a switch.
COLD_BUDGET = 20000
WARM_BUDGET = 250

# The PDB search lives in pdb_mod.py, imported on the first switch so
# that runs without a switch never pay its compile cost.  If the
# module is unavailable, boards fall back to the lean search with no
# budget limit.
_PDB_SOLVE = None


def _pdb_solve(board, blank):
    global _PDB_SOLVE
    if _PDB_SOLVE is None:
        try:
            from pdb_mod import solve_pdb
        except ImportError:
            _PDB_SOLVE = False
        else:
            _PDB_SOLVE = solve_pdb
    if _PDB_SOLVE:
        return _PDB_SOLVE(list(board), blank)
    NODE[0] = 0
    LIMIT[0] = 1 << 62
    return solve_lean(list(board), blank)


def solve_all(boards):
    cache = {}
    out = []
    for board in boards:
        key = bytes(board)
        ans = cache.get(key)
        if ans is None:
            blank = board.index(0)
            NODE[0] = 0
            if _PDB_SOLVE:
                LIMIT[0] = WARM_BUDGET
            elif _PDB_SOLVE is False:
                LIMIT[0] = 1 << 62
            else:
                LIMIT[0] = COLD_BUDGET
            try:
                ans = solve_lean(list(board), blank)
            except _Switch:
                ans = _pdb_solve(board, blank)
            cache[key] = ans
        out.append(ans)
    return out


def main():
    name = None
    for entry in os.listdir("/input"):
        if entry.endswith(".in"):
            name = entry
            break
    with open("/input/" + name, "rb") as fh:
        data = fh.read()
    nums = list(map(int, data.split()))
    boards = [nums[i:i + 16] for i in range(0, len(nums), 16)]
    answers = solve_all(boards)
    payload = ("\n".join(answers) + "\n").encode() if answers else b""
    os.makedirs("/output", exist_ok=True)
    fd = os.open("/output/" + name[:-3] + ".out",
                 os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    view = memoryview(payload)
    while view:
        view = view[os.write(fd, view):]
    os.close(fd)
    os._exit(0)


if __name__ == "__main__":
    main()
