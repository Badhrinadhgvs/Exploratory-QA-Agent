# Exploratory QA Agent — User Flows

## 1. Configure an authorized target

1. QA engineer creates a target configuration.
2. They provide a starting URL, approved domains/routes, test authentication, and execution budget.
3. They declare prohibited actions and data-handling restrictions.
4. The system validates the configuration and displays the effective boundary.
5. The QA engineer approves the configuration for a run.

**Outcome:** Exploration has explicit authorization and safety limits.

## 2. Run autonomous exploration

1. QA engineer starts a run from an approved target configuration.
2. The system opens the starting route, authenticates if configured, and records its environment.
3. It discovers pages and visible interactions within the configured boundary.
4. It prioritizes unexplored paths and meaningful state transitions while enforcing run budgets.
5. The system displays progress, explored routes, skipped actions, failures, and remaining budget.

**Outcome:** The application is explored with an auditable trace rather than an opaque browser session.

## 3. Detect and validate a candidate issue

1. The system observes an anomaly, such as an application error, failed request, broken navigation, or inconsistent state.
2. It records the triggering path and immediate evidence.
3. It repeats the minimal relevant sequence when safe to do so.
4. If the behavior recurs, it marks the item as a validated candidate; otherwise, it records it as inconclusive.
5. It assigns confidence based on repeatability and available evidence.

**Outcome:** A suspicious observation is separated from a repeatable candidate defect.

## 4. Review an evidence-rich report

1. Reviewer opens a candidate finding.
2. They see the summary, expected and observed behavior, severity/confidence guidance, and reproduction steps.
3. They inspect supporting screenshots, trace, browser/runtime details, and relevant console/network events.
4. They mark the finding accepted, rejected, duplicate, or inconclusive and optionally record a reason.

**Outcome:** The team can make a fast, informed triage decision.

## 5. Share an approved finding

1. Reviewer selects an accepted finding.
2. The system exports a structured report or sends it through a configured integration.
3. The exported record preserves evidence references and report identity.
4. The system records the delivery result without automatically changing application code or production state.

**Outcome:** Approved defects enter the team workflow with their evidence intact.

## 6. Stop or recover a run

1. Operator stops a run, or the system reaches its time, action, or safety limit.
2. The system safely ends active browser work.
3. It marks the run as completed, stopped, or failed with a reason.
4. Partial coverage, skipped actions, and collected findings remain available for review.

**Outcome:** Bounded operation does not discard useful evidence or conceal incomplete coverage.
