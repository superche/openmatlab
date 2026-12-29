Feature: Computed mass-spring-damper closed-loop demonstration (M23, #1092)
  @needs_numpy @needs_matplotlib
  Scenario: Changing mass changes the transient, not the final position
    When I run the closed-loop mass-spring-damper demo
    Then both exported responses satisfy the independent closed-loop reference
    And the computed response chart is exported
