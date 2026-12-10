# Based test development

Apply to tests and test infrastructure development.

## Vocabulary

- **Documented requirement:** A behavioral contract stated by the declaration, standing document, or other artifact that project rules make authoritative.
- **Requirement gap:** Behavior needed by a test that no authoritative artifact states.

## Requirement authority

- Resolve the authoritative requirement source under project rules before mapping a test.
- When authority depends on recency, inspect uncommitted changes before version-control history.
- Report each disagreement between related requirement sources and each difference between the authoritative requirement and the observed implementation before writing a test that depends on it.
- Report a requirement gap to the user instead of deriving behavior from the implementation, an existing test, or a test double. Add the dependent test only after the behavior is confirmed and stated in its owning requirement source.

## Document and test development

- Treat each documented requirement and its mapped tests as one specification unit.
- Use an existing requirement identifier for the mapping when the project defines one. Otherwise identify the requirement source, section, and behavior that the test covers.
- Keep the mapping where a project reader can inspect it from the requirement source or test.

## Select tests or validation

Classify each acceptance criterion before writing a test.

- Map behavior to an automated test only when a caller can observe the result through a public API, command, protocol, user interface, or produced runtime state. State the manual validation procedure and limit in the standing document when automation cannot exercise the behavior.
- Map source-tree structure, file presence, file absence, filenames, manifest declarations, package contents, documentation text, generated files, and formatting to a validation command.
- Do not add a test whose sole observation is that a repository file exists, does not exist, or contains exact text.
- A test MAY read a repository file when production consumes that file at runtime. Exercise the production consumer and assert its result instead of asserting the file's raw structure.
- Validate distributed contents through the package manager, archive, installed copy, schema validator, compiler, formatter, or linter that consumes them.

## Test-driven development

For each behavior selected for automated testing:

1. Write or update its mapped test alongside the owning requirement update.
2. Run the test and confirm that it fails for the expected missing behavior.
3. Add the smallest production implementation that makes the test pass.
4. Run the affected tests and confirm that they pass.
5. Refactor the tests and production implementation while the tests remain passing.

For a refactor that preserves documented behavior, run the mapped tests before and after the production implementation change. Do not add behavior to justify a new test.

## Test scope

- Test confirmed documented requirements. Do not derive requirements from the current implementation.
- Each assertion MUST check only behavior or a precondition that the mapped requirement states.
- An assertion MUST NOT depend on unstated call order, call count, internal state, or diagnostic text.
- Assert on observable behavior and state rather than incidental implementation structure.
- Test error behavior, compatibility guarantees, and boundary conditions when the documented requirement defines them.
- When changing a test file, inspect its existing assertions and test-double results. Report each unsupported check or result to the user with a proposed removal.

## Test cases

- Store standalone test files under `tests/`.
- Separate arrange, act, and assert sections with one blank line.
- Assert test-arrangement preconditions needed to interpret the behavior result. Do not use precondition assertions to enforce repository layout or implementation choices.
- Name each test case `<outcome><condition>`.
- Combine cases that verify the same outcome into one data-driven suite. Name the suite for the outcome and each case for its condition.

## Test doubles

- Substitute a dependency through its declared interface.
- Define a test double only when a test must observe or control interaction through that interface.
- Group reusable mocks, fakes, and stubs by the production component whose interface they implement.
- Use the selected test framework's test-double mechanism when it preserves the interface contract.
- Configure each test-double result with a value or sequence that the production dependency permits under its contract or that the wrapped external program can produce.
