---
title: "Quicksort in Python"
slug: "python-quick-sort"
subject: "Algorithms"
category: "computer-science"
tags:
  - python
  - sorting
  - recursion
type: "exercise"
status: "completed"
date: "2026-09-28"
summary: "A compact implementation of quicksort with a Lomuto partition scheme and basic timing checks."
featured: false
visibility: "public"
language: "Python"
source_kind: "self-study"
---

## Overview

A small, self-contained exercise to re-derive quicksort and to compare the
partition step across a few input shapes. The implementation uses the Lomuto
partition scheme and recurses on the smaller side first to keep the stack
shallow.

## Notes

- Average time complexity is `O(n log n)`; worst case is `O(n^2)` on already
  sorted input with a fixed pivot.
- Choosing the median-of-three pivot noticeably reduces the chance of hitting
  the worst case on common inputs.
