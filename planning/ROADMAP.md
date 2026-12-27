# Roadmap

One row per step, in order. Each step gets a one-page plan, written just before
the step starts. Update the status here when a step starts or finishes.

| # | Step | Depends on | Status | Plan |
|---|---|---|---|---|
| 0 | Database, roles, ETL | - | Done | - |
| 1 | Repo cleanup and ETL test isolation | 0 | Done | [01](01-repo-cleanup.md) |
| 2 | Analytics queries | 1 | Not started | - |
| 3 | Point-in-time features and fraud model | 1 | Not started | - |
| 4 | `warehouse-mcp` with SQL validation and audit logging | 1 | Not started | - |
| 5 | `scoring-mcp` | 3, 4 | Not started | - |
| 6 | Agent, approvals, tool-call limits | 4, 5 | Not started | - |
| 7 | Evaluation tasks and injection suite, guardrails on and off | 6 | Not started | - |
| 8 | Chat UI, README results, demo | 7 | Not started | - |

SQL validation and audit logging ship with the first MCP server, so an unguarded
version never exists.

Optional, only after step 8: `case-mcp`, `ledger-mcp`, streaming.

## Open decisions

| Decide in | Question |
|---|---|
| 3 | Which role writes `fraud_score`? `pia_eval` is read-only and `pia_mcp` must stay so. |
| 5 | How does `scoring-mcp` get merchant fraud rates? It cannot read labels, so they probably ship with the model file. |
| 7 | Which tasks replace the guide's fraud-rate questions? `is_fraud` stays hidden from the agent. |

## Plan format

Name plans `NN-short-name.md`, with these sections:

1. **Goal**: one or two sentences, and what is out of scope.
2. **Decisions**: each choice and its reason.
3. **Preflight**: commands that must pass before work starts.
4. **Tasks**: a checklist. Every task ends with `Verify:` and a checkable result.
5. **Result**: filled in at the end with measured outcomes, including failures.

Tick a task only after its check has passed. Finish or close a plan before
starting the next one.
