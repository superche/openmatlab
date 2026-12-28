Feature: ODE mass matrix on ode45 and ode23 (#1089)
  # PRECISION: default endpoint 1e-3, tight 1e-7, A5 global 1e-5, events 1e-3.

  @needs_numpy
  Scenario: ode45 constant coupled Mass matches the analytic decay
    When I evaluate "M = [2 1; 1 3]; o = odeset('Mass', M); [t, y] = ode45(@(t, y) -M*y, [0 2], [1; 2], o); r = [double(max(abs(y(end, :) - [exp(-2) 2*exp(-2)])) <= 1e-3)];"
    Then variable "r" equals row [1]

  @needs_numpy
  Scenario: ode23 constant coupled Mass matches the analytic decay
    When I evaluate "M = [2 1; 1 3]; o = odeset('Mass', M); [t, y] = ode23(@(t, y) -M*y, [0 2], [1; 2], o); r = [double(max(abs(y(end, :) - [exp(-2) 2*exp(-2)])) <= 1e-3)];"
    Then variable "r" equals row [1]

  @needs_numpy
  Scenario: diagonal Mass changes the decay rates
    When I evaluate "M = diag([2 4]); o = odeset('Mass', M); [t, y] = ode45(@(t, y) -y, [0 2], [1; 1], o); [u, z] = ode23(@(t, y) -y, [0 2], [1; 1], o); r = [double(max(abs(y(end, :) - [exp(-1) exp(-0.5)])) <= 1e-3) double(max(abs(z(end, :) - [exp(-1) exp(-0.5)])) <= 1e-3) double(max(abs(y(end, :) - [exp(-2) exp(-2)])) > 1e-3)];"
    Then variable "r" equals row [1, 1, 1]

  @needs_numpy
  Scenario: time-dependent Mass with MStateDependence none
    When I evaluate "o = odeset('Mass', @(t) 1+t, 'MStateDependence', 'none'); [t, y] = ode45(@(t, y) -y, [0 3], 1, o); [u, z] = ode23(@(t, y) -y, [0 3], 1, o); r = [double(abs(y(end) - 0.25) <= 1e-3) double(abs(z(end) - 0.25) <= 1e-3)];"
    Then variable "r" equals row [1, 1]

  @needs_numpy
  Scenario: state-dependent Mass uses the default weak dependence
    When I evaluate "Mass = @(t, y) [1 0; 0 1+y(1)^2]; f = @(t, y) [-y(1); -2*y(1)^2*(1+y(1)^2)]; o = odeset('Mass', Mass); [t, y] = ode45(f, [0 2], [1; 1], o); r = [double(max(abs(y(end, :) - [exp(-2) exp(-4)])) <= 1e-3)];"
    Then variable "r" equals row [1]

  @needs_numpy
  Scenario: singular Mass errors and does not bind outputs
    When I evaluate "try, [t, y] = ode45(@(t, y) error('integrated'), [0 1], [1; 1], odeset('Mass', [1 1; 1 1])); r = [0 0]; catch err, r = [double(strcmp(err.identifier, 'OpenMATLAB:ode45:SingularMassMatrix')) exist('t', 'var') + exist('y', 'var')]; end"
    Then variable "r" equals row [1, 0]

  @needs_numpy
  Scenario: MassSingular stays unsupported beside a Mass matrix
    When I evaluate "try, [t, y] = ode23(@(t, y) error('integrated'), [0 1], [1; 1], odeset('Mass', eye(2), 'MassSingular', 'yes')); r = [0 0 0]; catch err, r = [double(strcmp(err.identifier, 'OpenMATLAB:ode23:UnsupportedOption')) double(contains(err.message, 'option ''MassSingular''')) exist('t', 'var') + exist('y', 'var')]; end"
    Then variable "r" equals row [1, 1, 0]
