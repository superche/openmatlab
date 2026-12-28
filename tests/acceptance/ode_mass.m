% M21 #1089 acceptance: nonsingular Mass on ode45 and ode23.
% Default endpoint residual 1e-3. Prints 1 when every check holds.

M = [2 1; 1 3];
o = odeset('Mass', M);
[~, y45] = ode45(@(t, y) -M*y, [0 2], [1; 2], o);
[~, y23] = ode23(@(t, y) -M*y, [0 2], [1; 2], o);
exact = [exp(-2), 2*exp(-2)];
a1 = max(abs(y45(end, :) - exact)) <= 1e-3 && max(abs(y23(end, :) - exact)) <= 1e-3;

Md = diag([2 4]);
od = odeset('Mass', Md);
[~, yd] = ode45(@(t, y) -y, [0 2], [1; 1], od);
ed = [exp(-1), exp(-0.5)];
extra = max(abs(yd(end, :) - ed)) <= 1e-3 && max(abs(yd(end, :) - [exp(-2), exp(-2)])) > 1e-3;

ot = odeset('Mass', @(t) 1+t, 'MStateDependence', 'none');
[~, yt] = ode45(@(t, y) -y, [0 3], 1, ot);
a3 = abs(yt(end) - 0.25) <= 1e-3;

Ms = @(t, y) [1 0; 0 1+y(1)^2];
fs = @(t, y) [-y(1); -2*y(1)^2*(1+y(1)^2)];
[~, ys] = ode45(fs, [0 2], [1; 1], odeset('Mass', Ms));
a4 = max(abs(ys(end, :) - [exp(-2), exp(-4)])) <= 1e-3;

try
    [tb, yb] = ode45(@(t, y) -y, [0 1], [1; 1], odeset('Mass', [1 1; 1 1]));
    bad = 0;
catch err
    bad = strcmp(err.identifier, 'OpenMATLAB:ode45:SingularMassMatrix') && exist('tb', 'var') == 0;
end

ok = a1 && extra && a3 && a4 && bad;
if ~ok
    error('OpenMATLAB:ode_mass:Acceptance', 'M21 #1089 Mass acceptance checks failed.');
end
disp(ok);
