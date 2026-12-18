"""Shared helpers for the sink analysis of the v8 reference.

Flux consistency is decided as in the project (``consistency.blocked_reactions``:
COBRA ``find_blocked_reactions``, FVA at default bounds, zero cutoff
``FLUX_EPSILON`` = 1e-4, Gurobi tolerances 1e-7 as ``run_build.pin_solver``).
To make dozens of sink variants affordable the same decision is computed
exactly but faster, directly in gurobipy:

1. structural pruning: a reaction touching a metabolite that, by bounds, can
   only be made or only be used (or that occurs in one reaction only) cannot
   carry steady-state flux; this is iterated (exact, no LP);
2. LP rounds (FASTCC-like): maximise sum t_j, 0 <= t_j <= 1, t_j <= +-v_j over
   undecided reactions; any reaction reaching |v| >= 1e-4 is flux-capable;
3. residual FVA: each still undecided reaction is maximised and minimised;
   blocked if both |max| and |min| are < 1e-4 (COBRA's rule).

``check_against_cobra`` in ``validate_engine.py`` compares this with the
project's call on the unmodified reference.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import cobra
import gurobipy as gp
import numpy as np
from cobra.util.array import create_stoichiometric_matrix

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REF = ROOT / "runs/v8-reference/artifacts/export-reference/attempt-0001/thg-reference.json"
PLACEMENT = ROOT / (
    "runs/v8-reference/artifacts/add-human-database/attempt-0001/"
    "human-database-placement.json"
)
CUTOFF = 1e-4  # thg_protocol.analysis.consistency.FLUX_EPSILON
TOL = 1e-7  # run_build.pin_solver
COMPARTMENTS = {
    "a": "Cell membrane",
    "c": "Cytosol",
    "e": "Extracellular",
    "g": "Golgi",
    "i": "Inner mitochondria",
    "l": "Lysosome",
    "m": "Mitochondria",
    "n": "Nucleus",
    "r": "Endoplasmic reticulum",
    "v": "Vesicle",
    "x": "Peroxisome",
}
ORIGINS = ["copy", "native", "human_db", "rhea_transport", "ptr", "exchange", "sink"]
COFACTORS = [
    "H2O", "Pi", "H+", "ATP", "ADP", "NAD+", "NADH", "NADP+", "NADPH",
    "CoA", "O2", "CO2",
]
SINK_PREFIX = "SINK_"


def load_reference():
    model = cobra.io.load_json_model(REF)
    model.solver = "gurobi"
    return model


def human_db_ids():
    return set(json.loads(PLACEMENT.read_text())["added"])


def origin(reaction, hd):
    rid = reaction.id
    if rid.startswith(SINK_PREFIX):
        return "sink"
    if rid.startswith("THG_mar"):
        return "copy"
    if rid.startswith("GAPFILL_PTR_"):
        return "ptr"
    if rid.startswith("THG_RHEA_"):
        return "human_db" if rid in hd else "rhea_transport"
    if reaction.boundary:
        return "exchange"
    return "native"


def copy_letter(rid):
    match = re.match(r"THG_mar\d+_([a-z]+)_", rid)
    return match.group(1) if match else None


def add_sinks(model, metabolite_ids, lower=-1000.0, upper=1000.0):
    """Add one sink per metabolite (id SINK_<met>); returns the reaction ids."""
    reactions = []
    for mid in metabolite_ids:
        rxn = cobra.Reaction(SINK_PREFIX + mid, lower_bound=lower, upper_bound=upper)
        rxn.add_metabolites({model.metabolites.get_by_id(mid): -1})
        reactions.append(rxn)
    model.add_reactions(reactions)
    return [r.id for r in reactions]


class Network:
    """Arrays of a cobra model, with optional extra sinks, for fast LPs."""

    def __init__(self, model, sinks=(), sink_bounds=(-1000.0, 1000.0)):
        self.model = model
        self.rxn_ids = [r.id for r in model.reactions]
        self.met_ids = [m.id for m in model.metabolites]
        self.met_index = {m: i for i, m in enumerate(self.met_ids)}
        S = create_stoichiometric_matrix(model, array_type="lil").tocsc()
        lb = np.array([r.lower_bound for r in model.reactions], float)
        ub = np.array([r.upper_bound for r in model.reactions], float)
        self.base_n = len(self.rxn_ids)
        if sinks:
            import scipy.sparse as sp

            cols = [self.met_index[m] for m in sinks]
            extra = sp.csc_matrix(
                (-np.ones(len(cols)), (cols, np.arange(len(cols)))),
                shape=(S.shape[0], len(cols)),
            )
            S = sp.hstack([S, extra]).tocsc()
            lb = np.concatenate([lb, np.full(len(cols), sink_bounds[0])])
            ub = np.concatenate([ub, np.full(len(cols), sink_bounds[1])])
            self.rxn_ids = self.rxn_ids + [SINK_PREFIX + m for m in sinks]
        self.S, self.lb, self.ub = S, lb, ub
        self.Sr = S.tocsr()

    # ------------------------------------------------------------------
    def structurally_blocked(self, known_ok=None):
        """Iterated dead-end pruning; returns boolean array 'blocked'."""
        n = len(self.lb)
        active = ~((self.lb == 0) & (self.ub == 0))
        S = self.S.tocoo()
        rows, cols, vals = S.row, S.col, S.data
        while True:
            a = active[cols]
            fwd = self.ub[cols] > 0
            bwd = self.lb[cols] < 0
            prod = a & (((vals > 0) & fwd) | ((vals < 0) & bwd))
            cons = a & (((vals < 0) & fwd) | ((vals > 0) & bwd))
            m = self.S.shape[0]
            can_p = np.bincount(rows[prod], minlength=m) > 0
            can_c = np.bincount(rows[cons], minlength=m) > 0
            deg = np.bincount(rows[a], minlength=m)
            bad = (deg > 0) & (~can_p | ~can_c | (deg == 1))
            hit = np.zeros(n, bool)
            hit[cols[bad[rows] & a]] = True
            if known_ok is not None:
                assert not (hit & known_ok).any()
            if not hit.any():
                break
            active &= ~hit
        return ~active

    # ------------------------------------------------------------------
    def _lp(self, threads=4):
        env = gp.Env(params={"OutputFlag": 0, "Threads": threads,
                             "FeasibilityTol": TOL, "OptimalityTol": TOL})
        lp = gp.Model(env=env)
        v = lp.addMVar(len(self.lb), lb=self.lb, ub=self.ub, name="v")
        lp.addConstr(self.Sr @ v == 0)
        return env, lp, v

    def flux_capable(self, known_ok=None, threads=4, verbose=False, seed=0):
        """Boolean array: reaction can carry |flux| >= CUTOFF (exact FVA rule)."""
        n = len(self.lb)
        rng = np.random.default_rng(seed)
        ok = np.zeros(n, bool)
        if known_ok is not None:
            ok[: len(known_ok)] |= known_ok
        blocked = self.structurally_blocked()
        assert not (blocked & ok).any(), "monotonicity violated"
        env, lp, v = self._lp(threads)
        vl = v.tolist()
        idx_b = np.where(blocked)[0].tolist()
        lp.setAttr("LB", [vl[j] for j in idx_b], [0.0] * len(idx_b))
        lp.setAttr("UB", [vl[j] for j in idx_b], [0.0] * len(idx_b))
        undecided = ~ok & ~blocked
        fwd_only = (self.lb >= 0) & (self.ub > 0)
        bwd_only = (self.ub <= 0) & (self.lb < 0)
        rev = (self.lb < 0) & (self.ub > 0)
        # (a) irreversible reactions: max sum t_j, t_j <= s_j v_j, 0 <= t_j <= 1
        irr = np.where(undecided & (fwd_only | bwd_only))[0]
        if len(irr):
            t = lp.addVars(len(irr), lb=0.0, ub=1.0)
            cons = []
            for k, j in enumerate(irr):
                s = 1.0 if fwd_only[j] else -1.0
                cons.append(lp.addConstr(t[k] - s * vl[j] <= 0))
            lp.setObjective(gp.quicksum(t.values()), gp.GRB.MAXIMIZE)
            for rnd in range(50):
                lp.optimize()
                assert lp.Status == gp.GRB.OPTIMAL, lp.Status
                flux = np.array(lp.getAttr("X", vl))
                new = undecided & (np.abs(flux) >= CUTOFF)
                ok |= new
                undecided &= ~new
                if verbose:
                    print(f"  irreversible round {rnd}: +{int(new.sum())}")
                done = [k for k, j in enumerate(irr) if not undecided[j]]
                lp.setAttr("UB", [t[k] for k in done], [0.0] * len(done))
                if not new.any():
                    break
            lp.remove(cons)
            lp.remove(list(t.values()))
            lp.update()
        # (b) random objectives over undecided reactions
        for rnd in range(30):
            idx = np.where(undecided)[0]
            if not len(idx):
                break
            w = rng.uniform(0.5, 1.5, len(idx))
            w *= np.where(rev[idx], rng.choice([-1.0, 1.0], len(idx)),
                          np.where(fwd_only[idx], 1.0, -1.0))
            lp.setObjective(gp.LinExpr(w.tolist(), [vl[j] for j in idx]),
                            gp.GRB.MAXIMIZE)
            lp.optimize()
            assert lp.Status == gp.GRB.OPTIMAL, lp.Status
            flux = np.array(lp.getAttr("X", vl))
            new = undecided & (np.abs(flux) >= CUTOFF)
            ok |= new
            undecided &= ~new
            if verbose:
                print(f"  random round {rnd}: +{int(new.sum())}, left {int(undecided.sum())}")
            if new.sum() < 3:
                break
        # (c) residual FVA, one reaction at a time
        rest = np.where(undecided)[0]
        if verbose:
            print(f"  residual FVA on {len(rest)} reactions")
        for j in rest:
            if not undecided[j]:
                continue
            for sense in (gp.GRB.MAXIMIZE, gp.GRB.MINIMIZE):
                if sense == gp.GRB.MAXIMIZE and self.ub[j] <= 0:
                    continue
                if sense == gp.GRB.MINIMIZE and self.lb[j] >= 0:
                    continue
                lp.setObjective(1.0 * vl[j], sense)
                lp.optimize()
                assert lp.Status == gp.GRB.OPTIMAL, lp.Status
                if abs(lp.ObjVal) >= CUTOFF:
                    flux = np.array(lp.getAttr("X", vl))
                    new = undecided & (np.abs(flux) >= CUTOFF)
                    new[j] = True
                    ok |= new
                    undecided &= ~new
                    break
            undecided[j] = False
        lp.dispose()
        env.dispose()
        return ok


def reaction_table(model, hd):
    """Per reaction: id, origin, copy letter, compartments touched."""
    rows = []
    for r in model.reactions:
        rows.append(
            {
                "id": r.id,
                "origin": origin(r, hd),
                "copy": copy_letter(r.id),
                "comps": sorted({m.compartment for m in r.metabolites}),
            }
        )
    return rows


def summarize(table, ok_ids, comp):
    """Counts for one compartment: copies (id letter) and all reactions
    touching a metabolite of the compartment, split by origin."""
    out = {"copies": {"total": 0, "flux_capable": 0}, "all": {}, "all_total": {}}
    by = Counter()
    fc = Counter()
    for row in table:
        if row["origin"] == "sink":
            continue
        if row["copy"] == comp:
            out["copies"]["total"] += 1
            out["copies"]["flux_capable"] += row["id"] in ok_ids
        if comp in row["comps"]:
            by[row["origin"]] += 1
            fc[row["origin"]] += row["id"] in ok_ids
    out["all"] = {k: {"total": by[k], "flux_capable": fc[k]} for k in ORIGINS if by[k]}
    out["all_total"] = {"total": sum(by.values()), "flux_capable": sum(fc.values())}
    return out


def dead_ends(model, comp, extra_sinks=()):
    """Singletons (one non-boundary reaction) and directional dead ends in comp."""
    produced, consumed = set(), set()
    for r in model.reactions:
        fwd, bwd = r.upper_bound > 0, r.lower_bound < 0
        for m, c in r.metabolites.items():
            if (c > 0 and fwd) or (c < 0 and bwd):
                produced.add(m.id)
            if (c < 0 and fwd) or (c > 0 and bwd):
                consumed.add(m.id)
    singletons, only_made, only_used = [], [], []
    sunk = set(extra_sinks)
    for m in model.metabolites:
        if m.compartment != comp or m.id in sunk:
            continue
        internal = [r for r in m.reactions if not r.boundary]
        if len(internal) == 1 and len(internal) == len(m.reactions):
            singletons.append(m.id)
        p, c = m.id in produced, m.id in consumed
        if p and not c:
            only_made.append(m.id)
        elif c and not p:
            only_used.append(m.id)
    return singletons, only_made, only_used


def touches(net, model, comp):
    """Boolean array over net reactions: touches a metabolite of comp."""
    in_comp = np.array([m.compartment == comp for m in model.metabolites])
    S = net.S.tocoo()
    hit = np.zeros(len(net.lb), bool)
    hit[S.col[in_comp[S.row]]] = True
    return hit


def effective_dead_ends(net, model, comp, ok, sunk):
    """Comp metabolites that are dead ends once blocked reactions outside the
    compartment are removed (flux-capable reactions plus the still blocked
    reactions touching comp are kept)."""
    keep = ok | touches(net, model, comp)
    S = net.S.tocoo()
    rows, cols, vals = S.row, S.col, S.data
    a = keep[cols]
    fwd = net.ub[cols] > 0
    bwd = net.lb[cols] < 0
    m = net.S.shape[0]
    can_p = np.bincount(rows[a & (((vals > 0) & fwd) | ((vals < 0) & bwd))], minlength=m) > 0
    can_c = np.bincount(rows[a & (((vals < 0) & fwd) | ((vals > 0) & bwd))], minlength=m) > 0
    deg = np.bincount(rows[a], minlength=m)
    out = []
    for i, met in enumerate(model.metabolites):
        if met.compartment != comp or met.id in sunk or deg[i] == 0:
            continue
        if deg[i] == 1 or not can_p[i] or not can_c[i]:
            out.append(met.id)
    return out


def min_sinks(net, ok, candidates, targets, eps=1e-2, big=1000.0, time_limit=900,
              threads=8, irreversible=False, log=None):
    """Minimum-cardinality sink set (MILP).

    ``net`` is a Network built with ``candidates`` as its sinks (the ceiling),
    ``ok`` its flux-capable mask, ``targets`` indices (into net) of reactions to
    unblock. Blocked reactions of the ceiling are dropped. One flux vector must
    give every target |v| >= eps (reversible targets choose a sign with a
    binary); sink j may carry flux only if z_j = 1. Because the bounds are a
    box around a cone (no forced flux), joint activation is equivalent to
    each target being flux-capable on its own, up to eps scaling. Returns the
    chosen candidate metabolites and solver statistics. If the hard version
    is infeasible, the soft version maximises covered targets first.
    """
    n0 = net.base_n
    keep = np.where(ok)[0]
    pos = {j: k for k, j in enumerate(keep)}
    S = net.S[:, keep]
    rows = np.where(np.asarray((abs(S) > 0).sum(axis=1)).ravel() > 0)[0]
    S = S[rows, :].tocsr()
    lb, ub = net.lb[keep].copy(), net.ub[keep].copy()
    sink_cols = [(i, pos[n0 + i]) for i in range(len(candidates)) if (n0 + i) in pos]
    tgt = [pos[j] for j in targets if j in pos]
    result = {}
    for soft in (False, True):
        env = gp.Env(params={"OutputFlag": 0 if log is None else 1, "Threads": threads,
                             "FeasibilityTol": TOL, "OptimalityTol": TOL,
                             "IntFeasTol": 1e-9, "TimeLimit": time_limit,
                             "MIPGap": 0.0, **({"LogFile": log} if log else {})})
        mip = gp.Model(env=env)
        v = mip.addMVar(len(keep), lb=lb, ub=ub)
        mip.addConstr(S @ v == 0)
        vl = v.tolist()
        z = mip.addVars(len(sink_cols), vtype=gp.GRB.BINARY)
        for k, (_, col) in enumerate(sink_cols):
            mip.addConstr(vl[col] <= big * z[k])
            mip.addConstr(vl[col] >= (0.0 if irreversible else -big) * z[k])
            z[k].Start = 1.0
        y = {}
        for col in tgt:
            g = mip.addVar(vtype=gp.GRB.BINARY) if soft else 1.0
            y[col] = g
            if lb[col] >= 0:
                mip.addConstr(vl[col] >= eps * g)
            elif ub[col] <= 0:
                mip.addConstr(vl[col] <= -eps * g)
            else:
                d = mip.addVar(vtype=gp.GRB.BINARY)
                mip.addConstr(vl[col] >= eps * g - (big + eps) * (1 - d))
                mip.addConstr(vl[col] <= -eps * g + (big + eps) * d)
        w = len(sink_cols) + 1
        obj = gp.quicksum(z.values())
        if soft:
            obj = obj - w * gp.quicksum(y.values())
        mip.setObjective(obj, gp.GRB.MINIMIZE)
        mip.optimize()
        status = mip.Status
        if status == gp.GRB.INFEASIBLE and not soft:
            mip.dispose(); env.dispose()
            continue
        if mip.SolCount == 0:
            result = {"status": int(status), "soft": soft, "chosen": None}
            mip.dispose(); env.dispose()
            break
        chosen = [candidates[i] for k, (i, _) in enumerate(sink_cols) if z[k].X > 0.5]
        covered = len(tgt) if not soft else int(sum(y[c].X > 0.5 for c in tgt))
        result = {
            "status": int(status),
            "optimal": status == gp.GRB.OPTIMAL,
            "soft": soft,
            "chosen": chosen,
            "n_chosen": len(chosen),
            "lower_bound": float(mip.ObjBound) + (w * covered if soft else 0),
            "gap": float(mip.MIPGap),
            "seconds": float(mip.Runtime),
            "targets": len(tgt),
            "covered_in_milp": covered,
            "eps": eps,
        }
        mip.dispose(); env.dispose()
        break
    return result


def budget_cover(net, ok, candidates, targets, budget, eps=1e-2, big=1000.0,
                 time_limit=300, threads=8):
    """Most targets one flux vector can activate with at most ``budget`` sinks."""
    n0 = net.base_n
    keep = np.where(ok)[0]
    pos = {j: k for k, j in enumerate(keep)}
    S = net.S[:, keep]
    rows = np.where(np.asarray((abs(S) > 0).sum(axis=1)).ravel() > 0)[0]
    S = S[rows, :].tocsr()
    lb, ub = net.lb[keep].copy(), net.ub[keep].copy()
    sink_cols = [(i, pos[n0 + i]) for i in range(len(candidates)) if (n0 + i) in pos]
    tgt = [pos[j] for j in targets if j in pos]
    env = gp.Env(params={"OutputFlag": 0, "Threads": threads, "FeasibilityTol": TOL,
                         "OptimalityTol": TOL, "IntFeasTol": 1e-9,
                         "TimeLimit": time_limit, "MIPGap": 0.0})
    mip = gp.Model(env=env)
    v = mip.addMVar(len(keep), lb=lb, ub=ub)
    mip.addConstr(S @ v == 0)
    vl = v.tolist()
    z = mip.addVars(len(sink_cols), vtype=gp.GRB.BINARY)
    for k, (_, col) in enumerate(sink_cols):
        mip.addConstr(vl[col] <= big * z[k])
        mip.addConstr(vl[col] >= -big * z[k])
    mip.addConstr(gp.quicksum(z.values()) <= budget)
    y = []
    for col in tgt:
        g = mip.addVar(vtype=gp.GRB.BINARY)
        y.append(g)
        if lb[col] >= 0:
            mip.addConstr(vl[col] >= eps * g)
        elif ub[col] <= 0:
            mip.addConstr(vl[col] <= -eps * g)
        else:
            d = mip.addVar(vtype=gp.GRB.BINARY)
            mip.addConstr(vl[col] >= eps * g - (big + eps) * (1 - d))
            mip.addConstr(vl[col] <= -eps * g + (big + eps) * d)
    mip.setObjective(gp.quicksum(y) - 1e-3 * gp.quicksum(z.values()), gp.GRB.MAXIMIZE)
    mip.optimize()
    res = {"budget": budget, "status": int(mip.Status),
           "optimal": mip.Status == gp.GRB.OPTIMAL}
    if mip.SolCount:
        res["covered"] = int(sum(g.X > 0.5 for g in y))
        res["upper_bound"] = float(mip.ObjBound)
        res["chosen"] = [candidates[i] for k, (i, _) in enumerate(sink_cols)
                         if z[k].X > 0.5]
    mip.dispose()
    env.dispose()
    return res
