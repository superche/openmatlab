% Terminal event on y' = -y, y(0) = 1, tspan = [0 2].
% value = y - 0.5, isterminal = 1, direction = 0.
% Analytic result: te = log(2), ye = 0.5, ie = 1. Integration stops there.
% One output also carries sol.xe, sol.ye, and sol.ie. This demo does not call deval.

[t, y, te, ye, ie] = ode45(@(t, y) -y, [0 2], 1, odeset('Events', @hit_half));
fprintf('te=%.8f ye=%.8f ie=%.0f t_end=%.8f\n', te, ye, ie, t(end));
sol = ode45(@(t, y) -y, [0 2], 1, odeset('Events', @hit_half));
fprintf('sol.xe=%.8f sol.ye=%.8f sol.ie=%.0f solver=%s\n', sol.xe, sol.ye, sol.ie, sol.solver);

function [value, isterminal, direction] = hit_half(~, y)
value = y - 0.5;
isterminal = 1;
direction = 0;
end
