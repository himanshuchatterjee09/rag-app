#!/usr/bin/env python3
"""CLI tool to index documents into Azure AI Search."""

import argparse
import json
import os
import sys
from pathlib import Path

# Allow running from the repo root
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / "backend" / ".env")

from app.config import settings
from app.models import Document
from app.services.search_service import SearchService


def load_json(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else [data]


def load_txt(path: str) -> list[dict]:
    """Each .txt file becomes one document; chunk naively at ~800 words."""
    text = Path(path).read_text(encoding="utf-8")
    words = text.split()
    chunk_size = 800
    chunks = []
    for i, start in enumerate(range(0, len(words), chunk_size)):
        chunk_words = words[start : start + chunk_size]
        chunks.append(
            {
                "id": f"{Path(path).stem}_{i}",
                "title": Path(path).stem,
                "content": " ".join(chunk_words),
                "url": "",
            }
        )
    return chunks


def parse_args():
    p = argparse.ArgumentParser(description="Index documents into Azure AI Search")
    p.add_argument(
        "input",
        nargs="+",
        help="JSON or TXT file(s) to index. JSON must be an array of {id, title, content, url}.",
    )
    p.add_argument(
        "--batch-size",
        type=int,
        default=50,
        help="Documents per upload batch (default: 50)",
    )
    p.add_argument(
        "--recreate-index",
        action="store_true",
        help="Delete and recreate the search index before indexing",
    )
    return p.parse_args()


def main():
    args = parse_args()
    search_svc = SearchService()

    if args.recreate_index:
        print("Recreating index…")
        search_svc.delete_index()

    search_svc.ensure_index_exists()

    all_docs: list[dict] = []
    for path in args.input:
        if path.endswith(".json"):
            docs = load_json(path)
        elif path.endswith(".txt"):
            docs = load_txt(path)
        else:
            print(f"Skipping unsupported file type: {path}", file=sys.stderr)
            continue
        print(f"  Loaded {len(docs)} document(s) from {path}")
        all_docs.extend(docs)

    if not all_docs:
        print("No documents to index.")
        return

    print(f"Indexing {len(all_docs)} document(s) in batches of {args.batch_size}…")

    total_indexed = 0
    for start in range(0, len(all_docs), args.batch_size):
        batch = [Document(**d) for d in all_docs[start : start + args.batch_size]]
        results = search_svc.index_documents(batch)
        succeeded = sum(1 for r in results if r.succeeded)
        failed = len(batch) - succeeded
        total_indexed += succeeded
        print(f"  Batch {start // args.batch_size + 1}: {succeeded} indexed, {failed} failed")

    print(f"\nDone. Total indexed: {total_indexed} / {len(all_docs)}")


if __name__ == "__main__":
    main()
