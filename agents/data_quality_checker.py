# # """
# # agents/data_quality_checker.py

# # Post-execution data quality scanner.

# # This module never touches the database and never calls an LLM. It runs
# # in pure Python over the rows that execute_sql() already fetched, and
# # flags real-world data anomalies that commonly exist in production
# # university databases:

# #   1. MISSING_VALUE      -> NULL, empty string, or whitespace-only value
# #   2. PLACEHOLDER_VALUE   -> sentinel/garbage values like "N/A", "null",
# #                             "-", "unknown", or pure-zero strings like
# #                             "000" in a column where zero is not a
# #                             legitimate/expected value
# #   3. TYPE_MISMATCH       -> a column where the majority of values are
# #                             numeric, but a specific row's value cannot
# #                             be parsed as a number (e.g. a stray string
# #                             dropped into a CGPA/fee/marks column)

# # Design notes:
# #   - Column "expected type" is INFERRED from the actual returned values,
# #     not looked up from the DB schema. This avoids the alias/JOIN
# #     ambiguity problem (result columns are often aliased — student_name,
# #     department_name — and can't always be mapped back to a single
# #     source table cleanly). It also means the checker works identically
# #     regardless of which tables/views were joined to produce the row.
# #   - Every public function is wrapped so a bug here can NEVER break the
# #     main /query response. On any internal failure we log and return an
# #     empty, well-formed report.
# # """

# # from __future__ import annotations

# # import logging
# # import re
# # from collections import defaultdict

# # log = logging.getLogger("data_quality_checker")
# # if not log.handlers:
# #     h = logging.StreamHandler()
# #     h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
# #     log.addHandler(h)
# # log.setLevel(logging.INFO)


# # # ============================================================
# # # CONFIG / CONSTANTS
# # # ============================================================

# # # Minimum fraction of non-null values in a column that must be
# # # numeric-parseable before we treat the whole column as "expected numeric"
# # # and start flagging non-numeric values in it as TYPE_MISMATCH.
# # NUMERIC_MAJORITY_THRESHOLD = 0.5  # Lowered from 0.7 to catch more anomalies

# # # If a column has fewer than this many non-null values, we still check
# # # for type mismatches more aggressively.
# # MIN_VALUES_FOR_TYPE_CHECK = 3

# # # Text values (case-insensitive, trimmed) that are universally treated
# # # as placeholder/garbage rather than real data, regardless of column.
# # PLACEHOLDER_TEXT_VALUES = {
# #     "n/a", "na", "n.a", "n.a.",
# #     "null", "none", "nil",
# #     "-", "--", "---",
# #     "unknown", "unk",
# #     "tbd", "n/a.", "?", "??",
# #     "xxx", "xx", "x",
# #     "invalid", "abc", "textvalue", "text",
# # }

# # # Column-name WORD fragments where an all-zero value ("0", "00", "000", ...)
# # # is a LEGITIMATE value and should NOT be flagged as a placeholder.
# # # e.g. enrolled_count=0, seats=0, balance=0.00, credit_hours=0 (rare but
# # # possible for audit courses) are all real, meaningful zeros.
# # #
# # # Matched as whole words against the column name split on non-alphanumeric
# # # characters (so "enrolled_count" -> {"enrolled", "count"}), NOT as raw
# # # substrings. This avoids false positives like "country" matching "count".
# # ZERO_IS_VALID_HINTS = {
# #     "count", "counts", "balance", "amount", "fee", "fees", "paid",
# #     "credit", "credits", "seat", "seats", "capacity", "max", "total",
# #     "score", "scores", "marks", "gpa", "cgpa", "percentage", "pct",
# #     "qty", "quantity", "id",
# # }

# # # Column names that strongly suggest numeric data - used for aggressive type checking
# # NUMERIC_HINT_COLUMNS = {
# #     'gpa', 'cgpa', 'marks', 'amount', 'fee', 'percent', 'percentage',
# #     'score', 'grade', 'attendance', 'balance', 'scholarship',
# #     'attendance_percent', 'fee_balance', 'scholarship_percent',
# #     'cgpa', 'sgpa', 'gpa', 'total_marks', 'obtained_marks',
# # }

# # _ZERO_ONLY_RE = re.compile(r"^0+$")
# # _WHITESPACE_RE = re.compile(r"^\s*$")
# # _WORD_SPLIT_RE = re.compile(r"[^a-z0-9]+")


# # # ============================================================
# # # HELPERS
# # # ============================================================

# # def _is_missing(value) -> bool:
# #     """True if value is NULL, empty string, or whitespace-only."""
# #     if value is None:
# #         return True
# #     if isinstance(value, str) and _WHITESPACE_RE.match(value):
# #         return True
# #     return False


# # def _is_placeholder_text(value_str: str) -> bool:
# #     """True if a (non-missing) string value is a known sentinel/garbage token."""
# #     return value_str.strip().lower() in PLACEHOLDER_TEXT_VALUES


# # def _is_zero_placeholder(value_str: str, column_name: str) -> bool:
# #     """
# #     True if value is a pure-zero string (e.g. "000", "00") AND the column
# #     name doesn't suggest zero is a legitimate value for it.

# #     Column name is split into whole words (on underscores/non-alphanumerics)
# #     before matching against ZERO_IS_VALID_HINTS, so "country" does NOT
# #     match "count", but "enrolled_count" correctly does.
# #     """
# #     stripped = value_str.strip()
# #     if not _ZERO_ONLY_RE.match(stripped):
# #         return False
# #     # Only flag zero-strings that have "extra" padding character(s),
# #     # i.e. "000" or "00" — a clean single "0" is far more likely to be
# #     # a genuine numeric zero than a placeholder, so we leave it alone.
# #     if len(stripped) < 2:
# #         return False
# #     col_words = set(_WORD_SPLIT_RE.split(column_name.lower()))
# #     if col_words & ZERO_IS_VALID_HINTS:
# #         return False
# #     return True


# # def _is_numeric(value) -> bool:
# #     """True if value can be interpreted as a number (int/float/numeric string)."""
# #     if isinstance(value, (int, float)) and not isinstance(value, bool):
# #         return True
# #     if isinstance(value, str):
# #         candidate = value.strip().replace(",", "")
# #         if candidate == "":
# #             return False
# #         try:
# #             float(candidate)
# #             return True
# #         except ValueError:
# #             return False
# #     return False


# # def _stringify(value) -> str:
# #     """Safe string conversion for display in the issues list."""
# #     if value is None:
# #         return ""
# #     return str(value)


# # def _column_looks_numeric(col_name: str) -> bool:
# #     """Check if column name suggests it should contain numeric data."""
# #     col_lower = col_name.lower()
# #     return any(hint in col_lower for hint in NUMERIC_HINT_COLUMNS)


# # # ============================================================
# # # CORE CHECK
# # # ============================================================

# # def check_data_quality(rows: list, columns: list = None) -> dict:
# #     """
# #     Scan a result set for missing values, placeholder/garbage values,
# #     and type mismatches.

# #     Args:
# #         rows: list of dict rows, as returned by execute_sql()["rows"]
# #         columns: optional explicit column order. If not provided, columns
# #                  are inferred from the keys of the first row.

# #     Returns:
# #         {
# #             "total_issues": int,
# #             "issues": [
# #                 {
# #                     "row_index": int,      # 0-based index into `rows`
# #                     "column": str,
# #                     "issue_type": "missing_value" | "placeholder_value" | "type_mismatch",
# #                     "value": str,           # original value, stringified
# #                     "detail": str           # short human-readable explanation
# #                 },
# #                 ...
# #             ],
# #             "by_column": { "<column_name>": <issue_count>, ... }
# #         }

# #     This function never raises. On any internal error it logs and
# #     returns an empty, well-formed report so the caller can safely do
# #     `data["data_quality"] = check_data_quality(...)` unconditionally.
# #     """
# #     empty_report = {"total_issues": 0, "issues": [], "by_column": {}}

# #     try:
# #         if not rows:
# #             return empty_report

# #         # ------------------------------------------------------
# #         # Determine column list
# #         # ------------------------------------------------------
# #         if not columns:
# #             columns = list(rows[0].keys())
# #         else:
# #             # Defensive: only keep columns that actually exist in the rows,
# #             # preserving caller-provided order.
# #             available = set(rows[0].keys()) if rows else set()
# #             columns = [c for c in columns if c in available] or list(rows[0].keys())

# #         issues = []
# #         by_column = defaultdict(int)

# #         # ------------------------------------------------------
# #         # PASS 1 — per column, determine "expected numeric" status
# #         # by looking at ALL non-missing values in that column first.
# #         # ------------------------------------------------------
# #         numeric_expected = {}
# #         column_value_counts = {}

# #         for col in columns:
# #             non_missing_values = [
# #                 row.get(col) for row in rows
# #                 if not _is_missing(row.get(col))
# #             ]
            
# #             column_value_counts[col] = len(non_missing_values)

# #             if not non_missing_values:
# #                 numeric_expected[col] = False
# #                 continue

# #             numeric_count = sum(1 for v in non_missing_values if _is_numeric(v))
# #             ratio = numeric_count / len(non_missing_values) if len(non_missing_values) > 0 else 0
            
# #             # If column has very few rows, be more aggressive about type checking
# #             if len(non_missing_values) < MIN_VALUES_FOR_TYPE_CHECK:
# #                 # With few rows, even 1 non-numeric should be flagged
# #                 numeric_expected[col] = numeric_count > 0 and ratio >= 0.3
# #             else:
# #                 numeric_expected[col] = ratio >= NUMERIC_MAJORITY_THRESHOLD
            
