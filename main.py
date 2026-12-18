"""Optimal 15-puzzle solver emitting canonical shortest move strings.

Canonical means: among all shortest solutions, the one that is
lexicographically first under the move order D < L < R < U.  A
depth-first IDA* that always expands moves in D, L, R, U order and
stops at the first goal found at the optimal bound produces exactly
that string, so every search below is such an IDA*.

Two engines share that discipline:

* A lean IDA* guided by Manhattan distance plus linear conflicts.
  Both parts are maintained incrementally: a move touches three of
  the eight row/column "line codes" (base-5 packings of the goal
  slots of the tiles that belong to the line), and a 625-entry table
  maps a code to its conflict cost, 2 * (k - LIS) for the k tiles of
  the line that belong to it.  (Charging 2 per inverted pair would
  count one tile several times and overestimate, so the LIS form is
  the admissible one.)

* A pattern-database IDA* in pdb_mod.py (additive disjoint PDBs,
  row groups 4-4-4-3 reused for the column partition through a
  transpose, h = max of the two sums).  It is imported lazily, only
  when some board's lean search runs past its node budget; the
  budget is generous while the tables are still undecoded (the
  first switch pays the decode) and tiny afterwards, because once
  the tables are resident the PDB search is the faster engine for
  anything beyond trivial boards.  Every board still starts lean,
  so shallow boards never pay PDB setup.  If pdb_mod cannot be
  imported, the lean engine simply runs unbounded.

Input: the single /input/<id>.in file, one board per line, sixteen
integers (0 = blank).  Output: one move string per line in
/output/<id>.out.
"""

import os

# ------------------------------------------------------------------
# Board geometry: canonical moves (D, L, R, U) per blank cell.
# ------------------------------------------------------------------


def _canonical_moves():
    table = []
    for b in range(16):
        r, c = divmod(b, 4)
        opts = []
        if r != 3:
            opts.append((b + 4, "D"))
        if c != 0:
            opts.append((b - 1, "L"))
        if c != 3:
            opts.append((b + 1, "R"))
        if r != 0:
            opts.append((b - 4, "U"))
        table.append(tuple(opts))
    return tuple(table)


MOVES = _canonical_moves()

# ------------------------------------------------------------------
# Lean heuristic tables.
#
# MD[t * 16 + p]: Manhattan distance of tile t sitting at cell p.
#
# ROW_DIG[p * 16 + t]: if tile t belongs to the row of cell p, its
# contribution (goal column + 1) * 5 ** column to that row's code,
# else 0.  COL_DIG is the transposed analogue.  A line code is the
# sum of the contributions of the tiles currently in the line, so a
# move updates codes by adding precomputed deltas.
#
# CONF[code]: conflict cost of one line.  The nonzero base-5 digits
# of the code, read left to right, are the goal slots of the tiles
# that belong to the line.  Tiles that never leave the line keep
# their relative order, so at least k - LIS(digits) of the k
# belonging tiles must step out of the line and back, two extra
# moves each beyond Manhattan distance.
# ------------------------------------------------------------------

