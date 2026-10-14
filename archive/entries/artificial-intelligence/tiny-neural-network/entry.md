---
title: "A Tiny Neural Network"
slug: "tiny-neural-network"
subject: "Deep Learning"
category: "artificial-intelligence"
tags:
  - python
  - neural-network
  - backpropagation
type: "implementation"
status: "in-progress"
date: "2026-10-05"
summary: "A minimal fully connected network trained with hand-written forward and backward passes to understand backpropagation."
featured: true
visibility: "public"
language: "Python"
source_kind: "self-study"
---

## Overview

A minimal two-layer network implemented with plain Python lists. The goal is
clarity rather than speed: every step of the forward and backward pass is
written out explicitly.

## Notes

- The activation derivative is written as a standalone function to keep the
  backward pass readable.
- Numerical stability (softmax/log-sum-exp, gradient clipping) is intentionally
  left out so the mechanics stay visible.