# #             # Additional check: if column name suggests numeric, be more aggressive
# #             if _column_looks_numeric(col):
# #                 # If column name suggests numeric, and there's at least one non-numeric value
# #                 if numeric_count > 0 and numeric_count < len(non_missing_values):
# #                     numeric_expected[col] = True

# #         # ------------------------------------------------------
# #         # PASS 2 — walk every row/column and flag issues
# #         # ------------------------------------------------------
# #         for row_index, row in enumerate(rows):
# #             for col in columns:
# #                 value = row.get(col)

# #                 # --- 1. Missing value ---
# #                 if _is_missing(value):
# #                     issues.append({
# #                         "row_index": row_index,
# #                         "column": col,
# #                         "issue_type": "missing_value",
# #                         "value": "",
# #                         "detail": f"Missing value in '{col}'",
# #                     })
# #                     by_column[col] += 1
# #                     continue  # don't double-flag a missing cell

# #                 value_str = _stringify(value)

# #                 # --- 2. Placeholder / garbage value (text sentinels) ---
# #                 if isinstance(value, str) and _is_placeholder_text(value_str):
# #                     issues.append({
# #                         "row_index": row_index,
# #                         "column": col,
# #                         "issue_type": "placeholder_value",
# #                         "value": value_str,
# #                         "detail": f"Placeholder value '{value_str}' in '{col}'",
# #                     })
# #                     by_column[col] += 1
# #                     continue

# #                 # --- 3. Placeholder / garbage value (pure-zero strings) ---
# #                 if isinstance(value, str) and _is_zero_placeholder(value_str, col):
# #                     issues.append({
# #                         "row_index": row_index,
# #                         "column": col,
# #                         "issue_type": "placeholder_value",
# #                         "value": value_str,
# #                         "detail": f"Suspicious all-zero value '{value_str}' in '{col}'",
# #                     })
# #                     by_column[col] += 1
# #                     continue

# #                 # --- 4. Type mismatch (column expected numeric, value isn't) ---
# #                 if numeric_expected.get(col) and not _is_numeric(value):
# #                     issues.append({
# #                         "row_index": row_index,
# #                         "column": col,
# #                         "issue_type": "type_mismatch",
# #                         "value": value_str,
# #                         "detail": (
# #                             f"Expected a numeric value in '{col}' but found '{value_str}'"
# #                         ),
# #                     })
# #                     by_column[col] += 1
# #                     continue

# #                 # --- 5. Additional check: Column with numeric-sounding name but non-numeric value ---
# #                 # This catches columns like "attendance_percent" with value "ABC"
# #                 if not numeric_expected.get(col) and not _is_missing(value):
# #                     if _column_looks_numeric(col):
# #                         # Check if value looks like it should be numeric but isn't
# #                         if isinstance(value, str) and not _is_numeric(value):
# #                             # Check if it's a common placeholder (already caught)
# #                             if not _is_placeholder_text(value_str) and not _is_zero_placeholder(value_str, col):
# #                                 issues.append({
# #                                     "row_index": row_index,
# #                                     "column": col,
# #                                     "issue_type": "type_mismatch",
# #                                     "value": value_str,
# #                                     "detail": (
# #                                         f"Column '{col}' appears to contain numeric data, but value '{value_str}' is not numeric"
# #                                     ),
# #                                 })
# #                                 by_column[col] += 1
# #                                 continue

# #         return {
# #             "total_issues": len(issues),
# #             "issues": issues,
# #             "by_column": dict(by_column),
# #         }

# #     except Exception as e:
# #         log.error(f"check_data_quality failed: {e}")
# #         return empty_report


# # # ============================================================
# # # QUICK MANUAL TEST
# # # ============================================================

# # if __name__ == "__main__":
# #     sample_rows = [
# #         {"roll_no": "BSCS-01", "student_name": "Ali Hassan", "cgpa": 3.42, "country": "Pakistan"},
# #         {"roll_no": "BSCS-02", "student_name": "Sara Khan", "cgpa": "N/A", "country": "Pakistan"},
# #         {"roll_no": "BSCS-03", "student_name": None, "cgpa": 2.91, "country": "000"},
# #         {"roll_no": "BSCS-04", "student_name": "Bilal Ahmed", "cgpa": 3.10, "country": ""},
# #         {"roll_no": "BSCS-05", "student_name": "Hina Raza", "cgpa": 3.75, "country": "Pakistan"},
# #     ]

# #     report = check_data_quality(sample_rows)
# #     import json
# #     print(json.dumps(report, indent=2))
# """
# agents/data_quality_checker.py

# COMPREHENSIVE Data Quality Scanner - Enterprise Grade

# Detects ALL types of data anomalies:
#   1. MISSING_VALUE         - NULL, empty, whitespace-only
#   2. PLACEHOLDER_VALUE     - N/A, unknown, -, 000, etc.
#   3. TYPE_MISMATCH         - Non-numeric in numeric columns
#   4. SUSPICIOUS_VALUE      - Negative, out-of-range, invalid IDs
#   5. PATTERN_ANOMALY       - Invalid email, phone, URL formats
#   6. STATISTICAL_OUTLIER   - Z-score > 3 (far from mean)
#   7. DUPLICATE_VALUE       - Repeated value in unique column
#   8. LENGTH_ANOMALY        - Too short or too long values
#   9. FORMAT_ANOMALY        - Wrong date format, invalid codes
#   10. CARDINALITY_ANOMALY  - Too many unique values in categorical column
# """

# from __future__ import annotations

# import logging
# import re
# from collections import defaultdict, Counter
# from datetime import datetime
# import math

# log = logging.getLogger("data_quality_checker")
# if not log.handlers:
#     h = logging.StreamHandler()
#     h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
#     log.addHandler(h)
# log.setLevel(logging.INFO)


# # ============================================================
# # CONFIG / CONSTANTS
# # ============================================================

# # ─── TYPE DETECTION ────────────────────────────────────────────
# NUMERIC_MAJORITY_THRESHOLD = 0.4
# MIN_VALUES_FOR_TYPE_CHECK = 2

# # ─── PLACEHOLDER VALUES ────────────────────────────────────────
# PLACEHOLDER_TEXT_VALUES = {
#     "n/a", "na", "n.a", "n.a.", "null", "none", "nil", "nill",
#     "-", "--", "---", "____", "…", "...", "??", "?",
#     "unknown", "unk", "not set", "notspecified", "not specified",
#     "tbd", "to be determined", "n/a.", "n/a",
#     "xxx", "xx", "x", "zzz", "zz",
#     "invalid", "abc", "textvalue", "text", "undefined",
#     "absent", "pending", "not available", "naa",
#     "0", "00", "000", "0000", "00000",
#     "999", "9999", "99999", "999999",
# }

# # ─── NUMERIC HINT COLUMNS ──────────────────────────────────────
# NUMERIC_HINT_COLUMNS = {
#     'gpa', 'cgpa', 'sgpa', 'marks', 'score', 'grade', 'amount',
#     'fee', 'fees', 'percent', 'percentage', 'attendance',
#     'balance', 'scholarship', 'credit', 'credits', 'total',
#     'count', 'qty', 'quantity', 'price', 'cost', 'salary',
#     'attendance_percent', 'fee_balance', 'scholarship_percent',
#     'total_marks', 'obtained_marks', 'cgpa', 'sgpa',
#     'age', 'year', 'semester', 'session', 'batch',
# }

# # ─── NEGATIVE VALUE DETECTION ──────────────────────────────────
# NEGATIVE_NOT_ALLOWED_HINTS = {
#     'fee', 'balance', 'amount', 'price', 'cost', 'salary',
#     'marks', 'score', 'gpa', 'cgpa', 'percentage', 'percent',
#     'attendance', 'scholarship', 'credit', 'paid', 'total',
#     'budget', 'fund', 'donation', 'payment', 'invoice',
# }

# # ─── REASONABLE VALUE RANGES ───────────────────────────────────
# REASONABLE_RANGES = {
#     'gpa': (0, 4.0),
#     'cgpa': (0, 4.0),
#     'sgpa': (0, 4.0),
#     'marks': (0, 100),
#     'score': (0, 100),
#     'percentage': (0, 100),
#     'percent': (0, 100),
#     'attendance': (0, 100),
#     'attendance_percent': (0, 100),
#     'fee_balance': (-100000, 1000000),
#     'scholarship': (0, 500000),
#     'scholarship_percent': (0, 100),
#     'amount': (-1000000, 10000000),
#     'age': (0, 120),
#     'semester': (1, 16),
#     'year': (1900, 2100),
#     'credit': (0, 30),
#     'credits': (0, 30),
#     'budget': (0, 10000000),
# }

# # ─── PATTERN VALIDATION ────────────────────────────────────────
# # Email pattern
# EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')

# # Phone pattern (Pakistan + international)
# PHONE_PATTERN = re.compile(r'^(\+?92|0)?[3-9][0-9]{9}$|^\+?[0-9]{7,15}$')

# # Roll number pattern
# ROLL_NO_PATTERN = re.compile(r'^[A-Za-z0-9\-_/]+$')

# # Date patterns
# DATE_PATTERNS = [
#     re.compile(r'^\d{4}-\d{2}-\d{2}$'),  # YYYY-MM-DD
#     re.compile(r'^\d{2}/\d{2}/\d{4}$'),  # DD/MM/YYYY
#     re.compile(r'^\d{2}-\d{2}-\d{4}$'),  # DD-MM-YYYY
#     re.compile(r'^\d{4}/\d{2}/\d{2}$'),  # YYYY/MM/DD
# ]

