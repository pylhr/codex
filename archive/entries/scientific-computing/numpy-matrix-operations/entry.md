---
title: "Matrix Operations with NumPy"
slug: "numpy-matrix-operations"
subject: "Scientific Computing"
category: "scientific-computing"
tags:
  - python
  - numpy
  - linear-algebra
type: "study-note"
status: "reference"
date: "2026-09-19"
summary: "Working notes on reshaping, broadcasting and solving linear systems with NumPy arrays."
featured: false
visibility: "public"
language: "Python"
source_kind: "self-study"
---

## Overview

Reference notes collected while practising array manipulation in NumPy:
reshaping, broadcasting rules, and solving a small linear system.

## Broadcasting rules

Two shapes are compatible for broadcasting when, comparing dimensions from the
right, each pair is equal or one of them is `1`.

## Notes

- Prefer `@` or `np.matmul` for matrix products over elementwise `*`.
- `np.linalg.solve` is preferable to computing an explicit inverse.
