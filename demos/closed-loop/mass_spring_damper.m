% M23 (#1092): computed closed-loop position response, not a dataset replay.
% Plant P(s)=1/(m*s^2+c*s+k), proportional controller K, unity feedback.
% Change only mass to reveal the transient difference at the same DC gain.
k = 1;
c = 4;
K = 3;
m1 = 1;
m2 = 4;
requested = (0:0.1:30)';
G1 = tf(K, [m1 c k]);
G2 = tf(K, [m2 c k]);
H1 = feedback(G1, 1);
H2 = feedback(G2, 1);
[y1, t1] = step(H1, requested);
[y2, t2] = step(H2, requested);

% Independent closed forms for these fixed model parameters, on the
% requested grid (not the returned times). Gate before writing artifacts.
wd = sqrt(3)/2;
ref1 = 0.75 * (1 - exp(-2*requested) .* (1 + 2*requested));
ref2 = 0.75 * (1 - exp(-requested/2) .* (cos(wd*requested) + sin(wd*requested)/sqrt(3)));
assert(isequal(size(y1), [301 1]) && isequal(size(y2), [301 1]));
assert(isequal(size(t1), [301 1]) && isequal(size(t2), [301 1]));
assert(max(abs(t1-requested)) <= 1e-12 && max(abs(t2-requested)) <= 1e-12);
err1 = max(abs(y1-ref1));
err2 = max(abs(y2-ref2));
assert(err1 <= 1e-8 && err2 <= 1e-8);
fprintf('M23 m=1 maxerr=%.3e x(4)=%.9f x(30)=%.9f\n', err1, y1(41), y1(end));
fprintf('M23 m=4 maxerr=%.3e x(4)=%.9f x(30)=%.9f\n', err2, y2(41), y2(end));

here = fileparts(mfilename('fullpath'));
out_dir = fullfile(here, 'out');
if ~isfolder(out_dir)
    mkdir(out_dir);
end
writematrix([t1 y1 y2], fullfile(out_dir, 'response.csv'));
f = figure;
plot(t1, y1, 'b-');
hold on;
plot(t2, y2, 'r--');
xlabel('Time (s)');
ylabel('Position (m)');
title('Closed-loop step: changing mass only');
legend('m = 1 kg', 'm = 4 kg');
grid on;
saveas(f, fullfile(out_dir, 'response.png'));