# # ─── UNIQUE COLUMN PATTERNS ────────────────────────────────────
# UNIQUE_COLUMN_HINTS = {
#     'id', 'roll_no', 'reg_no', 'email', 'phone', 'cnic',
#     'student_id', 'course_id', 'department_id', 'program_id',
#     'invoice_id', 'payment_id', 'enrollment_id', 'attendance_id',
# }

# # ─── CARDINALITY THRESHOLDS ────────────────────────────────────
# MAX_UNIQUE_RATIO_FOR_CATEGORICAL = 0.5  # If >50% unique values, might be anomaly

# # ─── HELPERS ────────────────────────────────────────────────────
# _ZERO_ONLY_RE = re.compile(r"^0+$")
# _WHITESPACE_RE = re.compile(r"^\s*$")
# _WORD_SPLIT_RE = re.compile(r"[^a-z0-9]+")


# # ============================================================
# # HELPERS
# # ============================================================

# def _is_missing(value) -> bool:
#     if value is None:
#         return True
#     if isinstance(value, str) and _WHITESPACE_RE.match(value):
#         return True
#     return False


# def _is_placeholder_text(value_str: str) -> bool:
#     return value_str.strip().lower() in PLACEHOLDER_TEXT_VALUES


# def _is_zero_placeholder(value_str: str, column_name: str) -> bool:
#     stripped = value_str.strip()
#     if not _ZERO_ONLY_RE.match(stripped):
#         return False
#     if len(stripped) < 2:
#         return False
#     col_words = set(_WORD_SPLIT_RE.split(column_name.lower()))
#     if col_words & {"count", "amount", "fee", "balance", "total", "id"}:
#         return False
#     return True


# def _is_numeric(value) -> bool:
#     if isinstance(value, (int, float)) and not isinstance(value, bool):
#         return True
#     if isinstance(value, str):
#         candidate = value.strip().replace(",", "")
#         if candidate == "":
#             return False
#         try:
#             float(candidate)
#             return True
#         except ValueError:
#             return False
#     return False


# def _stringify(value) -> str:
#     if value is None:
#         return ""
#     return str(value)


# def _column_looks_numeric(col_name: str) -> bool:
#     col_lower = col_name.lower()
#     return any(hint in col_lower for hint in NUMERIC_HINT_COLUMNS)


# def _is_suspicious_negative(value, column_name: str) -> bool:
#     if not _is_numeric(value):
#         return False
#     try:
#         num_val = float(value)
#         if num_val >= 0:
#             return False
#         col_lower = column_name.lower()
#         if any(hint in col_lower for hint in NEGATIVE_NOT_ALLOWED_HINTS):
#             return True
#         return False
#     except (ValueError, TypeError):
#         return False


# def _is_suspicious_out_of_range(value, column_name: str) -> bool:
#     if not _is_numeric(value):
#         return False
#     try:
#         num_val = float(value)
#         col_lower = column_name.lower()
        
#         # Check against reasonable ranges
#         for hint, (min_val, max_val) in REASONABLE_RANGES.items():
#             if hint in col_lower:
#                 if num_val < min_val or num_val > max_val:
#                     return True
        
#         # Generic check for extremely large values
#         if abs(num_val) > 1e9:
#             return True
        
#         return False
#     except (ValueError, TypeError):
#         return False


# def _is_suspicious_invalid_id(value, column_name: str) -> bool:
#     col_lower = column_name.lower()
#     if not any(hint in col_lower for hint in ['id', 'roll_no', 'reg_no']):
#         return False
    
#     value_str = str(value).strip()
    
#     # Check invalid patterns
#     invalid_patterns = {'999999', '99999', '9999', '999', '000000', '00000', '0000'}
#     if value_str in invalid_patterns:
#         return True
    
#     # All same digits
#     if value_str.isdigit() and len(value_str) >= 4:
#         if len(set(value_str)) == 1:
#             return True
    
#     return False


# def _check_email_pattern(value) -> bool:
#     if not isinstance(value, str):
#         return False
#     return bool(EMAIL_PATTERN.match(value.strip()))


# def _check_phone_pattern(value) -> bool:
#     if not isinstance(value, str):
#         return False
#     return bool(PHONE_PATTERN.match(value.strip()))


# def _is_date_like(value) -> bool:
#     if not isinstance(value, str):
#         return False
#     for pattern in DATE_PATTERNS:
#         if pattern.match(value.strip()):
#             return True
#     return False


# def _is_statistical_outlier(values: list, threshold: float = 3.0) -> list:
#     """Return indices of values that are statistical outliers (Z-score > threshold)."""
#     if len(values) < 3:
#         return []
    
#     numeric_values = []
#     for i, v in enumerate(values):
#         if _is_numeric(v):
#             try:
#                 numeric_values.append((i, float(v)))
#             except (ValueError, TypeError):
#                 continue
    
#     if len(numeric_values) < 3:
#         return []
    
#     nums = [v for _, v in numeric_values]
#     mean = sum(nums) / len(nums)
#     if len(nums) > 1:
#         variance = sum((x - mean) ** 2 for x in nums) / len(nums)
#         std_dev = math.sqrt(variance) if variance > 0 else 0
#     else:
#         std_dev = 0
    
#     if std_dev == 0:
#         return []
    
#     outliers = []
#     for idx, val in numeric_values:
#         z_score = abs((val - mean) / std_dev)
#         if z_score > threshold:
#             outliers.append(idx)
    
#     return outliers


# def _detect_duplicates(values: list) -> dict:
#     """Detect duplicate values and their frequencies."""
#     counter = Counter(values)
#     duplicates = {k: v for k, v in counter.items() if v > 1 and k is not None and k != ""}
#     return duplicates


# def _check_cardinality(unique_count: int, total_count: int, col_name: str) -> bool:
#     """Check if cardinality is suspiciously high."""
#     if total_count == 0:
#         return False
#     ratio = unique_count / total_count
    
#     # Columns that naturally have high cardinality
#     high_cardinality_columns = {'id', 'roll_no', 'reg_no', 'email', 'phone'}
#     col_lower = col_name.lower()
#     if any(hint in col_lower for hint in high_cardinality_columns):
#         return False
    
#     # If > 50% unique and column isn't an ID field
#     return ratio > MAX_UNIQUE_RATIO_FOR_CATEGORICAL


# def _check_length_anomaly(value, col_name: str) -> tuple:
#     """Check if value length is suspicious."""
#     if not isinstance(value, str):
#         return None, None
    
#     length = len(value.strip())
#     col_lower = col_name.lower()
    
#     # ID fields should have reasonable length
#     if any(hint in col_lower for hint in ['id', 'roll_no', 'reg_no']):
#         if length < 2 or length > 30:
#             return True, f"Length {length} is unusual for an ID field"
    
#     # Names should be reasonable
#     if any(hint in col_lower for hint in ['name', 'first_name', 'last_name']):
#         if length < 1 or length > 100:
#             return True, f"Name length {length} is unusual"
    
#     # Email should be reasonable
#     if 'email' in col_lower:
#         if length < 5 or length > 100:
#             return True, f"Email length {length} is unusual"
    
#     # Phone numbers
#     if 'phone' in col_lower:
#         if length < 7 or length > 20:
#             return True, f"Phone length {length} is unusual"
    
#     return False, None


# # ============================================================
# # CORE CHECK
# # ============================================================

# def check_data_quality(rows: list, columns: list = None) -> dict:
#     """
#     Comprehensive data quality scanner.
    
#     Detects:
#     - Missing values
#     - Placeholder values
#     - Type mismatches
#     - Suspicious values (negative, out-of-range, invalid IDs)
#     - Pattern anomalies (invalid email, phone)
#     - Statistical outliers
#     - Duplicate values
#     - Length anomalies
#     - Cardinality anomalies
#     """
#     empty_report = {"total_issues": 0, "issues": [], "by_column": {}}

#     try:
#         if not rows:
#             return empty_report

#         if not columns:
#             columns = list(rows[0].keys())
#         else:
#             available = set(rows[0].keys()) if rows else set()
#             columns = [c for c in columns if c in available] or list(rows[0].keys())

#         issues = []
#         by_column = defaultdict(int)
#         column_values = {col: [] for col in columns}

#         # ─── PASS 1: Collect all values ──────────────────────────
#         for row in rows:
#             for col in columns:
#                 column_values[col].append(row.get(col))

#         # ─── PASS 2: Determine numeric columns ────────────────────
#         numeric_expected = {}
#         for col in columns:
#             non_missing = [v for v in column_values[col] if not _is_missing(v)]
#             if not non_missing:
#                 numeric_expected[col] = False
#                 continue
            
#             numeric_count = sum(1 for v in non_missing if _is_numeric(v))
#             ratio = numeric_count / len(non_missing)
            
#             if len(non_missing) < MIN_VALUES_FOR_TYPE_CHECK:
#                 numeric_expected[col] = numeric_count > 0 and ratio >= 0.3
#             else:
#                 numeric_expected[col] = ratio >= NUMERIC_MAJORITY_THRESHOLD
            
#             if _column_looks_numeric(col):
#                 if numeric_count > 0 and numeric_count < len(non_missing):
#                     numeric_expected[col] = True

#         # ─── PASS 3: Check each cell ──────────────────────────────
#         for row_index, row in enumerate(rows):
#             for col in columns:
#                 value = row.get(col)
                
#                 # ── 1. Missing Value ──
#                 if _is_missing(value):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "missing_value",
#                         "value": "",
#                         "detail": f"Missing value in '{col}'",
#                     })
#                     by_column[col] += 1
#                     continue

#                 value_str = _stringify(value)

