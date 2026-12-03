# Exploratory QA Agent — MVP Acceptance Criteria

## Target configuration and safety

- A run cannot start without a starting URL, authorized boundary, and execution budget.
- The agent does not navigate outside configured domains or explicitly permitted routes.
- Prohibited actions are skipped and recorded with a reason.
- The agent never performs irreversible or external side-effecting actions unless they are explicitly enabled.
- Credentials and configured sensitive fields are absent from user-visible logs and generated reports.

## Exploration and resilience

- Given a reachable authorized route, the agent records each visited URL and the action sequence leading to it.
- The agent records failures and continues to other reachable work when an individual page/action fails.
- A run stops when any configured time, action, depth, or safety budget is exhausted, and records which limit ended it.
- The run summary identifies visited routes, attempted actions, skipped actions, errors, and unvisited discovered routes where known.

## Candidate validation

- For every reported validated candidate, the agent makes at least one safe reproduction attempt.
- A report labels a non-reproduced anomaly as inconclusive rather than confirmed.
- Each finding explicitly states observed behavior, expected behavior or the expectation source, confidence, and validation outcome.
- The system prevents duplicate reports for the same candidate within a run, or links duplicates to a primary finding.

## Evidence and reporting

- Every finding has a stable identifier, timestamp, target URL, and ordered reproduction steps.
- Every validated candidate includes a screenshot or equivalent visual state capture when available.
- Where captured, relevant console errors and failed network requests are attached or linked to the finding.
- Reports identify browser/runtime context and the associated run identifier.
- A reviewer can access the complete evidence bundle from the structured finding record.

## Human review and outcome measurement

- A reviewer can mark each finding accepted, rejected, duplicate, or inconclusive and record an optional rationale.
- The system retains the reviewer decision with the finding.
- In a controlled representative test application containing seeded defects, the MVP identifies at least 80% of the agreed, reachable functional defects within its configured scope.
- At least 80% of reviewer-accepted findings include sufficient evidence for another team member to reproduce the behavior without direct assistance from the original operator.
- The false-positive rate and median review time are captured for every evaluation cohort; MVP launch thresholds must be agreed with the pilot team before production use.

## Definition of done for MVP

The MVP is acceptable when all criteria above are demonstrated against an authorized test application, using documented run configurations and retained evidence artifacts. Any criterion that cannot be objectively measured must be replaced with a pilot-team-approved metric before release.
