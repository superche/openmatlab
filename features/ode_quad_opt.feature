Feature: ODE solvers, quadrature and optimisation (Epic #627)
  @needs_numpy
  Scenario: ode45 integrates exponential decay at requested times
    When I evaluate "[t, y] = ode45(@(t, y) -y, [0 0.5 1], 1); r = [numel(t) round(1e3 * y(end)) / 1e3];"
    Then variable "r" equals row [3, 0.368]

  # PRECISION lock ode_default_atol (1e-3). CAPABILITY locks: ie exact, t(end) before tf = 2.
  @needs_numpy
  Scenario: ode45 locates a terminal event and stops
    When I evaluate "f = [tempname '.m']; [p, n] = fileparts(f); fid = fopen(f, 'w'); fprintf(fid, 'function [v, ist, dir] = %s(t, y)\nv = y - 0.5;\nist = 1;\ndir = 0;\nend\n', n); fclose(fid); addpath(p); o = odeset('RelTol', 1e-3, 'AbsTol', 1e-6, 'Events', str2func(n)); [t, y, te, ye, ie] = ode45(@(tt, yy) -yy, [0 2], 1, o); r = [double(abs(te - log(2)) <= 1e-3) double(abs(ye - 0.5) <= 1e-3) double(ie == 1) double(abs(t(end) - te) <= 1e-3) double(t(end) < 2)];"
    Then variable "r" equals row [1, 1, 1, 1, 1]

  # PRECISION lock ode_default_atol (1e-3). Same terminal event on ode23.
  @needs_numpy
  Scenario: ode23 locates the same terminal event
    When I evaluate "f = [tempname '.m']; [p, n] = fileparts(f); fid = fopen(f, 'w'); fprintf(fid, 'function [v, ist, dir] = %s(t, y)\nv = y - 0.5;\nist = 1;\ndir = 0;\nend\n', n); fclose(fid); addpath(p); o = odeset('RelTol', 1e-3, 'AbsTol', 1e-6, 'Events', str2func(n)); [t, y, te, ye, ie] = ode23(@(tt, yy) -yy, [0 2], 1, o); r = [double(abs(te - log(2)) <= 1e-3) double(abs(ye - 0.5) <= 1e-3) double(ie == 1) double(abs(t(end) - te) <= 1e-3) double(t(end) < 2)];"
    Then variable "r" equals row [1, 1, 1, 1, 1]

  # PRECISION lock ode_default_atol. CAPABILITY: ie = [1; 2], integration reaches tf.
  @needs_numpy
  Scenario: ode45 records two non-terminal events and reaches tf
    When I evaluate "f = [tempname '.m']; [p, n] = fileparts(f); fid = fopen(f, 'w'); fprintf(fid, 'function [v, ist, dir] = %s(t, y)\nv = [y - 0.5; y - 0.25];\nist = [0; 0];\ndir = [0; 0];\nend\n', n); fclose(fid); addpath(p); o = odeset('RelTol', 1e-3, 'AbsTol', 1e-6, 'Events', str2func(n)); [t, y, te, ye, ie] = ode45(@(tt, yy) -yy, [0 2], 1, o); r = [double(max(abs(te - [log(2); log(4)])) <= 1e-3) double(max(abs(ye - [0.5; 0.25])) <= 1e-3) double(isequal(ie, [1; 2])) double(abs(y(end) - exp(-2)) <= 1e-3) double(t(end) == 2)];"
    Then variable "r" equals row [1, 1, 1, 1, 1]

  # PRECISION lock on the decreasing zero. CAPABILITY: direction +1 does not stop at pi/2.
  @needs_numpy
  Scenario: ode45 direction filter keeps only a decreasing zero on the oscillator
    When I evaluate "fd = [tempname '.m']; [pd, nd] = fileparts(fd); fid = fopen(fd, 'w'); fprintf(fid, 'function [v, ist, dir] = %s(t, y)\nv = y(1);\nist = 1;\ndir = -1;\nend\n', nd); fclose(fid); fu = [tempname '.m']; [pu, nu] = fileparts(fu); fid = fopen(fu, 'w'); fprintf(fid, 'function [v, ist, dir] = %s(t, y)\nv = y(1);\nist = 1;\ndir = 1;\nend\n', nu); fclose(fid); addpath(pd); addpath(pu); o = odeset('RelTol', 1e-3, 'AbsTol', 1e-6, 'Events', str2func(nd)); [t, y, te, ye, ie] = ode45(@(tt, yy) [yy(2); -yy(1)], [0 pi], [1; 0], o); u = odeset('RelTol', 1e-3, 'AbsTol', 1e-6, 'Events', str2func(nu)); [t2, y2, te2, ye2, ie2] = ode45(@(tt, yy) [yy(2); -yy(1)], [0 pi], [1; 0], u); r = [double(abs(te - pi/2) <= 1e-3) double(abs(ye(1)) <= 1e-3) double(abs(ye(2) + 1) <= 1e-3) double(ie == 1) double(abs(t(end) - te) <= 1e-3) double(numel(te2) == 0) double(t2(end) > 2)];"
    Then variable "r" equals row [1, 1, 1, 1, 1, 1, 1]

  # CAPABILITY: a legal Events handle does not make NonNegative succeed, and no outputs are bound.
  @needs_numpy
  Scenario: Events does not make NonNegative a supported option
    When I evaluate "try, [t, y, te, ye, ie] = ode45(@(t, y) error('integrated'), [0 1], 1, odeset('Events', @(t, y) y, 'NonNegative', 1)); r = [0 0 0]; catch err, r = [double(strcmp(err.identifier, 'OpenMATLAB:ode45:UnsupportedOption')) double(contains(err.message, 'option ''NonNegative''')) exist('t', 'var') + exist('te', 'var') + exist('ie', 'var')]; end"
    Then variable "r" equals row [1, 1, 0]

  @needs_numpy
  Scenario: quadrature and bounded minimisation
    When I evaluate "r = [quad(@(x) 3*x.^2, 0, 2) integral2(@(x, y) x.*y, 0, 1, 0, 2) round(1e4 * fminbnd(@(x) (x - 2).^2, 0, 5)) / 1e4];"
    Then variable "r" equals row [8, 1, 2]
