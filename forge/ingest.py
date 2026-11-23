"""Phase 1: Structure-aware document ingestion (PDF, CSV, TXT, MD), hybrid BM25 + dense vector index, and corpus profiling."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from PyPDF2 import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from forge.schemas import CorpusProfile, DocumentChunk, SingleDocProfile

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
    "will", "shall", "must", "can", "may", "not", "but", "have", "has", "had",
    "into", "upon", "about", "which", "their", "there", "where", "when", "who",
    "what", "how", "why", "all", "any", "each", "other", "some", "such", "only",
    "own", "same", "so", "than", "too", "very", "also", "under", "over", "per",
    "policy", "document", "section", "page", "table", "Policy", "Section",
}


def tokenize(text: str) -> List[str]:
    """Tokenize preserving alphanumeric identifiers and part numbers like 'SP-4402' or 'ISO-9001'."""
    raw_tokens = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", text.lower())
    return [t for t in raw_tokens if len(t) > 1 and t not in STOPWORDS]


def compute_folder_hash(folder_path: Path, chunk_size: int = 600, overlap: int = 100) -> str:
    """Compute a deterministic hash over all supported files and chunking params in a folder."""
    hasher = hashlib.sha256()
    hasher.update(f"cs={chunk_size}:ov={overlap}".encode("utf-8"))
    if not folder_path.exists():
        return hasher.hexdigest()[:16]

    supported_exts = {".pdf", ".csv", ".txt", ".md"}
    files = sorted(
        [p for p in folder_path.iterdir() if p.is_file() and p.suffix.lower() in supported_exts],
        key=lambda x: x.name,
    )
    for file_path in files:
        hasher.update(file_path.name.encode("utf-8"))
        try:
            hasher.update(file_path.read_bytes())
        except Exception:
            continue
    return hasher.hexdigest()[:16]


def parse_pdf_file(file_path: Path) -> Tuple[str, List[str]]:
    """Extract text and detected headings from a PDF file. Fails soft with a warning if corrupt."""
    pages_text: List[str] = []
    headings: List[str] = []
    try:
        reader = PdfReader(str(file_path))
        for idx, page in enumerate(reader.pages):
            txt = page.extract_text() or ""
            if txt.strip():
                pages_text.append(txt)
                for line in txt.splitlines():
                    stripped = line.strip()
                    if (
                        3 < len(stripped) < 85
                        and (
                            re.match(r"^(?:Section|Article|Chapter|\d+\.)\s+[A-Z]", stripped)
                            or (stripped.isupper() and len(stripped.split()) <= 9)
                        )
                    ):
                        headings.append(stripped)
    except Exception as exc:
        print(f"[INGEST WARNING] Could not parse PDF {file_path.name} ({exc}); skipping corrupt content.")
        return "", []
    return "\n\n".join(pages_text), list(dict.fromkeys(headings))[:15]


def parse_text_or_md_file(file_path: Path) -> Tuple[str, List[str]]:
    """Extract text and headings from a TXT or MD file."""
    try:
        content = file_path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        print(f"[INGEST WARNING] Could not read {file_path.name}: {exc}")
        return "", []

    headings: List[str] = []
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            headings.append(stripped.lstrip("#").strip())
        elif re.match(r"^(?:Section|Article|\d+\.)\s+[A-Z]", stripped) and len(stripped) < 80:
            headings.append(stripped)
    return content, list(dict.fromkeys(headings))[:15]


def structure_aware_chunk_text(
    text: str,
    doc_name: str,
    doc_type: str,
    chunk_size: int = 600,
    overlap: int = 100,
) -> List[DocumentChunk]:
    """
    Split text on structural section headings first, then into bounded chunks with overlap.
    Preserves section heading provenance inside every chunk.
    """
    if not text.strip():
        return []

    heading_pattern = re.compile(
        r"(?m)^(?:#{1,4}\s+.+|(?:Section|Article|Chapter|\d+\.)\s+[A-Z][^\n]{2,80}|[A-Z][A-Z0-9\s\-/&]{4,70})$"
    )
    lines = text.splitlines()
    sections: List[Tuple[str, str]] = []
    current_heading = "Overview"
    current_buffer: List[str] = []

    for line in lines:
        stripped = line.strip()
        if heading_pattern.match(stripped) and len(stripped.split()) <= 12:
            if current_buffer:
                sec_text = "\n".join(current_buffer).strip()
                if sec_text:
                    sections.append((current_heading, sec_text))
                current_buffer = []
            current_heading = stripped.lstrip("#").strip()
        else:
            current_buffer.append(line)

    if current_buffer:
        sec_text = "\n".join(current_buffer).strip()
        if sec_text:
            sections.append((current_heading, sec_text))

    chunks: List[DocumentChunk] = []
    chunk_idx = 0
    step = max(80, chunk_size - overlap)

    for heading, sec_body in sections:
        full_sec = f"[{heading}]\n{sec_body}" if heading != "Overview" else sec_body
        if len(full_sec) <= chunk_size:
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{doc_name}#chunk_{chunk_idx}",
                    doc_name=doc_name,
                    doc_type=doc_type,  # type: ignore[arg-type]
                    section_heading=heading,
                    text=full_sec,
                    char_count=len(full_sec),
                )
            )
            chunk_idx += 1
        else:
            start = 0
            while start < len(sec_body):
                window = sec_body[start : start + chunk_size].strip()
                if not window:
                    break
                prefixed = f"[{heading}]\n{window}"
                chunks.append(
                    DocumentChunk(
                        chunk_id=f"{doc_name}#chunk_{chunk_idx}",
                        doc_name=doc_name,
                        doc_type=doc_type,  # type: ignore[arg-type]
                        section_heading=heading,
                        text=prefixed,
                        char_count=len(prefixed),
                    )
                )
                chunk_idx += 1
                if start + chunk_size >= len(sec_body):
                    break
                start += step

    return chunks


def chunk_csv_file(file_path: Path, group_rows: int = 3) -> Tuple[List[DocumentChunk], List[str], pd.DataFrame]:
    """
    Parse a CSV file both into structured row-to-text chunks for hybrid retrieval
    and keep the DataFrame ready for the `csv_lookup` tool.
    """
    try:
        df = pd.read_csv(file_path)
    except Exception as exc:
        print(f"[INGEST WARNING] Failed to read CSV {file_path.name}: {exc}")
        return [], [], pd.DataFrame()

    columns = [str(c) for c in df.columns]
    chunks: List[DocumentChunk] = []
    doc_name = file_path.name

    row_strings: List[Tuple[int, str]] = []
    for idx, row in df.iterrows():
        kv_pairs = [f"{col}: {row[col]}" for col in columns if pd.notna(row[col])]
        row_text = f"Table {doc_name} Row {int(idx) + 1} -> " + " | ".join(kv_pairs)
        row_strings.append((int(idx), row_text))

    # Index both individual row chunks (for exact part-number lookup) and small grouped chunks
    for c_idx, (r_idx, r_text) in enumerate(row_strings):
        chunks.append(
            DocumentChunk(
                chunk_id=f"{doc_name}#row_{r_idx}",
                doc_name=doc_name,
                doc_type="csv",
                section_heading=f"Catalogue Table ({', '.join(columns[:5])})",
                text=r_text,
                char_count=len(r_text),
                row_index=r_idx,
            )
        )

    return chunks, columns, df


def extract_top_topics(text: str, headings: List[str], csv_cols: List[str], top_n: int = 8) -> List[str]:
    """Deterministically extract salient domain topics from headings, CSV columns, and frequent bigrams/terms."""
    topics: List[str] = []
    for h in headings:
        cleaned = re.sub(r"^(?:Section|Article|Chapter|\d+[\.\)])\s*", "", h).strip()
        if 3 <= len(cleaned) <= 55 and cleaned not in topics:
            topics.append(cleaned)

    for col in csv_cols:
        col_clean = col.replace("_", " ").strip()
        if col_clean and col_clean not in topics:
            topics.append(col_clean)

    tokens = tokenize(text)
    counts = Counter(tokens)
    for word, _ in counts.most_common(25):
        if len(word) >= 4 and not word.isdigit():
            if all(word not in existing.lower() for existing in topics):
                topics.append(word)
        if len(topics) >= top_n:
            break
    return topics[:top_n]


class HybridRetriever:
    """
    Hybrid BM25 (Okapi BM25) + Vector (TF-IDF / character+word n-gram cosine similarity) retriever
    with entity/part-number overlap reranking.
    """

    def __init__(self, chunks: List[DocumentChunk]) -> None:
        self.chunks = chunks
        self.k1 = 1.5
        self.b = 0.75
        self.tokenized_corpus: List[List[str]] = [tokenize(c.text) for c in chunks]
        self.doc_freqs: Dict[str, int] = {}
        self.doc_lens: List[int] = [len(tokens) for tokens in self.tokenized_corpus]
        self.avgdl: float = sum(self.doc_lens) / max(1, len(self.doc_lens))
        self.idf: Dict[str, float] = {}

        for tokens in self.tokenized_corpus:
            for token in set(tokens):
                self.doc_freqs[token] = self.doc_freqs.get(token, 0) + 1

        n_docs = max(1, len(self.chunks))
        for token, freq in self.doc_freqs.items():
            self.idf[token] = math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))

        # Build dense vector space using combined word (1,2)-grams
        if self.chunks:
            self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
            try:
                self.tfidf_matrix = self.vectorizer.fit_transform([c.text for c in self.chunks])
            except ValueError:
                self.vectorizer = None
                self.tfidf_matrix = None
        else:
            self.vectorizer = None
            self.tfidf_matrix = None

    def _bm25_scores(self, query_tokens: List[str]) -> np.ndarray:
        scores = np.zeros(len(self.chunks), dtype=float)
        if not self.chunks or not query_tokens:
            return scores

        for idx, doc_tokens in enumerate(self.tokenized_corpus):
            if not doc_tokens:
                continue
            dl = self.doc_lens[idx]
            tf_counter = Counter(doc_tokens)
            score = 0.0
            for q_tok in query_tokens:
                if q_tok not in tf_counter:
                    continue
                tf = tf_counter[q_tok]
                idf_val = self.idf.get(q_tok, 0.0)
                num = tf * (self.k1 + 1.0)
                den = tf + self.k1 * (1.0 - self.b + self.b * (dl / max(1.0, self.avgdl)))
                score += idf_val * (num / den)
            scores[idx] = score

        max_s = float(np.max(scores)) if len(scores) > 0 else 0.0
        if max_s > 0:
            # Normalize to [0, 1] with saturation scaling so low-relevance queries don't artificially hit 1.0
            scores = scores / (max_s + 2.2)
        return scores

    def _vector_scores(self, query: str) -> np.ndarray:
        if not self.chunks or self.vectorizer is None or self.tfidf_matrix is None:
            return np.zeros(len(self.chunks), dtype=float)
        try:
            q_vec = self.vectorizer.transform([query])
            sims = cosine_similarity(q_vec, self.tfidf_matrix).flatten()
            return np.clip(sims, 0.0, 1.0)
        except Exception:
            return np.zeros(len(self.chunks), dtype=float)

    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        hybrid_alpha: float = 0.55,
        rerank: bool = True,
        enable_query_rewrite: bool = False,
    ) -> List[Tuple[DocumentChunk, float]]:
        """
        Retrieve top_k chunks using weighted hybrid scoring:
        `score = (1 - hybrid_alpha) * bm25_score + hybrid_alpha * vector_score`
        plus optional exact part-number/phrase reranking boost.
        """
        if not self.chunks:
            return []

        effective_query = query
        if enable_query_rewrite:
            # Expand part-number patterns and domain synonyms
            codes = re.findall(r"\b[A-Za-z]{2,4}[-_]?\d{2,6}\b", query)
            if codes:
                effective_query = query + " " + " ".join(codes * 2)

        q_tokens = tokenize(effective_query)
        bm25 = self._bm25_scores(q_tokens)
        vec = self._vector_scores(effective_query)

        combined = (1.0 - hybrid_alpha) * bm25 + hybrid_alpha * vec

        if rerank and q_tokens:
            for idx, chunk in enumerate(self.chunks):
                c_lower = chunk.text.lower()
                # Exact code / number match boost
                exact_matches = sum(1 for tok in set(q_tokens) if tok in c_lower)
                overlap_ratio = exact_matches / max(1, len(set(q_tokens)))
                combined[idx] = min(1.0, combined[idx] * 0.8 + overlap_ratio * 0.25)

        ranked_indices = np.argsort(combined)[::-1][:top_k]
        return [(self.chunks[int(i)], round(float(combined[int(i)]), 4)) for i in ranked_indices]


class IngestedCorpus:
    """Container holding the CorpusProfile, chunks, CSV tables, and HybridRetriever."""

    def __init__(
        self,
        profile: CorpusProfile,
        chunks: List[DocumentChunk],
        csv_tables: Dict[str, pd.DataFrame],
    ) -> None:
        self.profile = profile
        self.chunks = chunks
        self.csv_tables = csv_tables
        self.retriever = HybridRetriever(chunks)


def ingest_folder(
    folder_path: str | Path,
    chunk_size: int = 600,
    overlap: int = 100,
    cache_dir: Optional[str | Path] = ".forge_cache",
) -> IngestedCorpus:
    """
    Parse all supported documents (.pdf, .csv, .txt, .md) in `folder_path`,
    chunk with structure awareness, build the document profile, and cache the index by folder hash.
    """
    raw_path = Path(folder_path)
    if not raw_path.exists():
        alt_path = Path(__file__).resolve().parent.parent / raw_path
        if alt_path.exists():
            raw_path = alt_path
    path = raw_path.resolve()
    if not path.exists() or not path.is_dir():
        raise FileNotFoundError(f"Document folder does not exist: {path}")

    f_hash = compute_folder_hash(path, chunk_size=chunk_size, overlap=overlap)
    cache_file: Optional[Path] = None
    if cache_dir:
        c_dir = Path(cache_dir)
        c_dir.mkdir(parents=True, exist_ok=True)
        cache_file = c_dir / f"corpus_{f_hash}.json"

    supported_exts = {".pdf", ".csv", ".txt", ".md"}
    files = sorted(
        [p for p in path.iterdir() if p.is_file() and p.suffix.lower() in supported_exts],
        key=lambda x: x.name,
    )

    csv_tables: Dict[str, pd.DataFrame] = {}
    for file_path in files:
        if file_path.suffix.lower() == ".csv":
            try:
                csv_tables[file_path.name] = pd.read_csv(file_path)
            except Exception:
                pass

    if cache_file and cache_file.exists():
        try:
            cached_data = json.loads(cache_file.read_text(encoding="utf-8"))
            profile = CorpusProfile.model_validate(cached_data["profile"])
            chunks = [DocumentChunk.model_validate(c) for c in cached_data["chunks"]]
            return IngestedCorpus(profile=profile, chunks=chunks, csv_tables=csv_tables)
        except Exception:
            pass

    all_chunks: List[DocumentChunk] = []
    doc_profiles: List[SingleDocProfile] = []
    all_topics: List[str] = []

    for file_path in files:
        ext = file_path.suffix.lower().lstrip(".")
        doc_name = file_path.name

        if ext == "csv":
            doc_chunks, cols, df = chunk_csv_file(file_path)
            if not df.empty:
                csv_tables[doc_name] = df
            if not doc_chunks:
                continue
            raw_text = "\n".join(c.text for c in doc_chunks)
            headings = [f"CSV Columns: {', '.join(cols)}"]
            topics = extract_top_topics(raw_text, [], cols)
            summary = f"Tabular catalogue/dataset with {len(df)} rows and columns: {', '.join(cols)}."
            is_table = True
        elif ext == "pdf":
            raw_text, headings = parse_pdf_file(file_path)
            if not raw_text.strip():
                continue
            doc_chunks = structure_aware_chunk_text(
                raw_text, doc_name=doc_name, doc_type="pdf", chunk_size=chunk_size, overlap=overlap
            )
            topics = extract_top_topics(raw_text, headings, [])
            first_lines = " ".join(raw_text.strip().split()[:35])
            summary = f"PDF document covering {', '.join(topics[:4])}. Preview: {first_lines}..."
            is_table = False
            cols = []
        else:
            raw_text, headings = parse_text_or_md_file(file_path)
            if not raw_text.strip():
                continue
            doc_chunks = structure_aware_chunk_text(
                raw_text,
                doc_name=doc_name,
                doc_type="md" if ext == "md" else "txt",
                chunk_size=chunk_size,
                overlap=overlap,
            )
            topics = extract_top_topics(raw_text, headings, [])
            first_lines = " ".join(raw_text.strip().split()[:35])
            summary = f"Document covering {', '.join(topics[:4])}. Preview: {first_lines}..."
            is_table = "|" in raw_text and raw_text.count("|") > 12
            cols = []

        all_chunks.extend(doc_chunks)
        for t in topics:
            if t not in all_topics:
                all_topics.append(t)

        title = headings[0] if headings else doc_name.rsplit(".", 1)[0].replace("_", " ").title()
        doc_profiles.append(
            SingleDocProfile(
                doc_name=doc_name,
                doc_type=ext,  # type: ignore[arg-type]
                title=title,
                summary=summary,
                top_topics=topics,
                headings=headings,
                csv_columns=cols,
                chunk_count=len(doc_chunks),
                total_chars=sum(c.char_count for c in doc_chunks),
                is_table_heavy=is_table,
            )
        )

    total_chars = sum(d.total_chars for d in doc_profiles)
    total_docs = len(doc_profiles)
    table_count = sum(1 for d in doc_profiles if d.is_table_heavy)

    try:
        rel_f = path.relative_to(Path(__file__).resolve().parent.parent).as_posix()
    except Exception:
        rel_f = str(path)

    corpus_profile = CorpusProfile(
        folder_path=rel_f,
        folder_hash=f_hash,
        total_docs=total_docs,
        total_chunks=len(all_chunks),
        total_chars=total_chars,
        avg_doc_chars=round(total_chars / max(1, total_docs), 1),
        has_csv_tables=any(d.doc_type == "csv" for d in doc_profiles),
        table_heavy_ratio=round(table_count / max(1, total_docs), 2),
        all_topics=all_topics[:20],
        documents=doc_profiles,
    )

    if cache_file:
        try:
            cache_payload = {
                "profile": corpus_profile.model_dump(),
                "chunks": [c.model_dump() for c in all_chunks],
            }
            cache_file.write_text(json.dumps(cache_payload, indent=2), encoding="utf-8")
        except Exception:
            pass

    return IngestedCorpus(profile=corpus_profile, chunks=all_chunks, csv_tables=csv_tables)
