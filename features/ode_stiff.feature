Feature: ode15s stiff solver (References #1090)
  @needs_numpy
  Scenario: ode15s follows the Prothero-Robinson cosine at the default tolerance
    When I evaluate "f = @(t, y) -1e4 * (y - cos(t)) - sin(t); [t, y] = ode15s(f, [0 10], 1); r = [double(max(abs(y - cos(t))) <= 1e-3) double(numel(t) - 1 <= 500)];"
    Then variable "r" equals row [1, 1]

  @needs_numpy
  Scenario: ode15s returns the requested times and names itself in the solution struct
    When I evaluate "[t, y] = ode15s(@(t, y) -y, [0 0.5 1 2], 1); sol = ode15s(@(t, y) -y, [0 1], 1); r = [double(isequal(t, [0; 0.5; 1; 2])) double(strcmp(sol.solver, 'ode15s'))];"
    Then variable "r" equals row [1, 1]

  @needs_numpy
  Scenario: ode15s rejects Mass and Events before the ODE function runs
    When I evaluate "try, [t, y] = ode15s(@(t, y) error('integrated'), [0 1], 1, odeset('Mass', 1)); r = [0 0 0]; catch err, r = [double(strcmp(err.identifier, 'OpenMATLAB:ode15s:UnsupportedOption')) double(contains(err.message, 'option ''Mass''')) exist('t', 'var')]; end"
    Then variable "r" equals row [1, 1, 0]

  @needs_numpy
  Scenario: ode15s rejects Events before the ODE function runs
    When I evaluate "try, [t, y] = ode15s(@(t, y) error('integrated'), [0 1], 1, odeset('Events', @(t, y) y)); r = [0 0 0]; catch err, r = [double(strcmp(err.identifier, 'OpenMATLAB:ode15s:UnsupportedOption')) double(contains(err.message, 'option ''Events''')) exist('t', 'var')]; end"
    Then variable "r" equals row [1, 1, 0]
