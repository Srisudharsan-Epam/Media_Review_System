"""
Multithreading for concurrent review submission.

Two distinct concurrency scenarios from the project spec are handled:

1. Multiple users submitting via separate CLI invocations at the same
   time: each `python media_review.py --review ...` is its own OS
   process. Safety there comes from the database layer (WAL journal
   mode + busy_timeout in app/database/connection.py), not from Python
   threads -- threads can't coordinate across process boundaries.

2. One user submitting many reviews at once from a file
   (`--bulk-review <file>`): THIS is where we use a ThreadPoolExecutor.
   Each line is submitted to a worker thread, which opens its own
   SQLite connection (sqlite3 connections must not be shared across
   threads) and goes through the same ReviewService.add_review() used
   by the single-review path, so Observer notifications and cache
   invalidation behave identically either way.
"""
import csv
import io
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import List

import config
from app.services.review_service import ReviewService, ReviewValidationError


@dataclass
class BulkReviewResult:
    line_number: int
    raw_line: str
    success: bool
    message: str


def _parse_line(line_number: int, raw_line: str):
    """Accepts 'media_id, rating, comment' (comma-separated, optional
    spaces). Returns (media_id, rating, comment) or raises ValueError."""
    stripped = raw_line.strip()
    if not stripped or stripped.startswith("#"):
        return None

    reader = csv.reader(io.StringIO(stripped), skipinitialspace=True)
    parts = next(reader)
    if len(parts) < 2:
        raise ValueError("expected at least 'media_id, rating[, comment]'")

    parts = [p.strip() for p in parts]
    media_id_str, rating_str = parts[0], parts[1]
    comment = ",".join(parts[2:]).strip() if len(parts) > 2 else ""

    if media_id_str.lower() == "media_id":  # tolerate an optional header row
        return None

    media_id = int(media_id_str)
    rating = int(rating_str)
    return media_id, rating, comment


def _submit_one(user_id: int, line_number: int, raw_line: str) -> BulkReviewResult:
    # A fresh ReviewService (and therefore a fresh DB connection, created
    # lazily inside the repositories) per task keeps each worker thread
    # self-contained.
    try:
        parsed = _parse_line(line_number, raw_line)
        if parsed is None:
            return BulkReviewResult(line_number, raw_line, True, "skipped (blank/comment/header)")
        media_id, rating, comment = parsed
        review = ReviewService().add_review(media_id, user_id, rating, comment)
        return BulkReviewResult(
            line_number, raw_line, True, f"review #{review.id} saved for media {media_id}"
        )
    except (ReviewValidationError, ValueError) as exc:
        return BulkReviewResult(line_number, raw_line, False, str(exc))
    except Exception as exc:  # defensive: one bad line must not sink the batch
        return BulkReviewResult(line_number, raw_line, False, f"unexpected error: {exc}")


def process_bulk_reviews(file_path: str, user_id: int, max_workers: int = None) -> List[BulkReviewResult]:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Bulk review file not found: {file_path}")

    lines = path.read_text(encoding="utf-8").splitlines()
    max_workers = max_workers or config.BULK_REVIEW_MAX_WORKERS

    results: List[BulkReviewResult] = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(_submit_one, user_id, idx, line): idx
            for idx, line in enumerate(lines, start=1)
        }
        for future in as_completed(future_map):
            results.append(future.result())

    results.sort(key=lambda r: r.line_number)
    return results
