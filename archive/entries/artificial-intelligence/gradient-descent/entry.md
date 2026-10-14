---
title: "Gradient Descent from Scratch"
slug: "gradient-descent"
subject: "Machine Learning"
category: "artificial-intelligence"
tags:
  - python
  - optimization
  - numpy
type: "experiment"
status: "exploratory"
date: "2026-10-02"
summary: "A small implementation exploring iterative optimization of a quadratic loss with fixed and decaying learning rates."
featured: true
visibility: "public"
language: "Python"
source_kind: "self-study"
---

## Overview

An experiment exploring how the learning rate affects convergence of plain
gradient descent on a quadratic objective. The script records the loss at each
step so the trajectory can be plotted.

## Loss curve

The accompanying figure shows a typical loss trajectory for a well-chosen
learning rate.

![Loss curve](assets/loss-curve.svg)

## Notes

- A learning rate that is too large makes the loss oscillate or diverge.
- A learning rate that is too small converges but wastes iterations.
