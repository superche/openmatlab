Feature: ACID upstream skip is not a passing workload (#1112)
  Scenario Outline: Corpus consumes the returned status struct, not stdout
    When the sandboxed ACID scene returns <case>
    Then its T0 parse passes and T1 and T2 are <verdict>
    And only a genuine pass satisfies a formerly passing baseline

    Examples:
      | case          | verdict |
      | skip          | skip    |
      | ordinary      | pass    |
      | false         | pass    |
      | runtime error | error   |
      | malformed     | error   |
      | missing       | error   |
      | exit          | error   |

  Scenario: A non-ACID script has no ACID status contract
    When an ordinary script assigns a skip field
    Then the ordinary script still passes
