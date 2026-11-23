"""Tool 1: csv_lookup — Exact row/column filtering and lookup over ingested CSV tables."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional
import pandas as pd


def run_csv_lookup(
    query: str,
    docs_folder: str | Path,
    column: Optional[str] = None,
    table_name: Optional[str] = None,
    max_rows: int = 5,
) -> str:
    """
    Search CSV files in `docs_folder` for rows matching `query` (e.g. a part number, item name, or category).
    If `column` is specified, prioritize matching that column.
    """
    folder = Path(docs_folder)
    if not folder.exists():
        alt = Path(__file__).resolve().parent.parent.parent / folder
        if alt.exists():
            folder = alt
    if not folder.exists():
        return f"csv_lookup error: folder {docs_folder} not found."

    csv_files = sorted(folder.glob("*.csv"))
    if not csv_files:
        return "csv_lookup: No CSV files exist in this agent's document folder."

    if table_name:
        filtered = [f for f in csv_files if f.name.lower() == table_name.lower()]
        if filtered:
            csv_files = filtered

    q_terms = [t.strip().lower() for t in query.replace(",", " ").split() if len(t.strip()) >= 2]
    results = []

    for csv_file in csv_files:
        try:
            df = pd.read_csv(csv_file)
        except Exception as exc:
            continue

        if column and column in df.columns:
            mask = df[column].astype(str).str.lower().str.contains(query.lower(), na=False, regex=False)
            matched_df = df[mask]
        else:
            # Score every row by how many query terms appear across its columns
            row_scores = []
            for idx, row in df.iterrows():
                row_str = " ".join(str(v).lower() for v in row.values if pd.notna(v))
                if query.lower() in row_str:
                    score = 100
                else:
                    score = sum(1 for term in q_terms if term in row_str)
                row_scores.append((score, idx))
            row_scores.sort(reverse=True)
            top_indices = [idx for score, idx in row_scores if score > 0][:max_rows]
            matched_df = df.loc[top_indices] if top_indices else pd.DataFrame()

        for _, row in matched_df.head(max_rows).iterrows():
            kv = " | ".join(f"{col}: {row[col]}" for col in df.columns if pd.notna(row[col]))
            results.append(f"[{csv_file.name}] {kv}")

    if not results:
        return f"csv_lookup: No matching rows found for query '{query}'."
    return "\n".join(results[:max_rows])
