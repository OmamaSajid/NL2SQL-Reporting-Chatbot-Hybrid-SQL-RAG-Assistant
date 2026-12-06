from __future__ import annotations

import logging
import os
import re
import time
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

# ---------------------------------------------------------------------------
# Optional heavy imports — degrade gracefully if missing
# ---------------------------------------------------------------------------
try:
    import pdfplumber  # preferred: layout-aware extraction
    _PDFPLUMBER_AVAILABLE = True
except ImportError:
    _PDFPLUMBER_AVAILABLE = False

try:
    from pypdf import PdfReader  # fallback
    _PYPDF_AVAILABLE = True
except ImportError:
    _PYPDF_AVAILABLE = False


_DOCX_AVAILABLE = False  # placeholder

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s — %(message)s")
    )
    logger.addHandler(_handler)

# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".pdf"})

@dataclass
class DocumentMetadata:
    """Structured metadata attached to every loaded document."""
    file_name: str
    file_path: str
    file_extension: str
    file_size_bytes: int
    page_count: int
    char_count: int
    word_count: int
    load_time_seconds: float
    loader_used: str                        # "pdfplumber" | "pypdf" | "docx"
    extraction_warnings: List[str] = field(default_factory=list)


@dataclass
class LoadedDocument:
    """
    A single document emitted by the loader.
    """
    pages: List[dict] # {text: str, page_number: int, tables: list}
    metadata: DocumentMetadata

    @property
    def is_empty(self) -> bool:
        return len(self.pages) == 0

    def __repr__(self) -> str:
        return (
            f"<LoadedDocument file={self.metadata.file_name!r} "
            f"pages={self.metadata.page_count} chars={self.metadata.char_count}>"
        )


@dataclass
class LoaderStats:
    """Aggregate statistics returned alongside the document list."""
    total_files_found: int = 0
    files_loaded: int = 0
    files_skipped_unsupported: int = 0
    files_skipped_empty: int = 0
    files_failed: int = 0
    total_pages: int = 0
    total_chars: int = 0
    elapsed_seconds: float = 0.0

    def log_summary(self) -> None:
        logger.info(
            "=== DocumentLoader Summary ===\n"
            "  Files found       : %d\n"
            "  Loaded            : %d\n"
            "  Skipped (type)    : %d\n"
            "  Skipped (empty)   : %d\n"
            "  Failed            : %d\n"
            "  Total pages       : %d\n"
            "  Total characters  : %d\n"
            "  Elapsed           : %.2fs",
            self.total_files_found,
            self.files_loaded,
            self.files_skipped_unsupported,
            self.files_skipped_empty,
            self.files_failed,
            self.total_pages,
            self.total_chars,
            self.elapsed_seconds,
        )


# ---------------------------------------------------------------------------
# Text-cleaning helpers
# ---------------------------------------------------------------------------

def _normalize_unicode(text: str) -> str:
    """Normalize unicode to NFC form — fixes ligatures and composed chars."""
    return unicodedata.normalize("NFC", text)