#                 # ── 2. Placeholder Value ──
#                 if isinstance(value, str) and _is_placeholder_text(value_str):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "placeholder_value",
#                         "value": value_str,
#                         "detail": f"Placeholder value '{value_str}' in '{col}'",
#                     })
#                     by_column[col] += 1
#                     continue

#                 # ── 3. Zero Placeholder ──
#                 if isinstance(value, str) and _is_zero_placeholder(value_str, col):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "placeholder_value",
#                         "value": value_str,
#                         "detail": f"Suspicious all-zero value '{value_str}' in '{col}'",
#                     })
#                     by_column[col] += 1
#                     continue

#                 # ── 4. Type Mismatch ──
#                 if numeric_expected.get(col) and not _is_numeric(value):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "type_mismatch",
#                         "value": value_str,
#                         "detail": f"Expected numeric in '{col}' but found '{value_str}'",
#                     })
#                     by_column[col] += 1
#                     continue

#                 # ── 5. Numeric-Hint Type Check ──
#                 if not numeric_expected.get(col) and not _is_missing(value):
#                     if _column_looks_numeric(col):
#                         if isinstance(value, str) and not _is_numeric(value):
#                             if not _is_placeholder_text(value_str):
#                                 issues.append({
#                                     "row_index": row_index,
#                                     "column": col,
#                                     "issue_type": "type_mismatch",
#                                     "value": value_str,
#                                     "detail": f"Column '{col}' appears numeric but value '{value_str}' is not",
#                                 })
#                                 by_column[col] += 1
#                                 continue

#                 # ── 6. Suspicious Negative ──
#                 if _is_suspicious_negative(value, col):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "suspicious_value",
#                         "value": value_str,
#                         "detail": f"Negative value '{value_str}' in '{col}'",
#                     })
#                     by_column[col] += 1
#                     continue

#                 # ── 7. Out of Range ──
#                 if _is_suspicious_out_of_range(value, col):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "suspicious_value",
#                         "value": value_str,
#                         "detail": f"Out-of-range value '{value_str}' in '{col}'",
#                     })
#                     by_column[col] += 1
#                     continue

#                 # ── 8. Invalid ID ──
#                 if _is_suspicious_invalid_id(value, col):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "suspicious_value",
#                         "value": value_str,
#                         "detail": f"Invalid ID value '{value_str}' in '{col}'",
#                     })
#                     by_column[col] += 1
#                     continue

#                 # ── 9. Email Pattern ──
#                 if 'email' in col.lower() and isinstance(value, str):
#                     if not _check_email_pattern(value):
#                         issues.append({
#                             "row_index": row_index,
#                             "column": col,
#                             "issue_type": "pattern_anomaly",
#                             "value": value_str,
#                             "detail": f"Invalid email format '{value_str}'",
#                         })
#                         by_column[col] += 1
#                         continue

#                 # ── 10. Phone Pattern ──
#                 if 'phone' in col.lower() and isinstance(value, str):
#                     if not _check_phone_pattern(value):
#                         issues.append({
#                             "row_index": row_index,
#                             "column": col,
#                             "issue_type": "pattern_anomaly",
#                             "value": value_str,
#                             "detail": f"Invalid phone format '{value_str}'",
#                         })
#                         by_column[col] += 1
#                         continue

#                 # ── 11. Length Anomaly ──
#                 if isinstance(value, str):
#                     is_anomaly, detail = _check_length_anomaly(value, col)
#                     if is_anomaly:
#                         issues.append({
#                             "row_index": row_index,
#                             "column": col,
#                             "issue_type": "length_anomaly",
#                             "value": value_str,
#                             "detail": detail or f"Unusual length in '{col}'",
#                         })
#                         by_column[col] += 1
#                         continue

#                 # ── 12. Date Format ──
#                 if 'date' in col.lower() or 'at' in col.lower() or 'on' in col.lower():
#                     if isinstance(value, str) and len(value) > 0:
#                         if not _is_date_like(value):
#                             issues.append({
#                                 "row_index": row_index,
#                                 "column": col,
#                                 "issue_type": "format_anomaly",
#                                 "value": value_str,
#                                 "detail": f"Invalid date format '{value_str}'",
#                             })
#                             by_column[col] += 1
#                             continue

#         # ─── PASS 4: Column-level anomalies ─────────────────────

#         # ── 13. Statistical Outliers ──
#         for col in columns:
#             values = column_values[col]
#             outlier_indices = _is_statistical_outlier(values)
#             for idx in outlier_indices:
#                 if idx < len(rows):
#                     value_str = _stringify(rows[idx].get(col))
#                     issues.append({
#                         "row_index": idx,
#                         "column": col,
#                         "issue_type": "statistical_outlier",
#                         "value": value_str,
#                         "detail": f"Statistical outlier in '{col}'",
#                     })
#                     by_column[col] += 1

#         # ── 14. Duplicate Detection ──
#         for col in columns:
#             if any(hint in col.lower() for hint in UNIQUE_COLUMN_HINTS):
#                 values = column_values[col]
#                 duplicates = _detect_duplicates(values)
#                 if duplicates:
#                     for dup_val, count in duplicates.items():
#                         # Find first occurrence of duplicate
#                         for idx, v in enumerate(values):
#                             if v == dup_val:
#                                 issues.append({
#                                     "row_index": idx,
#                                     "column": col,
#                                     "issue_type": "duplicate_value",
#                                     "value": _stringify(dup_val),
#                                     "detail": f"Duplicate value '{dup_val}' appears {count} times in '{col}'",
#                                 })
#                                 by_column[col] += 1
#                                 break

#         # ── 15. Cardinality Anomaly ──
#         for col in columns:
#             values = [v for v in column_values[col] if not _is_missing(v)]
#             if values:
#                 unique_count = len(set(values))
#                 if _check_cardinality(unique_count, len(values), col):
#                     issues.append({
#                         "row_index": 0,
#                         "column": col,
#                         "issue_type": "cardinality_anomaly",
#                         "value": f"{unique_count}/{len(values)}",
#                         "detail": f"Too many unique values ({unique_count}) in '{col}'",
#                     })
#                     by_column[col] += 1

#         return {
#             "total_issues": len(issues),
#             "issues": issues,
#             "by_column": dict(by_column),
#         }

#     except Exception as e:
#         log.error(f"check_data_quality failed: {e}")
#         import traceback
#         log.error(traceback.format_exc())
#         return empty_report


# # ============================================================
# # QUICK MANUAL TEST
# # ============================================================

# if __name__ == "__main__":
#     sample_rows = [
#         {"roll_no": "BSCS-01", "student_name": "Ali Hassan", "cgpa": 3.42, "email": "ali@uni.edu", "phone": "03001234567"},
#         {"roll_no": "BSCS-02", "student_name": "Sara Khan", "cgpa": "N/A", "email": "invalid-email", "phone": "123"},
#         {"roll_no": "BSCS-03", "student_name": None, "cgpa": 2.91, "email": "test@", "phone": "999999"},
#         {"roll_no": "BSCS-04", "student_name": "Bilal Ahmed", "cgpa": -1.5, "email": "bilal@gmail.com", "phone": "0300"},
#         {"roll_no": "999999", "student_name": "Invalid Student", "cgpa": 5.5, "email": "invalid", "phone": "1234567890"},
#         {"roll_no": "BSCS-01", "student_name": "Ali Hassan", "cgpa": 3.42, "email": "ali@uni.edu", "phone": "03001234567"},  # Duplicate
#     ]

#     report = check_data_quality(sample_rows)
#     import json
#     print(json.dumps(report, indent=2))
# """
# agents/data_quality_checker.py

# COMPREHENSIVE Data Quality Scanner – Enterprise Grade

# Detects 15 types of data anomalies and explains them in plain English.
# """

# from __future__ import annotations

# import logging
# import re
# import math
# from collections import defaultdict, Counter

# log = logging.getLogger("data_quality_checker")
# if not log.handlers:
#     h = logging.StreamHandler()
#     h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
#     log.addHandler(h)
# log.setLevel(logging.INFO)

# # ============================================================
# # CONFIG / CONSTANTS
# # ============================================================

# NUMERIC_MAJORITY_THRESHOLD = 0.4
# MIN_VALUES_FOR_TYPE_CHECK = 2

# PLACEHOLDER_TEXT_VALUES = {
#     "n/a", "na", "n.a", "n.a.", "null", "none", "nil", "nill",
#     "-", "--", "---", "____", "…", "...", "??", "?",
#     "unknown", "unk", "not set", "notspecified", "not specified",
#     "tbd", "to be determined", "n/a.", "n/a",
#     "xxx", "xx", "x", "zzz", "zz",
#     "invalid", "abc", "textvalue", "text", "undefined",
#     "absent", "pending", "not available", "naa",
#     "0", "00", "000", "0000", "00000",
#     "999", "9999", "99999", "999999",
# }

# NUMERIC_HINT_COLUMNS = {
#     'gpa', 'cgpa', 'sgpa', 'marks', 'score', 'grade', 'amount',
#     'fee', 'fees', 'percent', 'percentage', 'attendance',
#     'balance', 'scholarship', 'credit', 'credits', 'total',
#     'count', 'qty', 'quantity', 'price', 'cost', 'salary',
#     'attendance_percent', 'fee_balance', 'scholarship_percent',
#     'total_marks', 'obtained_marks', 'cgpa', 'sgpa',
#     'age', 'year', 'semester', 'session', 'batch',
# }

