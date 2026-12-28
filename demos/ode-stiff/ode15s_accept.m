% Short ode15s acceptance script. S4 at the tight tolerance lives here,
% not in the unit tests. Default S4 stays in tests/unit/test_ode_stiff.py.
%
% Checks:
%   S4 tight: RelTol=1e-5, AbsTol=1e-8, tspan=[0 3000], y0=[2; 0]
%   completes with finite output, max|y1| in [1.95, 2.05], min(y1) < -1.9
%   S1 default: max|y-cos(t)| <= 1e-3 on the Prothero-Robinson example

fvd = @(t, y) [y(2); 1000 * (1 - y(1)^2) * y(2) - y(1)];
o = odeset('RelTol', 1e-5, 'AbsTol', 1e-8);
[t, y] = ode15s(fvd, [0 3000], [2; 0], o);
amp = max(abs(y(:, 1)));
ymin = min(y(:, 1));
finite = all(isfinite(t)) && all(isfinite(y(:)));
fprintf('S4 tight steps=%d amp=%.6f min=%.6f finite=%d t_end=%.6f\n', ...
    numel(t) - 1, amp, ymin, finite, t(end));

fpr = @(t, y) -1e4 * (y - cos(t)) - sin(t);
[tp, yp] = ode15s(fpr, [0 10], 1);
err = max(abs(yp - cos(tp)));
fprintf('S1 default err=%.3e steps=%d\n', err, numel(tp) - 1);