def _remove_control_characters(text: str) -> str:
    """Strip non-printable control characters (except newline / tab)."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)

def _collapse_whitespace(text: str) -> str:
    """
    Collapse runs of spaces/tabs to a single space.
    Preserve paragraph breaks (2+ newlines → exactly two newlines).
    """
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = "\n".join(line.rstrip() for line in text.splitlines())
    return text.strip()

def _clean_text(raw: str) -> str:
    """Full cleaning pipeline applied to every extracted page / document."""
    text = _normalize_unicode(raw)
    text = _remove_control_characters(text)
    text = _collapse_whitespace(text)
    return text

def _strip_repeating_headers_footers(pages: list[dict]) -> list[dict]:
    if len(pages) < 3:
        return pages
        
    def get_template(line: str) -> str:
        # Strip digits to normalize dynamic page numbers
        return re.sub(r'\d+', '', line).strip()
        
    template_streaks = defaultdict(int)
    max_streaks = defaultdict(int)
    
    for page in pages:
        lines = page["text"].split("\n")
        templates_on_page = set()
        for line in lines:
            line = line.strip()
            if len(line) < 80 and len(line) > 5:
                template = get_template(line)
                if template:
                    templates_on_page.add(template)
                    
        # Update consecutive streaks
        for t in list(template_streaks.keys()):
            if t not in templates_on_page:
                if template_streaks[t] > max_streaks[t]:
                    max_streaks[t] = template_streaks[t]
                template_streaks[t] = 0
                
        for t in templates_on_page:
            template_streaks[t] += 1
            
    for t, streak in template_streaks.items():
        if streak > max_streaks[t]:
            max_streaks[t] = streak
            
    repeating_templates = {t for t, streak in max_streaks.items() if streak >= 3}
    
    # Strip matched templates
    for page in pages:
        lines = page["text"].split("\n")
        new_lines = []
        for line in lines:
            if len(line.strip()) < 80 and get_template(line) in repeating_templates:
                continue
            new_lines.append(line)
        page["text"] = "\n".join(new_lines)
        
    return pages

# ---------------------------------------------------------------------------
# PDF extraction
# ---------------------------------------------------------------------------

def _extract_pdf_pdfplumber(path: Path) -> tuple[list[dict], int, list[str]]:
    warnings: list[str] = []
    pages: list[dict] = []
    page_count = 0

    with pdfplumber.open(str(path)) as pdf:
        page_count = len(pdf.pages)
        for i, page in enumerate(pdf.pages, start=1):
            try:
                raw_text = page.extract_text() or ""
                tables = page.extract_tables() or []
                
                if not raw_text.strip():
                    warnings.append(f"Page {i}: Empty text extracted (scanned/image page?)")
                    continue
                    
                cleaned_text = _clean_text(raw_text)
                pages.append({
                    "text": cleaned_text,
                    "page_number": i,
                    "tables": tables
                })
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"Page {i}: extraction error — {exc}")

    pages = _strip_repeating_headers_footers(pages)
    return pages, page_count, warnings


def _extract_pdf_pypdf(path: Path) -> tuple[list[dict], int, list[str]]:
    warnings: list[str] = []
    pages: list[dict] = []

    reader = PdfReader(str(path))
    page_count = len(reader.pages)

    for i, page in enumerate(reader.pages, start=1):
        try:
            raw = page.extract_text() or ""
            if not raw.strip():
                warnings.append(f"Page {i}: Empty text extracted (scanned/image page?)")
                continue
                
            cleaned_text = _clean_text(raw)
            pages.append({
                "text": cleaned_text,
                "page_number": i,
                "tables": [] # pypdf doesn't support tables
            })
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Page {i}: fallback extraction error — {exc}")

    pages = _strip_repeating_headers_footers(pages)
    return pages, page_count, warnings


def _load_pdf(path: Path) -> tuple[list[dict], int, str, list[str]]:
    if not _PDFPLUMBER_AVAILABLE and not _PYPDF_AVAILABLE:
        raise RuntimeError(
            "No PDF library found. Install pdfplumber or pypdf:\n"
            "  pip install pdfplumber pypdf"
        )

    if _PDFPLUMBER_AVAILABLE:
        try:
            pages_list, pages_cnt, warnings = _extract_pdf_pdfplumber(path)
            if not pages_list and _PYPDF_AVAILABLE:
                logger.debug(
                    "%s: pdfplumber returned empty text; trying pypdf fallback",
                    path.name,
                )
                pages_list, pages_cnt, warnings = _extract_pdf_pypdf(path)
                return pages_list, pages_cnt, "pypdf (fallback)", warnings
            return pages_list, pages_cnt, "pdfplumber", warnings
        except Exception as exc:  # noqa: BLE001
            if _PYPDF_AVAILABLE:
                logger.warning(
                    "%s: pdfplumber failed (%s); retrying with pypdf", path.name, exc
                )
                pages_list, pages_cnt, warnings = _extract_pdf_pypdf(path)
                return pages_list, pages_cnt, "pypdf (fallback)", warnings
            raise

    pages_list, pages_cnt, warnings = _extract_pdf_pypdf(path)
    return pages_list, pages_cnt, "pypdf", warnings

# ---------------------------------------------------------------------------
# DOCX extraction (stub)
# ---------------------------------------------------------------------------

def _load_docx(path: Path) -> tuple[list[dict], int, str, list[str]]:
    raise NotImplementedError("DOCX support stub")

# ---------------------------------------------------------------------------
# Core loader
# ---------------------------------------------------------------------------

class DocumentLoader:
    def __init__(
        self,
        documents_dir: Optional[str | Path] = None,
        min_char_threshold: int = 50,
    ) -> None:
        if documents_dir is None:
            documents_dir = Path(__file__).resolve().parent.parent / "documents"

        self.documents_dir = Path(documents_dir).resolve()
        self.min_char_threshold = min_char_threshold

        if not self.documents_dir.exists():
            raise FileNotFoundError(
                f"Documents directory not found: {self.documents_dir}"
            )
        if not self.documents_dir.is_dir():
            raise NotADirectoryError(
                f"Expected a directory, got: {self.documents_dir}"
            )

        logger.info("DocumentLoader initialised — directory: %s", self.documents_dir)

    def load_all(self) -> tuple[list[LoadedDocument], LoaderStats]:
        pipeline_start = time.perf_counter()
        stats = LoaderStats()
        documents: list[LoadedDocument] = []

        all_files = sorted(self.documents_dir.rglob("*"))
        candidate_files = [f for f in all_files if f.is_file()]
        stats.total_files_found = len(candidate_files)

        logger.info(
            "Found %d file(s) in %s", stats.total_files_found, self.documents_dir
        )

        for file_path in candidate_files:
            ext = file_path.suffix.lower()

            if ext not in SUPPORTED_EXTENSIONS:
                logger.debug("Skipping unsupported file: %s", file_path.name)
                stats.files_skipped_unsupported += 1
                continue

            doc = self._load_single(file_path)
            if doc is None:
                stats.files_failed += 1
                continue

            if doc.is_empty or doc.metadata.char_count < self.min_char_threshold:
                logger.warning(
                    "Skipping near-empty document: %s (%d chars)",
                    file_path.name,
                    doc.metadata.char_count,
                )
                stats.files_skipped_empty += 1
                continue

            documents.append(doc)
            stats.files_loaded += 1
            stats.total_pages += doc.metadata.page_count
            stats.total_chars += doc.metadata.char_count

            logger.info(
                "Loaded %-45s  pages=%d  chars=%d  loader=%s",
                file_path.name,
                doc.metadata.page_count,
                doc.metadata.char_count,
                doc.metadata.loader_used,
            )

        stats.elapsed_seconds = time.perf_counter() - pipeline_start
        stats.log_summary()

        return documents, stats

    def load_file(self, file_path: str | Path) -> Optional[LoadedDocument]:
        path = Path(file_path).resolve()
        if not path.is_file():
            logger.error("File not found: %s", path)
            return None

        ext = path.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            logger.error(
                "Unsupported extension '%s' for file: %s", ext, path.name
            )
            return None

        return self._load_single(path)

    def _load_single(self, path: Path) -> Optional[LoadedDocument]:
        t0 = time.perf_counter()
        ext = path.suffix.lower()
        warnings: list[str] = []

        try:
            file_size = path.stat().st_size

            if ext == ".pdf":
                pages_list, page_count, loader_used, warnings = _load_pdf(path)
            elif ext == ".docx":
                pages_list, page_count, loader_used, warnings = _load_docx(path)
            else:
                logger.error("No extractor for extension '%s': %s", ext, path.name)
                return None

        except Exception as exc:  # noqa: BLE001
            logger.error(
                "Failed to load %s — %s: %s",
                path.name,
                type(exc).__name__,
                exc,
                exc_info=True,
            )
            return None

        elapsed = time.perf_counter() - t0

        if warnings:
            for w in warnings:
                logger.warning("%s — %s", path.name, w)
                
        char_count = sum(len(p["text"]) for p in pages_list)
        word_count = sum(len(p["text"].split()) for p in pages_list)

        metadata = DocumentMetadata(
            file_name=path.name,
            file_path=str(path),
            file_extension=ext,
            file_size_bytes=file_size,
            page_count=page_count,
            char_count=char_count,
            word_count=word_count,
            load_time_seconds=round(elapsed, 4),
            loader_used=loader_used,
            extraction_warnings=warnings,
        )

        return LoadedDocument(pages=pages_list, metadata=metadata)

def load_documents(
    documents_dir: Optional[str | Path] = None,
    min_char_threshold: int = 50,
) -> tuple[list[LoadedDocument], LoaderStats]:
    loader = DocumentLoader(
        documents_dir=documents_dir,
        min_char_threshold=min_char_threshold,
    )
    return loader.load_all()

if __name__ == "__main__":
    import sys
    docs_dir = sys.argv[1] if len(sys.argv) > 1 else None
    loaded_docs, loader_stats = load_documents(docs_dir)

    print(f"\nDocuments loaded: {len(loaded_docs)}")
    for d in loaded_docs:
        print(
            f"  {d.metadata.file_name:<50} "
            f"pages={d.metadata.page_count:<4} "
            f"words={d.metadata.word_count:<6} "
            f"loader={d.metadata.loader_used}"
        )