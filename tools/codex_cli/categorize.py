"""Lightweight, deterministic categorization rules.

No AI API is used. Suggestions are keyword based and always overridable by the
user at capture time.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import schema

# Ordered rules: the first matching keyword wins. Keep this list readable.
SUBJECT_KEYWORD_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("AI Agents", ("ai_agent", "ai-agent", "agents", "agentic", "autogen", "crewai")),
    ("RAG", ("rag", "retrieval", "vector_store", "vectorstore", "faiss", "embeddings", "pinecone", "chroma")),
    ("LLMs", ("llm", "gpt", "langchain", "llamaindex", "prompt", "openai", "tokenizer", "huggingface", "transformers")),
    ("Deep Learning", ("deep_learning", "deep-learning", "pytorch", "torch", "tensorflow", "keras", "neural", "cnn", "rnn", "lstm", "gan", "autoencoder")),
    ("Machine Learning", ("machine_learning", "machine-learning", "sklearn", "scikit", "random_forest", "xgboost", "regression", "classifier", "clustering", "kmeans")),
    ("Algorithms", ("algorithm", "algorithms", "sorting", "quicksort", "mergesort", "sort", "dijkstra", "bfs", "dfs", "dynamic_programming", "graph", "greedy", "recursion")),
    ("Data Structures", ("data_structure", "linked_list", "linkedlist", "binary_tree", "bst", "heap", "trie", "stack", "queue", "hashtable", "hash_map")),
    ("Numerical Methods", ("numerical", "newton", "euler", "runge", "interpolation", "integration", "root_finding", "finite_difference")),
    ("Scientific Computing", ("numpy", "scipy", "sympy", "simulation", "monte_carlo", "ode", "pde", "linear_algebra_solver", "pandas", "matplotlib", "plotly")),
    ("Data Visualization", ("visualization", "visualisation", "plot", "chart", "seaborn", "dashboard")),
    ("Data Science", ("data_science", "data-science", "eda", "exploratory_data", "dataset", "csv_analysis")),
    ("Mathematics", ("mathematics", "math", "calculus", "linear_algebra", "probability", "statistics", "stats", "number_theory", "combinatorics", "topology")),
    ("Computer Science", ("computer_science", "compiler", "operating_system", "networking", "database", "sql", "concurrency", "automata")),
    ("Python", ("python", "pytest", "decorator", "generator", "asyncio", "typing")),
)

TYPE_KEYWORD_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tutorial", ("tutorial", "guide", "howto", "how_to", "walkthrough", "lesson")),
    ("exercise", ("exercise", "exercises", "problem", "problems", "challenge", "leetcode", "homework", "practice")),
    ("study-note", ("note", "notes", "summary", "cheatsheet", "cheat_sheet", "reference")),
    ("research-prototype", ("prototype", "research", "paper", "replication", "reproduce")),
    ("experiment", ("experiment", "experiments", "test_run", "playground", "scratch")),
    ("project", ("project", "mini_project", "miniproject", "app", "application")),
)


_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokens(source: Path, extra: list[str] | None = None) -> list[str]:
    """Split the last three parts of the path (and captured file names) into lowercase word tokens.

    Only the nearest folders count, so a parent like ``D:\\Learning\\practice`` does not
    influence every capture underneath it.
    """
    parts = [p.lower() for p in source.parts[-3:]]
    if extra:
        parts.extend(x.lower() for x in extra)
    return _TOKEN_RE.findall(" ".join(parts))


def _token_matches(token: str, word: str) -> bool:
    # exact word, plural ("decorators"), or version suffix ("tensorflow2")
    return token == word or re.fullmatch(re.escape(word) + r"(?:s|es|\d+)", token) is not None


def _keyword_in(tokens: list[str], keyword: str) -> bool:
    """Whole-word match. Multi-word keywords ("linked_list") must appear adjacent."""
    words = _TOKEN_RE.findall(keyword.lower())
    if not words:
        return False
    size = len(words)
    for index in range(len(tokens) - size + 1):
        window = tokens[index : index + size]
        if all(w == t for w, t in zip(words[:-1], window[:-1])) and _token_matches(window[-1], words[-1]):
            return True
    return False


def _first_match(rules, source: Path, extra: list[str] | None) -> tuple[str, str] | None:
    tokens = _tokens(source, extra)
    for label, keywords in rules:
        for keyword in keywords:
            if _keyword_in(tokens, keyword):
                return label, keyword
    return None


def explain_subject(source: Path, default: str = "Experiments", extra_names: list[str] | None = None) -> tuple[str, str]:
    """Return (subject, reason) so the user can see *why* a subject was chosen."""
    match = _first_match(SUBJECT_KEYWORD_RULES, source, extra_names)
    if match:
        return match[0], f'guessed from the word "{match[1]}" in the path or file names'
    return default, "default subject (no keyword matched)"


def explain_type(source: Path, extra_names: list[str] | None = None) -> tuple[str, str]:
    match = _first_match(TYPE_KEYWORD_RULES, source, extra_names)
    if match:
        return match[0], f'guessed from the word "{match[1]}"'
    if source.is_dir():
        return "experiment", "default for folders"
    if source.suffix.lower() == ".ipynb":
        return "experiment", "default for notebooks"
    if source.suffix.lower() in {".md", ".txt", ".rst"}:
        return "study-note", "default for text files"
    return "implementation", "default for code files"


def suggest_subject(source: Path, default: str = "Experiments", extra_names: list[str] | None = None) -> str:
    return explain_subject(source, default, extra_names)[0]


def suggest_type(source: Path, extra_names: list[str] | None = None) -> str:
    return explain_type(source, extra_names)[0]


def suggest_category(subject: str) -> str:
    return schema.category_for_subject(subject)