MD = tuple(
    abs((t - 1) // 4 - p // 4) + abs((t - 1) % 4 - p % 4) if t else 0
    for t in range(16) for p in range(16)
)

_POW5 = (1, 5, 25, 125)
ROW_DIG = tuple(
    ((t - 1) % 4 + 1) * _POW5[p % 4]
    if t and (t - 1) // 4 == p // 4 else 0
    for p in range(16) for t in range(16)
)
COL_DIG = tuple(
    ((t - 1) // 4 + 1) * _POW5[p // 4]
    if t and (t - 1) % 4 == p % 4 else 0
    for p in range(16) for t in range(16)
)


def _conflict_table():
    table = bytearray(625)
    for code in range(625):
        digits = []
        x = code
        for _ in range(4):
            d = x % 5
            x //= 5
            if d:
                digits.append(d)
        # Length of the longest increasing subsequence (digits are
        # distinct goal slots, so a plain patience scan works).
        tails = []
        for d in digits:
            lo, hi = 0, len(tails)
            while lo < hi:
                mid = (lo + hi) // 2
                if tails[mid] < d:
                    lo = mid + 1
                else:
                    hi = mid
            if lo == len(tails):
                tails.append(d)
            else:
                tails[lo] = d
        table[code] = 2 * (len(digits) - len(tails))
    return bytes(table)


CONF = _conflict_table()

# ------------------------------------------------------------------
# Lean move table.
#
# STEP[b * 17 + prev + 1]: moves of the blank at b that do not go
# straight back to prev (prev = -1 at the root), each as
# (nb, ch, vertical, l0, l1, l2, ubase, cidx).  For a horizontal
# move (vertical = 0) the affected lines are rowcode[l0],
# colcode[l1], colcode[l2]; for a vertical move they are
# colcode[l0], rowcode[l1], rowcode[l2].  ubase + tile indexes
# UPD, whose entry is (md delta, code delta for line 0, line 1,
# line 2) for sliding that tile from nb into b.  cidx is the STEP
# index of the child node (nb * 17 + b + 1), precomputed so the
# search never multiplies to find its move list.
# ------------------------------------------------------------------

STEP = []
UPD = [None] * (16 * 16 * 16)
for _b in range(16):
    _r, _c = divmod(_b, 4)
    _opts = []
    for _nb, _ch in MOVES[_b]:
        _ubase = (_b * 16 + _nb) * 16
        if _nb // 4 == _r:
            _opts.append((_nb, _ch, 0, _r, _c, _nb % 4, _ubase,
                          _nb * 17 + _b + 1))
            for _t in range(1, 16):
                UPD[_ubase + _t] = (
                    MD[_t * 16 + _b] - MD[_t * 16 + _nb],
                    ROW_DIG[_b * 16 + _t] - ROW_DIG[_nb * 16 + _t],
                    COL_DIG[_b * 16 + _t],
                    -COL_DIG[_nb * 16 + _t],
                )
        else:
            _opts.append((_nb, _ch, 1, _c, _r, _nb // 4, _ubase,
                          _nb * 17 + _b + 1))
            for _t in range(1, 16):
                UPD[_ubase + _t] = (
                    MD[_t * 16 + _b] - MD[_t * 16 + _nb],
                    COL_DIG[_b * 16 + _t] - COL_DIG[_nb * 16 + _t],
                    ROW_DIG[_b * 16 + _t],
                    -ROW_DIG[_nb * 16 + _t],
                )
    for _prev in range(-1, 16):
        STEP.append(tuple(o for o in _opts if o[0] != _prev))
STEP = tuple(STEP)

INF = 1 << 30

# Lean node budgets per board (see module docstring).
COLD_BUDGET = 20000
WARM_BUDGET = 25

_nodes = [0]
_limit = [0]


class _Switch(Exception):
    """The lean search exceeded its budget; hand the board to PDB."""


def solve_lean(board, blank):
    step = STEP
    upd = UPD
    md_tab = MD
    rdig = ROW_DIG
    cdig = COL_DIG
    conf = CONF
    nodes = _nodes
    limit = _limit[0]

    md = 0
    for p in range(16):
        md += md_tab[board[p] * 16 + p]
    if md == 0:
        return ""

    rowcode = [0, 0, 0, 0]
    colcode = [0, 0, 0, 0]
    lc = 0
    for r in range(4):
        a = r * 4
        code = (rdig[a * 16 + board[a]]
                + rdig[(a + 1) * 16 + board[a + 1]]
                + rdig[(a + 2) * 16 + board[a + 2]]
                + rdig[(a + 3) * 16 + board[a + 3]])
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
    depth_found = [0]
    bound = md + lc

    # The default arguments bind the hot tables and state lists as
    # locals (LOAD_FAST instead of closure-cell loads); bound rides
    # along as an argument for the same reason.  Search order, node
    # counting, and pruning are unchanged.
    def dfs(b, g, md, lc, sidx, bound, _bd=board, _rc=rowcode,
            _cc=colcode, _path=path, _found=depth_found, _conf=conf,
            _step=step, _upd=upd, _nodes=nodes, _limit=limit,
            _inf=INF):
        n = _nodes[0] + 1
        _nodes[0] = n
        if n > _limit:
            raise _Switch
        best = _inf
        g1 = g + 1
        for nb, ch, vertical, l0, l1, l2, ubase, cidx in _step[sidx]:
            t = _bd[nb]
            dmd, d0, d1, d2 = _upd[ubase + t]
            nmd = md + dmd
            if nmd == 0:
                if g1 <= bound:
                    _path[g] = ch
                    _found[0] = g1
                    return -1
                if g1 < best:
                    best = g1
                continue
            f_md = g1 + nmd
            if f_md > bound:
                # Manhattan distance alone busts the bound; f_md is
                # still a valid next-bound candidate for this child.
                if f_md < best:
                    best = f_md
                continue
            if vertical:
                o0 = _cc[l0]
                o1 = _rc[l1]
                o2 = _rc[l2]
                n0 = o0 + d0
                n1 = o1 + d1
                n2 = o2 + d2
                nlc = lc - _conf[o0] - _conf[o1] - _conf[o2] \
                    + _conf[n0] + _conf[n1] + _conf[n2]
                f = f_md + nlc
                if f > bound:
                    if f < best:
                        best = f
                    continue
                _path[g] = ch
                _cc[l0] = n0
                _rc[l1] = n1
                _rc[l2] = n2
                _bd[b] = t
                _bd[nb] = 0
                res = dfs(nb, g1, nmd, nlc, cidx, bound)
                if res == -1:
                    return -1
                _bd[b] = 0
                _bd[nb] = t
                _cc[l0] = o0
                _rc[l1] = o1
                _rc[l2] = o2
            else:
                o0 = _rc[l0]
                o1 = _cc[l1]
                o2 = _cc[l2]
                n0 = o0 + d0
                n1 = o1 + d1
                n2 = o2 + d2
                nlc = lc - _conf[o0] - _conf[o1] - _conf[o2] \
                    + _conf[n0] + _conf[n1] + _conf[n2]
                f = f_md + nlc
                if f > bound:
                    if f < best:
                        best = f
                    continue
                _path[g] = ch
                _rc[l0] = n0
                _cc[l1] = n1
                _cc[l2] = n2
                _bd[b] = t
                _bd[nb] = 0
                res = dfs(nb, g1, nmd, nlc, cidx, bound)
                if res == -1:
                    return -1
                _bd[b] = 0
                _bd[nb] = t
                _rc[l0] = o0
                _cc[l1] = o1
                _cc[l2] = o2
            if res < best:
                best = res
        return best

    while True:
        res = dfs(blank, 0, md, lc, blank * 17, bound)
        if res == -1:
            return "".join(path[:depth_found[0]])
        bound = res


# ------------------------------------------------------------------
# Lazy PDB engine and the per-board dispatch.
# ------------------------------------------------------------------

_pdb_solve = None  # None = not tried yet, False = unavailable


def _solve_with_pdb(board, blank):
    global _pdb_solve
    if _pdb_solve is None:
        try:
            from pdb_mod import solve_pdb
        except ImportError:
            _pdb_solve = False
        else:
            _pdb_solve = solve_pdb
    if _pdb_solve:
        return _pdb_solve(list(board), blank)
    _nodes[0] = 0
    _limit[0] = 1 << 62
    return solve_lean(list(board), blank)


def solve_all(boards):
    cache = {}
    answers = []
    for board in boards:
        key = bytes(board)
        ans = cache.get(key)
        if ans is None:
            blank = board.index(0)
            _nodes[0] = 0
            if _pdb_solve:
                _limit[0] = WARM_BUDGET
            elif _pdb_solve is False:
                _limit[0] = 1 << 62
            else:
                _limit[0] = COLD_BUDGET
            try:
                ans = solve_lean(list(board), blank)
            except _Switch:
                ans = _solve_with_pdb(board, blank)
            cache[key] = ans
        answers.append(ans)
    return answers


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