# NEGATIVE_NOT_ALLOWED_HINTS = {
#     'fee', 'balance', 'amount', 'price', 'cost', 'salary',
#     'marks', 'score', 'gpa', 'cgpa', 'percentage', 'percent',
#     'attendance', 'scholarship', 'credit', 'paid', 'total',
#     'budget', 'fund', 'donation', 'payment', 'invoice',
# }

# REASONABLE_RANGES = {
#     'gpa': (0, 4.0),
#     'cgpa': (0, 4.0),
#     'sgpa': (0, 4.0),
#     'marks': (0, 100),
#     'score': (0, 100),
#     'percentage': (0, 100),
#     'percent': (0, 100),
#     'attendance': (0, 100),
#     'attendance_percent': (0, 100),
#     'fee_balance': (-100000, 1000000),
#     'scholarship': (0, 500000),
#     'scholarship_percent': (0, 100),
#     'amount': (-1000000, 10000000),
#     'age': (0, 120),
#     'semester': (1, 16),
#     'year': (1900, 2100),
#     'credit': (0, 30),
#     'credits': (0, 30),
#     'budget': (0, 10000000),
# }

# EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
# PHONE_PATTERN = re.compile(r'^(\+?92|0)?[3-9][0-9]{9}$|^\+?[0-9]{7,15}$')
# ROLL_NO_PATTERN = re.compile(r'^[A-Za-z0-9\-_/]+$')
# DATE_PATTERNS = [
#     re.compile(r'^\d{4}-\d{2}-\d{2}$'),
#     re.compile(r'^\d{2}/\d{2}/\d{4}$'),
#     re.compile(r'^\d{2}-\d{2}-\d{4}$'),
#     re.compile(r'^\d{4}/\d{2}/\d{2}$'),
# ]

# UNIQUE_COLUMN_HINTS = {
#     'id', 'roll_no', 'reg_no', 'email', 'phone', 'cnic',
#     'student_id', 'course_id', 'department_id', 'program_id',
#     'invoice_id', 'payment_id', 'enrollment_id', 'attendance_id',
# }

# MAX_UNIQUE_RATIO_FOR_CATEGORICAL = 0.5

# _ZERO_ONLY_RE = re.compile(r"^0+$")
# _WHITESPACE_RE = re.compile(r"^\s*$")
# _WORD_SPLIT_RE = re.compile(r"[^a-z0-9]+")


# # ============================================================
# # HELPERS (same logic, unchanged)
# # ============================================================

# def _is_missing(value) -> bool:
#     if value is None:
#         return True
#     if isinstance(value, str) and _WHITESPACE_RE.match(value):
#         return True
#     return False

# def _is_placeholder_text(value_str: str) -> bool:
#     return value_str.strip().lower() in PLACEHOLDER_TEXT_VALUES

# def _is_zero_placeholder(value_str: str, column_name: str) -> bool:
#     stripped = value_str.strip()
#     if not _ZERO_ONLY_RE.match(stripped):
#         return False
#     if len(stripped) < 2:
#         return False
#     col_words = set(_WORD_SPLIT_RE.split(column_name.lower()))
#     if col_words & {"count", "amount", "fee", "balance", "total", "id"}:
#         return False
#     return True

# def _is_numeric(value) -> bool:
#     if isinstance(value, (int, float)) and not isinstance(value, bool):
#         return True
#     if isinstance(value, str):
#         candidate = value.strip().replace(",", "")
#         if candidate == "":
#             return False
#         try:
#             float(candidate)
#             return True
#         except ValueError:
#             return False
#     return False

# def _stringify(value) -> str:
#     if value is None:
#         return ""
#     return str(value)

# def _column_looks_numeric(col_name: str) -> bool:
#     col_lower = col_name.lower()
#     return any(hint in col_lower for hint in NUMERIC_HINT_COLUMNS)

# def _is_suspicious_negative(value, column_name: str) -> bool:
#     if not _is_numeric(value):
#         return False
#     try:
#         num_val = float(value)
#         if num_val >= 0:
#             return False
#         col_lower = column_name.lower()
#         if any(hint in col_lower for hint in NEGATIVE_NOT_ALLOWED_HINTS):
#             return True
#         return False
#     except (ValueError, TypeError):
#         return False

# def _is_suspicious_out_of_range(value, column_name: str) -> bool:
#     if not _is_numeric(value):
#         return False
#     try:
#         num_val = float(value)
#         col_lower = column_name.lower()
#         for hint, (min_val, max_val) in REASONABLE_RANGES.items():
#             if hint in col_lower:
#                 if num_val < min_val or num_val > max_val:
#                     return True
#         if abs(num_val) > 1e9:
#             return True
#         return False
#     except (ValueError, TypeError):
#         return False

# def _is_suspicious_invalid_id(value, column_name: str) -> bool:
#     col_lower = column_name.lower()
#     if not any(hint in col_lower for hint in ['id', 'roll_no', 'reg_no']):
#         return False
#     value_str = str(value).strip()
#     invalid_patterns = {'999999', '99999', '9999', '999', '000000', '00000', '0000'}
#     if value_str in invalid_patterns:
#         return True
#     if value_str.isdigit() and len(value_str) >= 4 and len(set(value_str)) == 1:
#         return True
#     return False

# def _check_email_pattern(value) -> bool:
#     if not isinstance(value, str):
#         return False
#     return bool(EMAIL_PATTERN.match(value.strip()))

# def _check_phone_pattern(value) -> bool:
#     if not isinstance(value, str):
#         return False
#     return bool(PHONE_PATTERN.match(value.strip()))

# def _is_date_like(value) -> bool:
#     if not isinstance(value, str):
#         return False
#     for pattern in DATE_PATTERNS:
#         if pattern.match(value.strip()):
#             return True
#     return False

# def _is_statistical_outlier(values: list, threshold: float = 3.0) -> list:
#     if len(values) < 3:
#         return []
#     numeric_values = []
#     for i, v in enumerate(values):
#         if _is_numeric(v):
#             try:
#                 numeric_values.append((i, float(v)))
#             except (ValueError, TypeError):
#                 continue
#     if len(numeric_values) < 3:
#         return []
#     nums = [v for _, v in numeric_values]
#     mean = sum(nums) / len(nums)
#     if len(nums) > 1:
#         variance = sum((x - mean) ** 2 for x in nums) / len(nums)
#         std_dev = math.sqrt(variance) if variance > 0 else 0
#     else:
#         std_dev = 0
#     if std_dev == 0:
#         return []
#     outliers = []
#     for idx, val in numeric_values:
#         z_score = abs((val - mean) / std_dev)
#         if z_score > threshold:
#             outliers.append(idx)
#     return outliers

# def _detect_duplicates(values: list) -> dict:
#     counter = Counter(values)
#     return {k: v for k, v in counter.items() if v > 1 and k is not None and k != ""}

# def _check_cardinality(unique_count: int, total_count: int, col_name: str) -> bool:
#     if total_count == 0:
#         return False
#     ratio = unique_count / total_count
#     high_cardinality_columns = {'id', 'roll_no', 'reg_no', 'email', 'phone'}
#     col_lower = col_name.lower()
#     if any(hint in col_lower for hint in high_cardinality_columns):
#         return False
#     return ratio > MAX_UNIQUE_RATIO_FOR_CATEGORICAL

# def _check_length_anomaly(value, col_name: str) -> tuple:
#     if not isinstance(value, str):
#         return None, None
#     length = len(value.strip())
#     col_lower = col_name.lower()
#     if any(hint in col_lower for hint in ['id', 'roll_no', 'reg_no']):
#         if length < 2 or length > 30:
#             return True, f"Length {length} is unusual for an ID field"
#     if any(hint in col_lower for hint in ['name', 'first_name', 'last_name']):
#         if length < 1 or length > 100:
#             return True, f"Name length {length} is unusual"
#     if 'email' in col_lower:
#         if length < 5 or length > 100:
#             return True, f"Email length {length} is unusual"
#     if 'phone' in col_lower:
#         if length < 7 or length > 20:
#             return True, f"Phone length {length} is unusual"
#     return False, None


# # ============================================================
# # MAIN DETECTION FUNCTION
# # ============================================================

# def check_data_quality(rows: list, columns: list = None) -> dict:
#     """
#     Comprehensive data quality scanner with plain‑English explanations.
#     """
#     empty_report = {"total_issues": 0, "issues": [], "by_column": {}}

#     try:
#         if not rows:
#             return empty_report

#         if not columns:
#             columns = list(rows[0].keys())
#         else:
#             available = set(rows[0].keys()) if rows else set()
#             columns = [c for c in columns if c in available] or list(rows[0].keys())

#         issues = []
#         by_column = defaultdict(int)
#         column_values = {col: [] for col in columns}

#         # ─── PASS 1: Collect values ──────────────────────────
#         for row in rows:
#             for col in columns:
#                 column_values[col].append(row.get(col))

#         # ─── PASS 2: Determine which columns are expected numeric ──
#         numeric_expected = {}
#         for col in columns:
#             non_missing = [v for v in column_values[col] if not _is_missing(v)]
#             if not non_missing:
#                 numeric_expected[col] = False
#                 continue
#             numeric_count = sum(1 for v in non_missing if _is_numeric(v))
#             ratio = numeric_count / len(non_missing)
#             if len(non_missing) < MIN_VALUES_FOR_TYPE_CHECK:
#                 numeric_expected[col] = numeric_count > 0 and ratio >= 0.3
#             else:
#                 numeric_expected[col] = ratio >= NUMERIC_MAJORITY_THRESHOLD
#             if _column_looks_numeric(col):
#                 if numeric_count > 0 and numeric_count < len(non_missing):
#                     numeric_expected[col] = True

