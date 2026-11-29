---
schema_version: '1.3'
id: dec_4fdf4dec30a24fd8a8cd993da128b4bb
revision: 1
title: DAX measures use TREATAS for seller and category grain; replica compared in the reconciliation
  table
status: proposed
summary: Filters on dim_seller and dim_product reach fact_order_items only, so seller and category measures
  push order ids onto fact_orders or fact_reviews with TREATAS instead of enabling bidirectional filters.
  BLANK-vs-zero tests are explicit. scripts/dax_replica.py evaluates each measure over powerbi/data and
  joins the reconciliation table.
context: DAX treats BLANK() as equal to 0 and FALSE, which would leak delivery-less orders into K9-K11.
rationale: Single-direction filters keep results predictable and avoid ambiguity; TREATAS counts each
  order once per seller.
alternatives:
- name: Bidirectional relationship from items to orders
  description: ''
  rejected_reason: Ambiguous paths and double counting risk
consequences:
- 'Reconciliation table now has SQL and DAX columns: 82 of 82 match'
scope:
  repository: null
  components: []
  paths:
  - powerbi/dax_measures.dax
  - scripts/dax_replica.py
  tags:
  - dax
  - phase5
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
created_at: '2026-11-29T08:34:20.254790Z'
updated_at: '2026-11-29T08:34:20.254790Z'
---

# DAX measures use TREATAS for seller and category grain; replica compared in the reconciliation table

**Status:** `proposed`  
**Decision ID:** `dec_4fdf4dec30a24fd8a8cd993da128b4bb`  
**Revision:** `1`

## Summary

Filters on dim_seller and dim_product reach fact_order_items only, so seller and category measures push order ids onto fact_orders or fact_reviews with TREATAS instead of enabling bidirectional filters. BLANK-vs-zero tests are explicit. scripts/dax_replica.py evaluates each measure over powerbi/data and joins the reconciliation table.

## Context

DAX treats BLANK() as equal to 0 and FALSE, which would leak delivery-less orders into K9-K11.

## Rationale

Single-direction filters keep results predictable and avoid ambiguity; TREATAS counts each order once per seller.

## Alternatives considered

### Bidirectional relationship from items to orders

_No description._

**Why not selected:** Ambiguous paths and double counting risk

## Consequences

- Reconciliation table now has SQL and DAX columns: 82 of 82 match

## Scope

- Components: —
- Paths: powerbi/dax_measures.dax, scripts/dax_replica.py
- Tags: dax, phase5

## People

- Proposed by: agent:claude-code

---
_Generated from the YAML frontmatter. Edit frontmatter fields to change the record._
