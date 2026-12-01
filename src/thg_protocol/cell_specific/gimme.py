"""Native COBRApy/optlang GIMME implementation."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from math import isfinite

from optlang.symbolics import Zero

from .gpr import ReactionExpressionEvidence


@dataclass(frozen=True)
class GimmeObjectiveRequirement:
    id: str
    coefficients: dict[str, float]
    minimum_fraction_of_optimum: float


@dataclass(frozen=True)
class GimmeResult:
    sample_id: str
    status: str
    inconsistency_score: float | None
    reaction_fluxes: dict[str, float]
    flux_active: dict[str, bool]
    expression_supported: dict[str, bool]
    reaction_active: dict[str, bool]
    penalties: dict[str, float]
    objective_maxima: dict[str, float]
    objective_requirements: dict[str, float]
    objective_achieved: dict[str, float]
    solver_name: str
    warnings: tuple[str, ...] = ()


def expression_penalties(
    evidence: Sequence[ReactionExpressionEvidence], threshold: float
) -> dict[str, float]:
    """Return GIMME penalties for scores the expression data fixes exactly.

    Unknown and no-GPR evidence is unpenalized, and so is a score that only
    bounds the truth from below (an OR with an unmeasured isozyme): that
    isozyme might support the reaction fully.
    """
    if not isfinite(threshold):
        raise ValueError("expression_threshold must be finite")
    return {
        item.reaction_id: (
            max(0.0, threshold - item.score)
            if item.score is not None and item.is_exact
            else 0.0
        )
        for item in evidence
    }


def _solver_name(model) -> str:
    return str(getattr(getattr(model.solver, "interface", None), "__name__", "unknown"))


def _objective_expression(model, coefficients: Mapping[str, float]):
    if not coefficients:
        raise ValueError("GIMME objective coefficients cannot be empty")
    return sum(
        float(coefficient) * model.reactions.get_by_id(reaction_id).flux_expression
        for reaction_id, coefficient in coefficients.items()
    )


def run_gimme(
    model,
    evidence: Sequence[ReactionExpressionEvidence],
    *,
    sample_id: str,
    expression_threshold: float,
    objectives: Sequence[GimmeObjectiveRequirement],
    flux_activity_tolerance: float = 1e-7,
) -> GimmeResult:
    """Solve one non-mutating GIMME reconstruction problem.

    A failed reference or GIMME optimization is returned as explicit evidence,
    never converted into an all-zero activity vector.
    """
    penalties = expression_penalties(evidence, expression_threshold)
    solver = _solver_name(model)

    def empty(status, warning, maxima=None, required=None):
        return GimmeResult(
            sample_id,
            status,
            None,
            {},
            {},
            {},
            {},
            penalties,
            maxima or {},
            required or {},
            {},
            solver,
            (warning,),
        )

    if flux_activity_tolerance <= 0 or not isfinite(flux_activity_tolerance):
        return empty("invalid-input", "flux_activity_tolerance must be positive")
    if not objectives:
        return empty("invalid-input", "at least one objective requirement is required")
    try:
        with model:
            maxima: dict[str, float] = {}
            requirements: dict[str, float] = {}
            expressions = {}
            for requirement in objectives:
                if not 0 < requirement.minimum_fraction_of_optimum <= 1:
                    return empty(
                        "invalid-input", "objective fraction must be in (0, 1]"
                    )
                expression = _objective_expression(model, requirement.coefficients)
                expressions[requirement.id] = expression
                model.objective = model.problem.Objective(expression, direction="max")
                maximum = model.slim_optimize()
                if model.solver.status != "optimal":
                    return empty(
                        "objective-infeasible",
                        f"reference objective {requirement.id} "
                        f"is {model.solver.status}",
                        maxima,
                        requirements,
                    )
                if maximum <= flux_activity_tolerance or not isfinite(maximum):
                    return empty(
                        "objective-infeasible",
                        f"reference objective {requirement.id} is not positive",
                        maxima,
                        requirements,
                    )
                maxima[requirement.id] = maximum
                requirements[requirement.id] = (
                    maximum * requirement.minimum_fraction_of_optimum
                )
            model.add_cons_vars(
                [
                    model.problem.Constraint(
                        expression,
                        lb=requirements[key],
                        name=f"gimme_requirement_{key}",
                    )
                    for key, expression in expressions.items()
                ]
            )
            variables = {
                variable: reaction.id
                for reaction in model.reactions
                for variable in (reaction.forward_variable, reaction.reverse_variable)
            }
            coefficients = {
                variable: penalties[identifier]
                for variable, identifier in variables.items()
                if penalties.get(identifier, 0.0)
            }
            model.objective = model.problem.Objective(Zero, direction="min")
            model.objective.set_linear_coefficients(coefficients)
            solution = model.optimize()
            if str(solution.status) != "optimal":
                return empty(
                    "solver-failed",
                    f"GIMME optimization is {solution.status}",
                    maxima,
                    requirements,
                )
            inconsistency = float(solution.objective_value or 0.0)
            warnings: tuple[str, ...] = ()
            constraint = model.problem.Constraint(
                Zero,
                ub=inconsistency + max(1e-7, 1e-6 * inconsistency),
                name="gimme_penalty_optimum",
            )
            model.add_cons_vars([constraint])
            model.solver.update()
            constraint.set_linear_coefficients(coefficients)
            model.objective = model.problem.Objective(Zero, direction="min")
            model.objective.set_linear_coefficients(dict.fromkeys(variables, 1.0))
            parsimonious = model.optimize()
            if str(parsimonious.status) == "optimal":
                solution = parsimonious
            else:
                warnings = (
                    f"minimal-flux refinement is {parsimonious.status}; "
                    "reporting the unrefined GIMME solution",
                )
        fluxes = {
            reaction.id: float(solution.fluxes[reaction.id])
            for reaction in model.reactions
        }
        evidence_by_id = {item.reaction_id: item for item in evidence}
        flux_active = {
            key: abs(value) > flux_activity_tolerance for key, value in fluxes.items()
        }
        supported = {
            reaction.id: bool(
                (item := evidence_by_id.get(reaction.id))
                and item.score is not None
                and item.score >= expression_threshold
            )
            for reaction in model.reactions
        }
        active = {
            reaction.id: supported[reaction.id]
            or evidence_by_id.get(
                reaction.id,
                ReactionExpressionEvidence(reaction.id, None, "no-gpr", (), ()),
            ).status
            in {"unknown", "no-gpr"}
            or flux_active[reaction.id]
            for reaction in model.reactions
        }
        achieved = {
            requirement.id: sum(
                coefficient * fluxes[reaction_id]
                for reaction_id, coefficient in requirement.coefficients.items()
            )
            for requirement in objectives
        }
        return GimmeResult(
            sample_id,
            "passed",
            inconsistency,
            fluxes,
            flux_active,
            supported,
            active,
            penalties,
            maxima,
            requirements,
            achieved,
            solver,
            warnings,
        )
    except Exception as error:
        return empty("solver-failed", f"{type(error).__name__}: {error}")


__all__ = [
    "GimmeObjectiveRequirement",
    "GimmeResult",
    "expression_penalties",
    "run_gimme",
]


_WORKER: dict = {}


def _start_worker(payload, solver, tolerance, solver_parameters, settings) -> None:
    """Rebuild the model on the parent's solver inside a spawned worker."""
    from cobra import Configuration
    from cobra.io.dict import model_from_dict
    from cobra.util.solver import interface_to_str

    Configuration().solver = solver
    if solver_parameters:
        import gurobipy

        for name, value in solver_parameters.items():
            gurobipy.setParam(name, value)
    model = model_from_dict(payload)
    if interface_to_str(model.problem) != solver:
        model.solver = solver
    model.tolerance = tolerance
    _WORKER.update(model=model, settings=settings)


