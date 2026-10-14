"""Lightweight, deterministic categorization rules.

No AI API is used. Suggestions are keyword based and always overridable by the
user at capture time.
"""

from __future__ import annotations

from pathlib import Path

from . import schema

# Ordered rules: the first matching keyword wins. Keep this list readable.
SUBJECT_KEYWORD_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("AI Agents", ("ai_agent", "ai-agent", "agents", "agentic", "autogen", "crewai")),
    ("RAG", ("rag", "retrieval", "vector_store", "vectorstore", "faiss", "embeddings", "pinecone", "chroma")),
    ("LLMs", ("llm", "gpt", "langchain", "llamaindex", "prompt", "openai", "tokenizer", "huggingface", "transformers")),
    ("Deep Learning", ("deep_learning", "deep-learning", "pytorch", "torch", "tensorflow", "keras", "neural", "cnn", "rnn", "lstm", "gan", "autoencoder")),
    ("Machine Learning", ("machine_learning", "machine-learning", "sklearn", "scikit", "random_forest", "xgboost", "regression", "classifier", "clustering", "kmeans")),
    ("Algorithms", ("algorithm", "algorithms", "sorting", "quicksort", "mergesort", "dijkstra", "bfs", "dfs", "dynamic_programming", "graph", "greedy", "recursion")),
    ("Data Structures", ("data_structure", "linked_list", "linkedlist", "binary_tree", "bst", "heap", "trie", "stack", "queue", "hashtable", "hash_map")),
    ("Numerical Methods", ("numerical", "newton", "euler", "runge", "interpolation", "integration", "root_finding", "finite_difference")),
    ("Scientific Computing", ("numpy", "scipy", "sympy", "simulation", "monte_carlo", "ode", "pde", "linear_algebra_solver", "pandas", "matplotlib", "plotly")),
    ("Data Visualization", ("visualization", "visualisation", "plot", "chart", "seaborn", "dashboard")),
    ("Data Science", ("data_science", "data-science", "eda", "exploratory_data", "dataset", "csv_analysis")),
    ("Mathematics", ("mathematics", "math", "calculus", "linear_algebra", "probability", "statistics", "number_theory", "combinatorics", "topology")),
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


def _haystack(source: Path, extra: list[str] | None = None) -> str:
    parts = [p.lower() for p in source.parts]
    if extra:
        parts.extend(x.lower() for x in extra)
    return " ".join(parts)


def suggest_subject(source: Path, default: str = "Experiments", extra_names: list[str] | None = None) -> str:
    haystack = _haystack(source, extra_names)
    for subject, keywords in SUBJECT_KEYWORD_RULES:
        for keyword in keywords:
            if keyword in haystack:
                return subject
    return default


def suggest_type(source: Path, extra_names: list[str] | None = None) -> str:
    haystack = _haystack(source, extra_names)
    for entry_type, keywords in TYPE_KEYWORD_RULES:
        for keyword in keywords:
            if keyword in haystack:
                return entry_type
    if source.is_dir():
        return "experiment"
    if source.suffix.lower() == ".ipynb":
        return "experiment"
    if source.suffix.lower() in {".md", ".txt", ".rst"}:
        return "study-note"
    return "implementation"


def suggest_category(subject: str) -> str:
    return schema.category_for_subject(subject)
