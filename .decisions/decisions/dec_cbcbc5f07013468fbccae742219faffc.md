---
schema_version: '1.3'
id: dec_cbcbc5f07013468fbccae742219faffc
revision: 1
title: 'Star schema shape: customer_id-grain dim_customer, order-level aggregates on fact_orders, prefixes
  missing from geolocation added with null coordinates'
status: proposed
summary: fact_orders carries item/payment aggregates and delivery fields; dim_customer is per customer_id
  with customer_unique_id; dim_geography gets 162 extra prefixes (null lat/lng) so FKs hold; review text
  not stored; categories without a translation keep the Portuguese name, missing categories are labelled
  unknown.
context: Phase 2 treatment log in reports/results/p2_treatment_log.csv.
rationale: Aggregating items and payments to order level before joining is what prevents revenue inflation
  (R2); the negative controls in p2_revenue_join_checks.csv inflate K1 by 4.5% (raw payments) and 0.4%
  (raw reviews).
alternatives:
- name: Drop orders/customers with unmatched zip prefixes
  description: ''
  rejected_reason: Blind drop, loses revenue
- name: Impute coordinates
  description: ''
  rejected_reason: Invents data
consequences:
- Geography coordinates are null for 162 prefixes
scope:
  repository: null
  components: []
  paths:
  - notebooks/02_cleaning.ipynb
  - docs/data_dictionary.md
  tags:
  - schema
  - phase2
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
created_at: '2026-11-29T08:19:00.690432Z'
updated_at: '2026-11-29T08:19:00.690432Z'
---

# Star schema shape: customer_id-grain dim_customer, order-level aggregates on fact_orders, prefixes missing from geolocation added with null coordinates

**Status:** `proposed`  
**Decision ID:** `dec_cbcbc5f07013468fbccae742219faffc`  
**Revision:** `1`

## Summary

fact_orders carries item/payment aggregates and delivery fields; dim_customer is per customer_id with customer_unique_id; dim_geography gets 162 extra prefixes (null lat/lng) so FKs hold; review text not stored; categories without a translation keep the Portuguese name, missing categories are labelled unknown.

## Context

Phase 2 treatment log in reports/results/p2_treatment_log.csv.

## Rationale

Aggregating items and payments to order level before joining is what prevents revenue inflation (R2); the negative controls in p2_revenue_join_checks.csv inflate K1 by 4.5% (raw payments) and 0.4% (raw reviews).

## Alternatives considered

### Drop orders/customers with unmatched zip prefixes

_No description._

**Why not selected:** Blind drop, loses revenue

### Impute coordinates

_No description._

**Why not selected:** Invents data

## Consequences

- Geography coordinates are null for 162 prefixes

## Scope

- Components: —
- Paths: notebooks/02_cleaning.ipynb, docs/data_dictionary.md
- Tags: schema, phase2

## People

- Proposed by: agent:claude-code

---
_Generated from the YAML frontmatter. Edit frontmatter fields to change the record._
