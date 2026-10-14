---
title: "Scaled Dot-Product Attention from First Principles"
slug: "attention-mechanism"
subject: "Deep Learning"
category: "artificial-intelligence"
tags:
  - python
  - attention
  - transformers
  - linear-algebra
type: "research-prototype"
status: "exploratory"
date: "2026-09-27"
summary: "A dependency-free prototype of scaled dot-product attention that makes the softmax weighting and value mixing explicit."
featured: true
visibility: "public"
language: "Python"
source_kind: "paper-replication"
source_url: "https://arxiv.org/abs/1706.03762"
---

## Overview

A minimal, readable implementation of scaled dot-product attention written in
plain Python. It exists to make every step of the operation visible: scoring,
scaling, masking, softmax normalisation and the final weighted sum of values.

## Attention weights

Replicating the operation on a small hand-written example produces a weight
matrix that can be inspected directly. Each row sums to one, and the strongest
weights show which keys a given query attends to.

![Attention weight matrix](assets/attention-weights.svg)

## Notes

- The `1 / sqrt(d_k)` scale keeps the dot products from growing with dimension
  and keeps the softmax out of its saturated region.
- Masking sets disallowed positions to negative infinity *before* the softmax so
  they receive zero weight.
- The implementation deliberately avoids NumPy so the arithmetic stays in view;
  a vectorised version is noted in the script header for comparison.