def _solve_in_worker(task) -> GimmeResult:
    sample_id, evidence = task
    return run_gimme(
        _WORKER["model"], evidence, sample_id=sample_id, **_WORKER["settings"]
    )


def run_gimme_samples(
    model,
    samples: Iterable[tuple[str, Sequence[ReactionExpressionEvidence]]],
    *,
    workers: int = 1,
    expression_threshold: float,
    objectives: Sequence[GimmeObjectiveRequirement],
    flux_activity_tolerance: float = 1e-7,
) -> Iterator[GimmeResult]:
    """Yield one GIMME result per sample, in input order.

    Samples are independent, so ``workers`` above 1 solves them in that many
    spawned processes, each on its own copy of ``model``. The results are those
    of a serial run: ``run_gimme`` does not mutate the model.
    """
    settings = {
        "expression_threshold": expression_threshold,
        "objectives": tuple(objectives),
        "flux_activity_tolerance": flux_activity_tolerance,
    }
    if workers <= 1:
        for sample_id, evidence in samples:
            yield run_gimme(model, evidence, sample_id=sample_id, **settings)
        return
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor

    from cobra.io.dict import model_to_dict
    from cobra.util.solver import interface_to_str

    from thg_protocol.gapfill.ptr import _gurobi_parameters

    solver = interface_to_str(model.problem)
    # Spawned, not forked: solver environments and threads do not survive a fork.
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_start_worker,
        initargs=(
            model_to_dict(model),
            solver,
            model.tolerance,
            _gurobi_parameters(solver),
            settings,
        ),
    ) as pool:
        pending = iter(samples)
        window: list = []
        # Keep a bounded number of submitted samples so memory stays flat.
        for item in pending:
            window.append(pool.submit(_solve_in_worker, item))
            if len(window) >= workers * 2:
                yield window.pop(0).result()
        for future in window:
            yield future.result()
