---
title: "Reproducible Python Environments"
slug: "python-virtual-environments"
subject: "Python"
category: "programming"
tags:
  - python
  - tooling
  - reproducibility
type: "tutorial"
status: "reference"
date: "2026-08-18"
summary: "A short, practical walkthrough of creating and using isolated Python environments with the standard library's venv module."
featured: false
visibility: "public"
language: "Python"
source_kind: "self-study"
---

## Overview

A quick reference for keeping Python projects isolated and reproducible using
only the standard library. The goal is a habit that takes seconds to start and
that never pollutes the system interpreter.

## Creating an environment

1. Create the environment once, next to the project.
2. Activate it before installing anything.
3. Record the dependencies you actually use.

The companion script `setup_venv.py` performs these steps and prints the
activation command for your platform, so a new checkout takes a few seconds to
bring up.

## Notes

- Prefer a small `requirements.txt` over installing packages ad hoc.
- Commit the dependency list, never the environment directory itself.
- Codex's folder capture excludes `.venv` and `venv` automatically, so captured
  projects never drag an environment along.
