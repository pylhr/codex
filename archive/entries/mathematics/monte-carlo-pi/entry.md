---
title: "Monte Carlo Estimation of Pi"
slug: "monte-carlo-pi"
subject: "Mathematics"
category: "mathematics"
tags:
  - python
  - probability
  - simulation
type: "experiment"
status: "completed"
date: "2026-09-03"
summary: "Estimate pi by sampling points in the unit square and counting how many fall inside the quarter circle."
featured: false
visibility: "public"
language: "Python"
source_kind: "self-study"
---

## Overview

A short experiment connecting probability to a numerical estimate of pi. The
estimate converges at roughly `O(1/sqrt(n))`, which the printed error shows
clearly.

## Notes

- Increasing the sample count reduces the standard error slowly, which is a
  useful reminder of why Monte Carlo methods can be expensive.