#         # ─── PASS 3: Check each cell ──────────────────────────
#         for row_index, row in enumerate(rows):
#             for col in columns:
#                 value = row.get(col)

#                 # --- 1. Missing Value ---
#                 if _is_missing(value):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "missing_value",
#                         "value": "",
#                         "detail": "This cell is empty (NULL or blank). Please fill in a value."
#                     })
#                     by_column[col] += 1
#                     continue

#                 value_str = _stringify(value)

#                 # --- 2. Placeholder Value ---
#                 if isinstance(value, str) and _is_placeholder_text(value_str):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "placeholder_value",
#                         "value": value_str,
#                         "detail": f"The value '{value_str}' looks like a placeholder (e.g., 'N/A', 'unknown'). Please replace with real data."
#                     })
#                     by_column[col] += 1
#                     continue

#                 # --- 3. Zero Placeholder ---
#                 if isinstance(value, str) and _is_zero_placeholder(value_str, col):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "placeholder_value",
#                         "value": value_str,
#                         "detail": f"'{value_str}' is an all‑zero string that doesn't seem to be a genuine zero for this column. Please verify and correct if needed."
#                     })
#                     by_column[col] += 1
#                     continue

#                 # --- 4. Type Mismatch ---
#                 if numeric_expected.get(col) and not _is_numeric(value):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "type_mismatch",
#                         "value": value_str,
#                         "detail": f"This column expects numbers, but we found '{value_str}'. Please enter a number (e.g., 75, 3.5)."
#                     })
#                     by_column[col] += 1
#                     continue

#                 # --- 5. Numeric-Hint Type Check ---
#                 if not numeric_expected.get(col) and not _is_missing(value):
#                     if _column_looks_numeric(col) and isinstance(value, str) and not _is_numeric(value):
#                         if not _is_placeholder_text(value_str):
#                             issues.append({
#                                 "row_index": row_index,
#                                 "column": col,
#                                 "issue_type": "type_mismatch",
#                                 "value": value_str,
#                                 "detail": f"Column '{col}' seems like it should contain numbers (based on its name), but we found '{value_str}'. Please use a number."
#                             })
#                             by_column[col] += 1
#                             continue

#                 # --- 6. Suspicious Negative ---
#                 if _is_suspicious_negative(value, col):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "suspicious_value",
#                         "value": value_str,
#                         "detail": f"'{value_str}' is a negative number, but this column should only have positive values. Please check if this is a data entry error."
#                     })
#                     by_column[col] += 1
#                     continue

#                 # --- 7. Out of Range ---
#                 if _is_suspicious_out_of_range(value, col):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "suspicious_value",
#                         "value": value_str,
#                         "detail": f"'{value_str}' is outside the normal range for this column (e.g., attendance should be between 0 and 100). Please verify the value."
#                     })
#                     by_column[col] += 1
#                     continue

#                 # --- 8. Invalid ID ---
#                 if _is_suspicious_invalid_id(value, col):
#                     issues.append({
#                         "row_index": row_index,
#                         "column": col,
#                         "issue_type": "suspicious_value",
#                         "value": value_str,
#                         "detail": f"'{value_str}' looks like an invalid ID (e.g., all 9s or all 0s). Please use a real ID."
#                     })
#                     by_column[col] += 1
#                     continue

#                 # --- 9. Email Pattern ---
#                 if 'email' in col.lower() and isinstance(value, str):
#                     if not _check_email_pattern(value):
#                         issues.append({
#                             "row_index": row_index,
#                             "column": col,
#                             "issue_type": "pattern_anomaly",
#                             "value": value_str,
#                             "detail": f"'{value_str}' doesn't look like a valid email address (e.g., user@domain.com). Please correct it."
#                         })
#                         by_column[col] += 1
#                         continue

#                 # --- 10. Phone Pattern ---
#                 if 'phone' in col.lower() and isinstance(value, str):
#                     if not _check_phone_pattern(value):
#                         issues.append({
#                             "row_index": row_index,
#                             "column": col,
#                             "issue_type": "pattern_anomaly",
#                             "value": value_str,
#                             "detail": f"'{value_str}' is not in a standard phone number format. Please use numbers and optional country code (e.g., 0300-1234567)."
#                         })
#                         by_column[col] += 1
#                         continue

#                 # --- 11. Length Anomaly ---
#                 if isinstance(value, str):
#                     is_anomaly, detail = _check_length_anomaly(value, col)
#                     if is_anomaly:
#                         issues.append({
#                             "row_index": row_index,
#                             "column": col,
#                             "issue_type": "length_anomaly",
#                             "value": value_str,
#                             "detail": detail or f"The text is unusually short or long. Please verify it's correct."
#                         })
#                         by_column[col] += 1
#                         continue

#                 # --- 12. Date Format ---
#                 if 'date' in col.lower() or 'at' in col.lower() or 'on' in col.lower():
#                     if isinstance(value, str) and len(value) > 0 and not _is_date_like(value):
#                         issues.append({
#                             "row_index": row_index,
#                             "column": col,
#                             "issue_type": "format_anomaly",
#                             "value": value_str,
#                             "detail": f"'{value_str}' is not in a standard date format (e.g., YYYY-MM-DD). Please use a proper date format."
#                         })
#                         by_column[col] += 1
#                         continue

#         # ─── PASS 4: Column-level anomalies ──────────────────

#         # --- 13. Statistical Outliers ---
#         for col in columns:
#             values = column_values[col]
#             outlier_indices = _is_statistical_outlier(values)
#             for idx in outlier_indices:
#                 if idx < len(rows):
#                     value_str = _stringify(rows[idx].get(col))
#                     issues.append({
#                         "row_index": idx,
#                         "column": col,
#                         "issue_type": "statistical_outlier",
#                         "value": value_str,
#                         "detail": f"'{value_str}' is much higher or lower than most values in this column. It might be a data entry error or an extreme case worth checking."
#                     })
#                     by_column[col] += 1

#         # --- 14. Duplicate Detection ---
#         for col in columns:
#             if any(hint in col.lower() for hint in UNIQUE_COLUMN_HINTS):
#                 values = column_values[col]
#                 duplicates = _detect_duplicates(values)
#                 if duplicates:
#                     for dup_val, count in duplicates.items():
#                         for idx, v in enumerate(values):
#                             if v == dup_val:
#                                 issues.append({
#                                     "row_index": idx,
#                                     "column": col,
#                                     "issue_type": "duplicate_value",
#                                     "value": _stringify(dup_val),
#                                     "detail": f"'{dup_val}' appears {count} times in a column that should have unique values. Please check for duplicates."
#                                 })
#                                 by_column[col] += 1
#                                 break

#         # --- 15. Cardinality Anomaly ---
#         for col in columns:
#             values = [v for v in column_values[col] if not _is_missing(v)]
#             if values:
#                 unique_count = len(set(values))
#                 if _check_cardinality(unique_count, len(values), col):
#                     issues.append({
#                         "row_index": 0,
#                         "column": col,
#                         "issue_type": "cardinality_anomaly",
#                         "value": f"{unique_count}/{len(values)}",
#                         "detail": f"This column has {unique_count} different values out of {len(values)} rows – that's a lot for a category. It may contain free‑text rather than a fixed list of options. Please confirm if this is intended."
#                     })
#                     by_column[col] += 1

#         return {
#             "total_issues": len(issues),
#             "issues": issues,
#             "by_column": dict(by_column),
#         }

#     except Exception as e:
#         log.error(f"check_data_quality failed: {e}")
#         import traceback
#         log.error(traceback.format_exc())
#         return empty_report


# # ============================================================
# # MANUAL TEST
# # ============================================================

# if __name__ == "__main__":
#     sample_rows = [
#         {"roll_no": "BSCS-01", "student_name": "Ali Hassan", "cgpa": 3.42, "email": "ali@uni.edu", "phone": "03001234567"},
#         {"roll_no": "BSCS-02", "student_name": "Sara Khan", "cgpa": "N/A", "email": "invalid-email", "phone": "123"},
#         {"roll_no": "BSCS-03", "student_name": None, "cgpa": 2.91, "email": "test@", "phone": "999999"},
#         {"roll_no": "BSCS-04", "student_name": "Bilal Ahmed", "cgpa": -1.5, "email": "bilal@gmail.com", "phone": "0300"},
#         {"roll_no": "999999", "student_name": "Invalid Student", "cgpa": 5.5, "email": "invalid", "phone": "1234567890"},
#         {"roll_no": "BSCS-01", "student_name": "Ali Hassan", "cgpa": 3.42, "email": "ali@uni.edu", "phone": "03001234567"},  # Duplicate
#     ]

#     report = check_data_quality(sample_rows)
#     import json
#     print(json.dumps(report, indent=2))
"""
agents/data_quality_checker.py

Data Quality Scanner - Returns GENERAL SUMMARY instead of per-row details.
Detects 15 types of data anomalies and provides a summary with affected row indices.
"""

from __future__ import annotations

import logging
import re
import math
from collections import defaultdict, Counter

log = logging.getLogger("data_quality_checker")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
    log.addHandler(h)
log.setLevel(logging.INFO)

# ============================================================
# CONFIG / CONSTANTS
# ============================================================

NUMERIC_MAJORITY_THRESHOLD = 0.4
MIN_VALUES_FOR_TYPE_CHECK = 2

PLACEHOLDER_TEXT_VALUES = {
    "n/a", "na", "n.a", "n.a.", "null", "none", "nil", "nill",
    "-", "--", "---", "____", "…", "...", "??", "?",
    "unknown", "unk", "not set", "notspecified", "not specified",
    "tbd", "to be determined", "n/a.", "n/a",
    "xxx", "xx", "x", "zzz", "zz",
    "invalid", "abc", "textvalue", "text", "undefined",
    "absent", "pending", "not available", "naa",
    "0", "00", "000", "0000", "00000",
    "999", "9999", "99999", "999999",
}

