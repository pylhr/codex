---
title: "Python Decorators Playground"
slug: "python-decorators"
subject: "Python"
category: "programming"
tags:
  - python
  - decorators
  - functools
type: "study-note"
status: "reference"
date: "2026-08-24"
summary: "Small examples of function decorators, including timing and retry decorators using functools.wraps."
featured: false
visibility: "public"
language: "Python"
source_kind: "self-study"
---

## Overview

A reference notebook of decorator patterns collected while reading about
higher-order functions and `functools`.

## Notes

- Always use `functools.wraps` to preserve the wrapped function's metadata.
- Decorators with arguments need one extra layer of nesting.
- `functools.lru_cache` is just a decorator that keeps a dictionary of results.
