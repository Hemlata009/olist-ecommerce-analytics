---
schema_version: '1.3'
id: dec_2a0ccab71d864b4c9e83ae7c8779b0de
revision: 1
title: RFM table is precomputed and loaded into Power BI as a CSV
status: proposed
summary: powerbi/rfm_customer.csv carries R, F, M scores and segment per customer_unique_id; K16 measures
  count it.
context: DAX has no NTILE with a deterministic tie-break, so a DAX-native RFM would not match Python and
  SQL.
rationale: Keeps K16 identical across the three tools (R1).
alternatives:
- name: Calculated column with RANKX
  description: ''
  rejected_reason: Tie handling differs from NTILE, breaking reconciliation
consequences:
- RFM CSV must be regenerated if data changes
scope:
  repository: null
  components: []
  paths:
  - powerbi/
  tags:
  - powerbi
  - rfm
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
created_at: '2026-11-29T08:14:51.215505Z'
updated_at: '2026-11-29T08:14:51.215505Z'
---

# RFM table is precomputed and loaded into Power BI as a CSV

**Status:** `proposed`  
**Decision ID:** `dec_2a0ccab71d864b4c9e83ae7c8779b0de`  
**Revision:** `1`

## Summary

powerbi/rfm_customer.csv carries R, F, M scores and segment per customer_unique_id; K16 measures count it.

## Context

DAX has no NTILE with a deterministic tie-break, so a DAX-native RFM would not match Python and SQL.

## Rationale

Keeps K16 identical across the three tools (R1).

## Alternatives considered

### Calculated column with RANKX

_No description._

**Why not selected:** Tie handling differs from NTILE, breaking reconciliation

## Consequences

- RFM CSV must be regenerated if data changes

## Scope

- Components: —
- Paths: powerbi/
- Tags: powerbi, rfm

## People

- Proposed by: agent:claude-code

---
_Generated from the YAML frontmatter. Edit frontmatter fields to change the record._
