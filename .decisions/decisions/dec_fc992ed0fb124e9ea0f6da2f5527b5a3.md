---
schema_version: '1.3'
id: dec_fc992ed0fb124e9ea0f6da2f5527b5a3
revision: 1
title: 'Order statuses: K1/K2 use delivered only; K12 uses canceled over all orders'
status: proposed
summary: Eight statuses exist (delivered 96,478; shipped 1,107; canceled 625; unavailable 609; invoiced
  314; processing 301; created 5; approved 2). Only delivered feeds K1-K3, K8-K11, K15, K16. K12 = canceled
  / all orders. unavailable is reported but not counted as cancelled.
context: reports/results/p1_order_statuses.csv. 8 delivered orders have no customer delivery date; 6 non-delivered
  orders do.
rationale: Matches the frozen KPI table. unavailable is a distinct stock failure, so folding it into cancellations
  would change K12 from its frozen definition.
alternatives:
- name: Count unavailable as cancelled
  description: ''
  rejected_reason: Changes the frozen K12 definition
consequences:
- Delivered orders without a delivery date count in K1/K2 but not in K8-K11
- Non-delivered orders with a delivery date are kept in the data and ignored by delivery KPIs
scope:
  repository: null
  components: []
  paths:
  - docs/kpi_definitions.md
  tags:
  - kpi
  - phase1
proposed_by: agent:claude-code
decided_by: null
decided_at: null
approval: null
approvals: []
review_by: null
sources: []
implementation:
  status: not_started
  pull_requests: []
  commits: []
  notes: ''
created_at: '2026-11-29T08:14:45.731861Z'
updated_at: '2026-11-29T08:14:45.731861Z'
---

# Order statuses: K1/K2 use delivered only; K12 uses canceled over all orders

**Status:** `proposed`  
**Decision ID:** `dec_fc992ed0fb124e9ea0f6da2f5527b5a3`  
**Revision:** `1`

## Summary

Eight statuses exist (delivered 96,478; shipped 1,107; canceled 625; unavailable 609; invoiced 314; processing 301; created 5; approved 2). Only delivered feeds K1-K3, K8-K11, K15, K16. K12 = canceled / all orders. unavailable is reported but not counted as cancelled.

## Context

reports/results/p1_order_statuses.csv. 8 delivered orders have no customer delivery date; 6 non-delivered orders do.

## Rationale

Matches the frozen KPI table. unavailable is a distinct stock failure, so folding it into cancellations would change K12 from its frozen definition.

## Alternatives considered

### Count unavailable as cancelled

_No description._

**Why not selected:** Changes the frozen K12 definition

## Consequences

- Delivered orders without a delivery date count in K1/K2 but not in K8-K11
- Non-delivered orders with a delivery date are kept in the data and ignored by delivery KPIs

## Scope

- Components: —
- Paths: docs/kpi_definitions.md
- Tags: kpi, phase1

## People

- Proposed by: agent:claude-code

---
_Generated from the YAML frontmatter. Edit frontmatter fields to change the record._
