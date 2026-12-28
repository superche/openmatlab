# #1089: nonsingular Mass on ode45 and ode23

`ode45` and `ode23` apply a nonsingular mass matrix `M y' = f(t, y)`. This is the M21 Mass cut. It does not add a stiff solver, `deval`, or a DAE path.

The public contract is the `odeset` Mass / `MStateDependence` description: a constant matrix, a handle `M(t)` when `MStateDependence` is `'none'`, and a handle `M(t, y)` when that option is omitted, empty, or `'weak'`. Each stage solves `M k = f` and the step, the initial-step heuristic, `Refine` / `tspan` Hermite output, and Events location all use that derivative `k`.

## Solver option sets

Each solver name has its own supported-option set. `ode45` and `ode23` include `Mass` and `MStateDependence`. A name that is not in that map keeps the earlier explicit set (`RelTol`, `AbsTol`, `Refine`, `MaxStep`, `InitialStep`, `Events`) and still rejects `Mass` with `UnsupportedOption`. Enabling Mass here does not enable it for a later solver.

## Errors

Unsupported Mass-related options (`MassSingular`, `MvPattern`, `InitialSlope`, `MStateDependence='strong'`) stay `OpenMATLAB:<solver>:UnsupportedOption` before `f(t, y)`. An illegal `MStateDependence` value, a Mass that is not a numeric matrix or handle, and a matrix of the wrong size or with complex or non-finite entries are `InvalidMass`. A singular or numerically singular matrix (`cond(M) > 1/(16 eps)`, a failed factorization, or a non-finite solve) is `SingularMassMatrix`. Disagreeing case spellings stay `AmbiguousOption`. `_value_key` keeps the array shape so `eye(2)` and `[1 0 0 1]` are not treated as the same Mass.

Constant Mass is checked and factored before the first `f(t, y)`. A handle return is checked at the evaluation that produced it. Error paths do not bind `t` / `y`.

## Compatibility

`Mass=[]` is the same as no Mass. Events, Refine, a `tspan` vector, and the one-output `sol` struct keep their existing shapes. Behaviour with no Mass option is unchanged.