NUMERIC_HINT_COLUMNS = {
    'gpa', 'cgpa', 'sgpa', 'marks', 'score', 'grade', 'amount',
    'fee', 'fees', 'percent', 'percentage', 'attendance',
    'balance', 'scholarship', 'credit', 'credits', 'total',
    'count', 'qty', 'quantity', 'price', 'cost', 'salary',
    'attendance_percent', 'fee_balance', 'scholarship_percent',
    'total_marks', 'obtained_marks', 'cgpa', 'sgpa',
    'age', 'year', 'semester', 'session', 'batch',
}

NEGATIVE_NOT_ALLOWED_HINTS = {
    'fee', 'balance', 'amount', 'price', 'cost', 'salary',
    'marks', 'score', 'gpa', 'cgpa', 'percentage', 'percent',
    'attendance', 'scholarship', 'credit', 'paid', 'total',
    'budget', 'fund', 'donation', 'payment', 'invoice',
}

REASONABLE_RANGES = {
    'gpa': (0, 4.0),
    'cgpa': (0, 4.0),
    'sgpa': (0, 4.0),
    'marks': (0, 100),
    'score': (0, 100),
    'percentage': (0, 100),
    'percent': (0, 100),
    'attendance': (0, 100),
    'attendance_percent': (0, 100),
    'fee_balance': (-100000, 1000000),
    'scholarship': (0, 500000),
    'scholarship_percent': (0, 100),
    'amount': (-1000000, 10000000),
    'age': (0, 120),
    'semester': (1, 16),
    'year': (1900, 2100),
    'credit': (0, 30),
    'credits': (0, 30),
    'budget': (0, 10000000),
}

EMAIL_PATTERN = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
PHONE_PATTERN = re.compile(r'^(\+?92|0)?[3-9][0-9]{9}$|^\+?[0-9]{7,15}$')
DATE_PATTERNS = [
    re.compile(r'^\d{4}-\d{2}-\d{2}$'),
    re.compile(r'^\d{2}/\d{2}/\d{4}$'),
    re.compile(r'^\d{2}-\d{2}-\d{4}$'),
    re.compile(r'^\d{4}/\d{2}/\d{2}$'),
]

UNIQUE_COLUMN_HINTS = {
    'id', 'roll_no', 'reg_no', 'email', 'phone', 'cnic',
    'student_id', 'course_id', 'department_id', 'program_id',
    'invoice_id', 'payment_id', 'enrollment_id', 'attendance_id',
}

MAX_UNIQUE_RATIO_FOR_CATEGORICAL = 0.5

_ZERO_ONLY_RE = re.compile(r"^0+$")
_WHITESPACE_RE = re.compile(r"^\s*$")
_WORD_SPLIT_RE = re.compile(r"[^a-z0-9]+")


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def _is_missing(value) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and _WHITESPACE_RE.match(value):
        return True
    return False

def _is_placeholder_text(value_str: str) -> bool:
    return value_str.strip().lower() in PLACEHOLDER_TEXT_VALUES

def _is_zero_placeholder(value_str: str, column_name: str) -> bool:
    stripped = value_str.strip()
    if not _ZERO_ONLY_RE.match(stripped):
        return False
    if len(stripped) < 2:
        return False
    col_words = set(_WORD_SPLIT_RE.split(column_name.lower()))
    if col_words & {"count", "amount", "fee", "balance", "total", "id"}:
        return False
    return True

def _is_numeric(value) -> bool:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return True
    if isinstance(value, str):
        candidate = value.strip().replace(",", "")
        if candidate == "":
            return False
        try:
            float(candidate)
            return True
        except ValueError:
            return False
    return False

def _stringify(value) -> str:
    if value is None:
        return ""
    return str(value)

def _column_looks_numeric(col_name: str) -> bool:
    col_lower = col_name.lower()
    return any(hint in col_lower for hint in NUMERIC_HINT_COLUMNS)

def _is_suspicious_negative(value, column_name: str) -> bool:
    if not _is_numeric(value):
        return False
    try:
        num_val = float(value)
        if num_val >= 0:
            return False
        col_lower = column_name.lower()
        if any(hint in col_lower for hint in NEGATIVE_NOT_ALLOWED_HINTS):
            return True
        return False
    except (ValueError, TypeError):
        return False

def _is_suspicious_out_of_range(value, column_name: str) -> bool:
    if not _is_numeric(value):
        return False
    try:
        num_val = float(value)
        col_lower = column_name.lower()
        for hint, (min_val, max_val) in REASONABLE_RANGES.items():
            if hint in col_lower:
                if num_val < min_val or num_val > max_val:
                    return True
        if abs(num_val) > 1e9:
            return True
        return False
    except (ValueError, TypeError):
        return False

def _is_suspicious_invalid_id(value, column_name: str) -> bool:
    col_lower = column_name.lower()
    if not any(hint in col_lower for hint in ['id', 'roll_no', 'reg_no']):
        return False
    value_str = str(value).strip()
    invalid_patterns = {'999999', '99999', '9999', '999', '000000', '00000', '0000'}
    if value_str in invalid_patterns:
        return True
    if value_str.isdigit() and len(value_str) >= 4 and len(set(value_str)) == 1:
        return True
    return False

def _check_email_pattern(value) -> bool:
    if not isinstance(value, str):
        return False
    return bool(EMAIL_PATTERN.match(value.strip()))

def _check_phone_pattern(value) -> bool:
    if not isinstance(value, str):
        return False
    return bool(PHONE_PATTERN.match(value.strip()))

def _is_date_like(value) -> bool:
    if not isinstance(value, str):
        return False
    for pattern in DATE_PATTERNS:
        if pattern.match(value.strip()):
            return True
    return False

def _is_statistical_outlier(values: list, threshold: float = 3.0) -> list:
    if len(values) < 3:
        return []
    numeric_values = []
    for i, v in enumerate(values):
        if _is_numeric(v):
            try:
                numeric_values.append((i, float(v)))
            except (ValueError, TypeError):
                continue
    if len(numeric_values) < 3:
        return []
    nums = [v for _, v in numeric_values]
    mean = sum(nums) / len(nums)
    if len(nums) > 1:
        variance = sum((x - mean) ** 2 for x in nums) / len(nums)
        std_dev = math.sqrt(variance) if variance > 0 else 0
    else:
        std_dev = 0
    if std_dev == 0:
        return []
    outliers = []
    for idx, val in numeric_values:
        z_score = abs((val - mean) / std_dev)
        if z_score > threshold:
            outliers.append(idx)
    return outliers

def _detect_duplicates(values: list) -> dict:
    counter = Counter(values)
    return {k: v for k, v in counter.items() if v > 1 and k is not None and k != ""}

def _check_cardinality(unique_count: int, total_count: int, col_name: str) -> bool:
    if total_count == 0:
        return False
    ratio = unique_count / total_count
    high_cardinality_columns = {'id', 'roll_no', 'reg_no', 'email', 'phone'}
    col_lower = col_name.lower()
    if any(hint in col_lower for hint in high_cardinality_columns):
        return False
    return ratio > MAX_UNIQUE_RATIO_FOR_CATEGORICAL

def _check_length_anomaly(value, col_name: str) -> tuple:
    if not isinstance(value, str):
        return None, None
    length = len(value.strip())
    col_lower = col_name.lower()
    if any(hint in col_lower for hint in ['id', 'roll_no', 'reg_no']):
        if length < 2 or length > 30:
            return True, f"Length {length} is unusual for an ID field"
    if any(hint in col_lower for hint in ['name', 'first_name', 'last_name']):
        if length < 1 or length > 100:
            return True, f"Name length {length} is unusual"
    if 'email' in col_lower:
        if length < 5 or length > 100:
            return True, f"Email length {length} is unusual"
    if 'phone' in col_lower:
        if length < 7 or length > 20:
            return True, f"Phone length {length} is unusual"
    return False, None


# ============================================================
# MAIN DETECTION FUNCTION - RETURNS GENERAL SUMMARY
# ============================================================

