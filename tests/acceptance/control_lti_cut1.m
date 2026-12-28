% M22 Cut 1 acceptance: continuous-time SISO tf / feedback / step.
[y1, t1] = step(tf(1, [1 1]), linspace(0, 5, 51));
e1 = max(abs(y1 - (1 - exp(-t1))));
[y2, t2] = step(tf(4, [1 2 4]), linspace(0, 8, 81));
wd = sqrt(3);
e2 = max(abs(y2 - (1 - exp(-t2) .* (cos(wd * t2) + sin(wd * t2) / wd))));
[y3, t3] = step(tf([2 1], [1 3]), linspace(0, 4, 41));
e3 = max(abs(y3 - (1/3 + (5/3) * exp(-3 * t3))));
G = tf(3, [1 1]);
T = feedback(G, 1);
tt = linspace(0, 10, 101);
[yf, tfb] = step(T, tt);
e4 = max(abs(yf - 0.75 * (1 - exp(-4 * tfb))));
maxerr = max([e1 e2 e3 e4 abs(y3(1) - 2)]);
fprintf('C1=%g C2=%g C3=%g C4=%g y3_0=%g maxerr=%g\n', e1, e2, e3, e4, y3(1), maxerr);
