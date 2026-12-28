Feature: Continuous-time SISO tf, feedback, and step (M22 Cut 1)
  @needs_numpy
  Scenario: first-order step matches 1-exp(-t)
    When I evaluate "[y, t] = step(tf(1, [1 1]), linspace(0, 5, 51)); r = [size(y,1) size(y,2) size(t,1) size(t,2) double(max(abs(y - (1 - exp(-t)))) <= 1e-10)];"
    Then variable "r" equals row [51, 1, 51, 1, 1]

  @needs_numpy
  Scenario: second-order underdamped step matches the analytic response
    When I evaluate "[y, t] = step(tf(4, [1 2 4]), linspace(0, 8, 81)); wd = sqrt(3); ye = 1 - exp(-t) .* (cos(wd * t) + sin(wd * t) / wd); r = double(max(abs(y - ye)) <= 1e-10);"
    Then variable "r" equals row [1]

  @needs_numpy
  Scenario: feedback loop step matches 3/(s+4)
    When I evaluate "T = feedback(tf(3, [1 1]), 1); [y, t] = step(T, linspace(0, 10, 101)); ye = 0.75 * (1 - exp(-4 * t)); r = [size(y,1) size(y,2) double(max(abs(y - ye)) <= 1e-10)];"
    Then variable "r" equals row [101, 1, 1]

  @needs_numpy
  Scenario: discrete-time tf is rejected
    When I evaluate "try, tf(1, [1 1], 0.2); r = 0; catch err, r = double(strcmp(err.identifier, 'OpenMATLAB:tf:UnsupportedDiscreteTime')); end"
    Then variable "r" equals row [1]
