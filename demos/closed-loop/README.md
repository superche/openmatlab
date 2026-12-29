# M23: mass–spring–damper closed-loop simulation (#1092)

A unit position step drives a proportional controller with gain K=3 N/m,
a spring with k=1 N/m and viscous damping c=4 N s/m. The plant is initially
at rest, with unity negative feedback. Only the mass changes: 1 kg vs 4 kg.
No dataset or prerecorded response is used.

From the repository root (with NumPy and Matplotlib installed):

```bash
openmatlab -e "run('demos/closed-loop/mass_spring_damper.m')"
```

The script invokes the M22 `tf`, `feedback`, and `step` builtins.
It computes the transfer function 3/(m s² + 4s + 4) and samples 0–30 s
at 0.1 s intervals. It needs no M21 ODE or event solver, and it does not
claim full control toolbox compatibility.

| Mass | Exact response |
| --- | --- |
| 1 kg (critical damping) | 0.75[1 − exp(−2t)(1 + 2t)] |
| 4 kg (underdamping) | 0.75[1 − exp(−t/2)(cos(√3 t/2) + sin(√3 t/2)/√3)] |

Both converge to 0.75 m. At t=4 s the displacement is about 0.747735627
and 0.864842076 m, respectively. These are analytic reference values,
not inputs to the simulation. The same final value does not make the
two transients interchangeable.

## Acceptance

- Both computed time and position vectors must be 301×1.
- Returned time must match the independently requested grid within 1e-12 s.
- Each computed response must match its analytic reference at every grid
  point to absolute error ≤ 1e-8 m.
- The same script exports `out/response.csv` (time, mass 1, mass 4;
  three columns, no header) and `out/response.png` (both computed curves).
  The generated files are ignored by Git, not replayed.
- C-MAPSS remains an analysis of published data; this is a newly computed
  closed-loop simulation. It is not a Simulink or high-fidelity engine model.

The automated Gherkin test runs this script through the command-line entry
point in an isolated temporary directory and compares the exported vectors
to an independent reference, including the requested grid.
