"""Which reactions can carry flux without an internal loop.

``find_blocked_reactions`` calls a reaction active when any steady state uses
it, a futile internal cycle included. Here a reaction counts only if some
steady state uses it as part of a route between boundary reactions.

Every steady state is a sum of elementary modes that agree with it in sign.
An elementary mode with a boundary reaction contains no internal cycle, so a
reaction is loop-free capable exactly when it lies on such a mode. For a given
flux ``v`` that holds if the largest internal cycle inside ``v`` leaves part
of the reaction's flux unexplained:

1. random objectives, each solution stripped of its internal cycles, settle
   most reactions;
2. every reaction left gets its own search: a flux through it, and while an
   internal cycle explains all of it, a cut that forbids that cycle.

Boundary reactions are the only way in or out, and a forced flux (positive
lower or negative upper bound) is relaxed to zero, since the question is about
one reaction at a time.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import numpy as np

#: Flux a reaction must carry outside cycles, with bounds of up to 1000.
CUTOFF = 1e-4
BOUND = 1000.0
#: The part outside cycles must also exceed solver noise on a large flux.
RELATIVE = 1e-5
_TOLERANCE = 1e-7


class LooplessSearch:
    """Loop-free search on one model; needs gurobipy."""

    def __init__(self, model: Any, *, threads: int = 1, seed: int = 0) -> None:
        import gurobipy as gp
        from cobra.util.array import create_stoichiometric_matrix

        self.gp = gp
        self.ids = [reaction.id for reaction in model.reactions]
        self.index = {identifier: j for j, identifier in enumerate(self.ids)}
        self.S = create_stoichiometric_matrix(model, array_type="lil").tocsc()
        self.lower = np.array(
            [min(max(r.lower_bound, -BOUND), 0.0) for r in model.reactions]
        )
        self.upper = np.array(
            [max(min(r.upper_bound, BOUND), 0.0) for r in model.reactions]
        )
        self.internal = np.array([not r.boundary for r in model.reactions])
        self.rng = np.random.default_rng(seed)
        self.env = gp.Env(
            params={
                "OutputFlag": 0,
                "Threads": threads,
                "FeasibilityTol": _TOLERANCE,
                "OptimalityTol": _TOLERANCE,
                "IntFeasTol": 1e-9,
            }
        )
        self.lp = gp.Model(env=self.env)
        self.flux = self.lp.addMVar(len(self.ids), lb=self.lower, ub=self.upper)
        self.lp.addConstr(self.S @ self.flux == 0)
        self.lp.update()

    @staticmethod
    def _clear(outside: float, total: float) -> bool:
        return abs(outside) >= max(CUTOFF, RELATIVE * abs(total))

    def _cycle(self, v: np.ndarray, j: int | None) -> np.ndarray:
        """Internal cycles inside ``v``: all of them, or the most through ``j``."""
        used = np.where(self.internal & (np.abs(v) > _TOLERANCE))[0]
        result = np.zeros(len(v))
        if not len(used) or (j is not None and j not in used):
            return result
        sign = np.sign(v[used])
        with self.gp.Model(env=self.env) as lp:
            part = lp.addMVar(len(used), lb=0.0, ub=np.abs(v[used]))
            block = self.S[:, used]
            rows = np.unique(block.indices)
            lp.addConstr(block.tocsr()[rows].multiply(sign).tocsr() @ part == 0)
            weight = np.ones(len(used)) if j is None else (used == j).astype(float)
            lp.setObjective(weight @ part, self.gp.GRB.MAXIMIZE)
            lp.optimize()
            if lp.Status != self.gp.GRB.OPTIMAL:
                raise RuntimeError(f"cycle search ended with status {lp.Status}")
            result[used] = sign * part.X
        return result

    def _one_cycle(self, v: np.ndarray, j: int) -> list[int]:
        """The reactions of one elementary internal cycle through ``j`` in ``v``."""
        used = np.where(self.internal & (np.abs(v) > _TOLERANCE))[0]
        sign = np.sign(v[used])
        with self.gp.Model(env=self.env) as lp:
            part = lp.addMVar(len(used), lb=0.0)
            block = self.S[:, used]
            rows = np.unique(block.indices)
            lp.addConstr(block.tocsr()[rows].multiply(sign).tocsr() @ part == 0)
            lp.addConstr(part[int(np.where(used == j)[0][0])] == 1)
            lp.setObjective(part.sum(), self.gp.GRB.MINIMIZE)
            lp.optimize()
            if lp.Status != self.gp.GRB.OPTIMAL:
                raise RuntimeError(f"cycle extraction ended with status {lp.Status}")
            return [int(k) for k in used[part.X > _TOLERANCE]]

    def sample(self, wanted: Iterable[str], rounds: int = 40) -> set[str]:
        """Loop-free capable reactions found with random objectives."""
        open_ = {self.index[identifier] for identifier in wanted}
        found: set[int] = set()
        idle = 0
        for _ in range(rounds):
            left = np.array(sorted(open_ - found), dtype=int)
            if not len(left) or idle == 5:
                break
            weight = self.rng.uniform(0.5, 1.5, len(left))
            forward, backward = self.upper[left] > 0, self.lower[left] < 0
            flip = self.rng.random(len(left)) < 0.5
            weight = np.where(backward & (~forward | flip), -weight, weight)
            self.lp.setObjective(weight @ self.flux[left], self.gp.GRB.MAXIMIZE)
            self.lp.optimize()
            if self.lp.Status != self.gp.GRB.OPTIMAL:
                raise RuntimeError(f"sampling ended with status {self.lp.Status}")
            v = self.flux.X
            rest = v - self._cycle(v, None)
            new = {int(k) for k in left if self._clear(rest[k], v[k])}
            # Removing cycles need not leave the largest acyclic part for each
            # reaction, only a valid one: this step never decides "no".
            idle = 0 if new else idle + 1
            found |= new
        return {self.ids[k] for k in found}

    def capable(self, identifier: str, *, seconds: float = 60.0) -> bool | None:
        """Whether one reaction is loop-free capable; ``None`` if time ran out."""
        j = self.index[identifier]
        if not self.internal[j]:
            raise ValueError(f"{identifier} is a boundary reaction")
        undecided = False
        for sign, limit in ((1.0, self.upper[j]), (-1.0, -self.lower[j])):
            if limit <= 0:
                continue
            answer = self._direction(j, sign, limit, seconds)
            if answer:
                return True
            undecided |= answer is None
        return None if undecided else False

    def _direction(self, j: int, sign: float, limit: float, seconds: float):
        import time

        GRB = self.gp.GRB
        deadline = time.monotonic() + seconds
        lp = self.lp.copy()
        try:
            variables = lp.getVars()
            active: dict[tuple[int, bool], Any] = {}
            lp.setObjective(sign * variables[j], GRB.MAXIMIZE)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                lp.Params.TimeLimit = remaining
                lp.optimize()
                if lp.Status == GRB.TIME_LIMIT:
                    return None
                if lp.Status != GRB.OPTIMAL:
                    raise RuntimeError(f"search ended with status {lp.Status}")
                if lp.ObjVal < CUTOFF:
                    return False
                v = np.array(lp.getAttr("X", variables))
                if self._clear(v[j] - self._cycle(v, j)[j], v[j]):
                    return True
                cycle = [k for k in self._one_cycle(v, j) if k != j]
                switches = []
                for k in cycle:
                    forward = bool(v[k] > 0)
                    if (k, forward) not in active:
                        switch = lp.addVar(vtype=GRB.BINARY)
                        if forward:
                            lp.addConstr(variables[k] <= self.upper[k] * switch)
                        else:
                            lp.addConstr(variables[k] >= self.lower[k] * switch)
                        active[k, forward] = switch
                    switches.append(active[k, forward])
                # At least one other member of this cycle must stay idle.
                lp.addConstr(self.gp.quicksum(switches) <= len(switches) - 1)
        finally:
            lp.dispose()


__all__ = ["CUTOFF", "LooplessSearch"]
