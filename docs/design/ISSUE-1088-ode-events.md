# #1088: event location on ode45 and ode23

`ode45` and `ode23` locate zeros of a legal `odeset` `Events` handle. This is the M21 first cut only. It does not add `deval`, a mass matrix, a stiff solver, or any other `#657` item.

The public contract is the `ode45` / `ode23` / `odeset` reference pages and the ODE event-location description: `[value, isterminal, direction] = events(t, y)`. A zero of `value` is an event. `isterminal` nonzero stops the integration. `direction` is `0` (either way), positive (increasing only), or negative (decreasing only). `ie` is the 1-based component index.

## What the step does

After a step is accepted, the solver evaluates the event function at the two ends. A component whose value changes sign, or hits zero at the right end, is a candidate. A zero already present at the left end is not a new event, including a zero at the initial time: location looks for a sign change, and there is no earlier point to cross from.

The root is the zero of that component on the same cubic Hermite extension the solver already uses for dense output. The search is bisection on the accepted step. It does not call `f` again and it does not replace the extension.

If several components cross in one step, they are kept in integration order, then by index. The first terminal event ends the step. `t(end)` is that event time. Later zeros in the step are dropped. A non-terminal event is recorded and the step still runs to its accepted end, and on to `tf`.

`direction > 0` keeps a crossing that comes from below. `direction < 0` keeps one that comes from above.

On `y' = [y(2); -y(1)]`, `y(0) = [1; 0]`, `value = y(1)` is `cos(t)`. It decreases through zero at `π/2` and increases through zero at `3π/2`. `direction = -1` on `[0, π]` stops at `π/2`. `direction = +1` on `[0, π]` finds no zero and runs to `π`. On `[0, 2π]` that same `+1` handle stops at `3π/2`.

## Outputs

Five outputs are `[t, y, te, ye, ie]`. `te` and `ie` are columns. `ye` has one row per event. With no event, those arrays are empty (`0×1`, `0×n`, `0×1`).

One output is the existing `solver` / `x` / `y` struct. When an Events handle is set, it also has `xe` / `ye` / `ie`, shaped like `x` / `y` (`xe` and `ie` are rows, `ye` has one column per event). An empty Events field does not add those fields. There is no `deval`.

## Errors

A nonempty Events value that is not a function handle is `OpenMATLAB:<solver>:InvalidEvent`, before `f(t, y)`, and it does not bind `t` / `y` / `te` / `ye` / `ie`. A handle that does not return three real vectors of equal length raises the same identifier (an `EvalError` from the handle itself is left as that error). No Python traceback is shown.

`Mass`, `NonNegative`, `OutputFcn`, `OutputSel`, `Jacobian`, `JPattern`, `MaxOrder`, `MassSingular`, `MStateDependence`, `MvPattern`, `InitialSlope`, and a non-`off` `NormControl` / `Stats` / `BDF` / `Vectorized` / `JConstant` still raise `OpenMATLAB:<solver>:UnsupportedOption` before `f(t, y)`, including when Events is set beside them. `MinStep` is still `MATLAB:odeset:InvalidPropName`.

## Locks

Precision locks and budget locks live in `docs/locks/precision_budget_manifest.json`. The pin is `docs/locks/precision_budget_manifest.sha256`, the SHA-256 of that file (`sha256sum -c` from the repo root). `tests/unit/test_precision_budget_manifest.py` fails the `test` job when the pin does not match, or when the cited sources (including the corpus baseline file and the 20 s corpus budget) disagree with the manifest. Event residual checks call those precision locks by id. Capability checks (exact `ie`, stop before `tf`, direction filter, unbound outputs) are separate and do not reuse an unmarked tolerance.
