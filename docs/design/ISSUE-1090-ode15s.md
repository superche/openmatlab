# References #1090: ode15s NDF stiff solver

`ode15s` is a clean-room variable-step, variable-order solver for stiff ODEs. The public sources are Shampine and Reichelt, *The MATLAB ODE Suite*, SIAM J. Sci. Comput. 18 (1997), and the published `ode15s` option list. The implementation is pure NumPy in `src/openmatlab/libs/ode_stiff.py` and is registered from `odeopt.register`.

## Method

Orders 1 through 5 use the Klopfenstein–Shampine NDF coefficients. Each step predicts from the backward-difference table, then corrects with modified Newton iteration. The iteration matrix uses a column finite-difference Jacobian, scaled by `max(|y_j|, AbsTol_j/RelTol)`. The local-error estimate is the published NDF coefficient times the Newton correction, tested with the mixed max-norm `threshold = AbsTol/RelTol`. A step is accepted when that weighted error is at most `RelTol`.

The step size stays constant unless the order or the step must change. A step change rebuilds the difference table with the paper's `R` and `U` matrices. Output at a `tspan` vector, and `Refine` points, uses the same backward-difference interpolant. Integration may run backward.

## Options

`ode15s` applies `RelTol`, `AbsTol` (scalar or length-n), `MaxStep`, `InitialStep`, and `Refine` (default 1). It checks that list itself. `Mass`, `Events`, and the other unimplemented fields raise `OpenMATLAB:ode15s:UnsupportedOption` before the first `f(t, y)` call. `ode45` and `ode23` still pass their own applied set, which includes `Events`.

## Out of scope

Mass matrices, event location, analytic or sparse Jacobians, `BDF='on'`, `MaxOrder`, `deval`, and the other stiff solvers stay unimplemented.