def check_data_quality(rows: list, columns: list = None) -> dict:
    """
    Returns a GENERAL SUMMARY of data quality issues.
    Instead of per-row issues, returns:
    - total_issues: Total count of issues found
    - issue_breakdown: Count per issue type
    - affected_rows: Row indices per issue type (for frontend highlighting)
    - by_column: Count per column
    - summary: Human-readable summary
    - total_rows: Total number of rows
    """
    empty_report = {
        "total_issues": 0,
        "issue_breakdown": {},
        "affected_rows": {},
        "by_column": {},
        "summary": "No data quality issues detected.",
        "total_rows": 0
    }

    try:
        if not rows:
            empty_report["summary"] = "No data to check."
            return empty_report

        if not columns:
            columns = list(rows[0].keys())
        else:
            available = set(rows[0].keys()) if rows else set()
            columns = [c for c in columns if c in available] or list(rows[0].keys())

        # Track issues by type with affected row indices
        issue_breakdown = defaultdict(int)
        affected_rows = defaultdict(list)
        by_column = defaultdict(int)

        column_values = {col: [] for col in columns}

        # ─── PASS 1: Collect values ──────────────────────────
        for row in rows:
            for col in columns:
                column_values[col].append(row.get(col))

        # ─── PASS 2: Determine numeric columns ──────────────
        numeric_expected = {}
        for col in columns:
            non_missing = [v for v in column_values[col] if not _is_missing(v)]
            if not non_missing:
                numeric_expected[col] = False
                continue
            numeric_count = sum(1 for v in non_missing if _is_numeric(v))
            ratio = numeric_count / len(non_missing) if len(non_missing) > 0 else 0
            if len(non_missing) < MIN_VALUES_FOR_TYPE_CHECK:
                numeric_expected[col] = numeric_count > 0 and ratio >= 0.3
            else:
                numeric_expected[col] = ratio >= NUMERIC_MAJORITY_THRESHOLD
            if _column_looks_numeric(col):
                if numeric_count > 0 and numeric_count < len(non_missing):
                    numeric_expected[col] = True

        # ─── PASS 3: Check each cell ──────────────────────────
        for row_index, row in enumerate(rows):
            for col in columns:
                value = row.get(col)
                issue_type = None

                # --- 1. Missing Value ---
                if _is_missing(value):
                    issue_type = "missing_value"
                    issue_breakdown[issue_type] += 1
                    affected_rows[issue_type].append(row_index)
                    by_column[col] += 1
                    continue

                value_str = _stringify(value)

                # --- 2. Placeholder Value ---
                if isinstance(value, str) and _is_placeholder_text(value_str):
                    issue_type = "placeholder_value"
                    issue_breakdown[issue_type] += 1
                    affected_rows[issue_type].append(row_index)
                    by_column[col] += 1
                    continue

                # --- 3. Zero Placeholder ---
                if isinstance(value, str) and _is_zero_placeholder(value_str, col):
                    issue_type = "placeholder_value"
                    issue_breakdown[issue_type] += 1
                    affected_rows[issue_type].append(row_index)
                    by_column[col] += 1
                    continue

                # --- 4. Type Mismatch ---
                if numeric_expected.get(col) and not _is_numeric(value):
                    issue_type = "type_mismatch"
                    issue_breakdown[issue_type] += 1
                    affected_rows[issue_type].append(row_index)
                    by_column[col] += 1
                    continue

                # --- 5. Numeric-Hint Type Check ---
                if not numeric_expected.get(col) and not _is_missing(value):
                    if _column_looks_numeric(col) and isinstance(value, str) and not _is_numeric(value):
                        if not _is_placeholder_text(value_str):
                            issue_type = "type_mismatch"
                            issue_breakdown[issue_type] += 1
                            affected_rows[issue_type].append(row_index)
                            by_column[col] += 1
                            continue

                # --- 6. Suspicious Negative ---
                if _is_suspicious_negative(value, col):
                    issue_type = "suspicious_value"
                    issue_breakdown[issue_type] += 1
                    affected_rows[issue_type].append(row_index)
                    by_column[col] += 1
                    continue

                # --- 7. Out of Range ---
                if _is_suspicious_out_of_range(value, col):
                    issue_type = "suspicious_value"
                    issue_breakdown[issue_type] += 1
                    affected_rows[issue_type].append(row_index)
                    by_column[col] += 1
                    continue

                # --- 8. Invalid ID ---
                if _is_suspicious_invalid_id(value, col):
                    issue_type = "suspicious_value"
                    issue_breakdown[issue_type] += 1
                    affected_rows[issue_type].append(row_index)
                    by_column[col] += 1
                    continue

                # --- 9. Email Pattern ---
                if 'email' in col.lower() and isinstance(value, str):
                    if not _check_email_pattern(value):
                        issue_type = "pattern_anomaly"
                        issue_breakdown[issue_type] += 1
                        affected_rows[issue_type].append(row_index)
                        by_column[col] += 1
                        continue

                # --- 10. Phone Pattern ---
                if 'phone' in col.lower() and isinstance(value, str):
                    if not _check_phone_pattern(value):
                        issue_type = "pattern_anomaly"
                        issue_breakdown[issue_type] += 1
                        affected_rows[issue_type].append(row_index)
                        by_column[col] += 1
                        continue

                # --- 11. Length Anomaly ---
                if isinstance(value, str):
                    is_anomaly, detail = _check_length_anomaly(value, col)
                    if is_anomaly:
                        issue_type = "length_anomaly"
                        issue_breakdown[issue_type] += 1
                        affected_rows[issue_type].append(row_index)
                        by_column[col] += 1
                        continue

                # --- 12. Date Format ---
                if 'date' in col.lower() or 'at' in col.lower() or 'on' in col.lower():
                    if isinstance(value, str) and len(value) > 0 and not _is_date_like(value):
                        issue_type = "format_anomaly"
                        issue_breakdown[issue_type] += 1
                        affected_rows[issue_type].append(row_index)
                        by_column[col] += 1
                        continue

        # ─── PASS 4: Column-level anomalies ──────────────────

        # --- 13. Statistical Outliers ---
        for col in columns:
            values = column_values[col]
            outlier_indices = _is_statistical_outlier(values)
            for idx in outlier_indices:
                if idx < len(rows):
                    issue_type = "statistical_outlier"
                    issue_breakdown[issue_type] += 1
                    affected_rows[issue_type].append(idx)
                    by_column[col] += 1

        # --- 14. Duplicate Detection ---
        for col in columns:
            if any(hint in col.lower() for hint in UNIQUE_COLUMN_HINTS):
                values = column_values[col]
                duplicates = _detect_duplicates(values)
                if duplicates:
                    for dup_val, count in duplicates.items():
                        for idx, v in enumerate(values):
                            if v == dup_val:
                                issue_type = "duplicate_value"
                                issue_breakdown[issue_type] += 1
                                affected_rows[issue_type].append(idx)
                                by_column[col] += 1
                                break

        # --- 15. Cardinality Anomaly ---
        for col in columns:
            values = [v for v in column_values[col] if not _is_missing(v)]
            if values:
                unique_count = len(set(values))
                if _check_cardinality(unique_count, len(values), col):
                    issue_type = "cardinality_anomaly"
                    issue_breakdown[issue_type] += 1
                    affected_rows[issue_type] = list(range(len(rows)))
                    by_column[col] += 1

        # ─── Remove duplicates from affected_rows ────────────
        for issue_type in affected_rows:
            affected_rows[issue_type] = list(set(affected_rows[issue_type]))

        # ─── Generate Summary ─────────────────────────────────
        total_issues = sum(issue_breakdown.values())
        
        if total_issues == 0:
            summary = "✅ No data quality issues detected. All data looks clean."
        else:
            issue_names = {
                "missing_value": "Missing Values",
                "placeholder_value": "Placeholder/Garbage Values",
                "type_mismatch": "Type Mismatches",
                "suspicious_value": "Suspicious Values (negative/out-of-range/invalid)",
                "pattern_anomaly": "Pattern Anomalies (email/phone format)",
                "length_anomaly": "Length Anomalies",
                "format_anomaly": "Format Anomalies (date format)",
                "statistical_outlier": "Statistical Outliers",
                "duplicate_value": "Duplicate Values",
                "cardinality_anomaly": "Cardinality Anomalies"
            }
            
            summary_parts = []
            for issue_type, count in issue_breakdown.items():
                if count > 0:
                    name = issue_names.get(issue_type, issue_type.replace("_", " ").title())
                    summary_parts.append(f"{count} {name}")
            
            summary = f"Found {total_issues} issue(s): " + ", ".join(summary_parts) + "."
            
            # Add suggestions
            suggestions = []
            if issue_breakdown.get("missing_value", 0) > 0:
                suggestions.append("Fill in missing values")
            if issue_breakdown.get("placeholder_value", 0) > 0:
                suggestions.append("Replace placeholder values with real data")
            if issue_breakdown.get("type_mismatch", 0) > 0:
                suggestions.append("Correct data types")
            if issue_breakdown.get("suspicious_value", 0) > 0:
                suggestions.append("Verify suspicious values")
            if issue_breakdown.get("pattern_anomaly", 0) > 0:
                suggestions.append("Fix email/phone formats")
            if issue_breakdown.get("duplicate_value", 0) > 0:
                suggestions.append("Remove or verify duplicate entries")
            
            if suggestions:
                summary += " Suggestion: " + ", ".join(suggestions) + "."

        return {
            "total_issues": total_issues,
            "issue_breakdown": dict(issue_breakdown),
            "affected_rows": dict(affected_rows),
            "by_column": dict(by_column),
            "summary": summary,
            "total_rows": len(rows)
        }

    except Exception as e:
        log.error(f"check_data_quality failed: {e}")
        import traceback
        log.error(traceback.format_exc())
        empty_report["summary"] = "Data quality check encountered an error."
        return empty_report


# ============================================================
# MANUAL TEST
# ============================================================

if __name__ == "__main__":
    sample_rows = [
        {"roll_no": "BSCS-01", "student_name": "Ali Hassan", "cgpa": 3.42, "email": "ali@uni.edu", "phone": "03001234567"},
        {"roll_no": "BSCS-02", "student_name": "Sara Khan", "cgpa": "N/A", "email": "invalid-email", "phone": "123"},
        {"roll_no": "BSCS-03", "student_name": None, "cgpa": 2.91, "email": "test@", "phone": "999999"},
        {"roll_no": "BSCS-04", "student_name": "Bilal Ahmed", "cgpa": -1.5, "email": "bilal@gmail.com", "phone": "0300"},
        {"roll_no": "999999", "student_name": "Invalid Student", "cgpa": 5.5, "email": "invalid", "phone": "1234567890"},
        {"roll_no": "BSCS-01", "student_name": "Ali Hassan", "cgpa": 3.42, "email": "ali@uni.edu", "phone": "03001234567"},
    ]

    report = check_data_quality(sample_rows)
    import json
    print(json.dumps(report, indent=2))