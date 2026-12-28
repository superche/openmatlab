Feature: Continuous-time SISO lsim (M22 Cut 2)
  @needs_numpy
  Scenario: first-order ramp lsim matches t-1+exp(-t)
    When I evaluate "t = linspace(0, 5, 51); [y, tOut] = lsim(tf(1, [1 1]), t, t); r = [size(y,1) size(y,2) size(tOut,1) size(tOut,2) double(max(abs(y - (tOut - 1 + exp(-tOut)))) <= 1e-10)];"
    Then variable "r" equals row [51, 1, 51, 1, 1]

  @needs_numpy
  Scenario: piecewise-linear triangle input matches the analytic FOH response
    When I evaluate "t = linspace(0, 4, 41); t = t(:); u = t; u(t > 1) = 2 - t(t > 1); u(t > 2) = 0; y = lsim(tf(1, [1 1]), u, t); ye = t - 1 + exp(-t); ye(t > 1) = 3 - t(t > 1) + (1 - 2*exp(1)) * exp(-t(t > 1)); ye(t > 2) = (1 + exp(-2) - 2*exp(-1)) * exp(-(t(t > 2) - 2)); r = double(max(abs(y - ye)) <= 1e-10);"
    Then variable "r" equals row [1]

  @needs_numpy
  Scenario: feedback loop lsim matches the ramp response of 3/(s+4)
    When I evaluate "T = feedback(tf(3, [1 1]), 1); t = linspace(0, 10, 101); t = t(:); y = lsim(T, t, t); ye = 0.75 * t - 3/16 + (3/16) * exp(-4 * t); r = [size(y,1) size(y,2) double(max(abs(y - ye)) <= 1e-10)];"
    Then variable "r" equals row [101, 1, 1]

  @needs_numpy
  Scenario: nonzero time origin is rejected
    When I evaluate "try, lsim(tf(1, [1 1]), [0 1], [1 2]); r = 0; catch err, r = double(strcmp(err.identifier, 'OpenMATLAB:lsim:InvalidArgument')); end"
    Then variable "r" equals row [1]
