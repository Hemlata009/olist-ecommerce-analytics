---
schema_version: '1.3'
id: dec_8cddefb5ecfe4a56abc9d8b8c0c0f33b
revision: 1
title: 'One review per order: keep the latest by answer timestamp'
status: proposed
summary: When an order has several reviews, K13 and K14 use the one with the latest review_answer_timestamp.
context: Some orders have more than one review, so a plain join duplicates orders.
rationale: Gives one row per order and keeps the customer's most recent opinion.
alternatives:
- name: Average all reviews of the order
  description: ''
  rejected_reason: Blurs the score scale
- name: Keep the first review
  description: ''
  rejected_reason: Ignores later changes of mind
consequences:
- Phase 1 counts affected orders and logs the effect
scope:
  repository: null
  components: []
  paths: []
  tags:
  - kpi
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
created_at: '2026-11-29T08:05:48.031005Z'
updated_at: '2026-11-29T08:05:48.031005Z'
---

# One review per order: keep the latest by answer timestamp

**Status:** `proposed`  
**Decision ID:** `dec_8cddefb5ecfe4a56abc9d8b8c0c0f33b`  
**Revision:** `1`

## Summary

When an order has several reviews, K13 and K14 use the one with the latest review_answer_timestamp.

## Context

Some orders have more than one review, so a plain join duplicates orders.

## Rationale

Gives one row per order and keeps the customer's most recent opinion.

## Alternatives considered

### Average all reviews of the order

_No description._

**Why not selected:** Blurs the score scale

### Keep the first review

_No description._

**Why not selected:** Ignores later changes of mind

## Consequences

- Phase 1 counts affected orders and logs the effect

## Scope

- Components: —
- Paths: —
- Tags: kpi

## People

- Proposed by: agent:claude-code

---
_Generated from the YAML frontmatter. Edit frontmatter fields to change the record._
