#!/usr/bin/env python3
"""
Deduplicate CSV references using ISBN matching.

ISBN-based deduplication is much more reliable than string matching
since ISBN uniquely identifies a book regardless of formatting differences.
"""

import csv
import sys
from pathlib import Path


def deduplicate_by_isbn(input_csv, output_csv):
    """
    Remove duplicate references based on ISBN.
    Keeps the first occurrence of each ISBN.
    """
    references = []
    seen_isbns = set()

    with open(input_csv, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)

        for row in reader:
            isbn = row.get('ISBN', '').strip()

            # Skip if we've seen this ISBN
            if isbn and isbn in seen_isbns:
                continue

            if isbn:
                seen_isbns.add(isbn)

            references.append(row)

    # Write deduplicated CSV
    with open(output_csv, 'w', newline='', encoding='utf-8') as f:
        fieldnames = references[0].keys() if references else ['Title', 'Author', 'Type']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(references)

    print(f"✓ Deduplicated: {len(references)} unique references")
    print(f"  ISBNs found: {len(seen_isbns)}")
    print(f"  Saved to: {output_csv}")


def deduplicate_by_title_author(input_csv, output_csv):
    """
    Fallback: Deduplicate by title and author combination.
    Uses normalized string matching.
    """
    import re

    def normalize(text):
        """Normalize text for comparison."""
        if not text:
            return ''
        text = text.lower()
        text = re.sub(r'[^\w\s]', '', text)  # Remove punctuation
        text = re.sub(r'\s+', ' ', text)  # Normalize spaces
        return text.strip()

    references = []
    seen = set()

    with open(input_csv, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)

        for row in reader:
            title = normalize(row.get('Title', ''))
            author = normalize(row.get('Author', ''))

            # Create a key for deduplication
            key = f"{title}|{author}"

            if key in seen:
                continue

            seen.add(key)
            references.append(row)

    # Write deduplicated CSV
    with open(output_csv, 'w', newline='', encoding='utf-8') as f:
        fieldnames = references[0].keys() if references else ['Title', 'Author', 'Type']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(references)

    print(f"✓ Deduplicated: {len(references)} unique references")
    print(f"  (Used title/author matching)")
    print(f"  Saved to: {output_csv}")


def main():
    if len(sys.argv) < 3:
        print("Usage: python deduplicate_by_isbn.py <input_csv> <output_csv> [--method isbn|title]")
        print("\nExamples:")
        print("  # Deduplicate using ISBN (recommended)")
        print("  python deduplicate_by_isbn.py references.csv references_dedup.csv")
        print("\n  # Deduplicate using title/author (fallback)")
        print("  python deduplicate_by_isbn.py references.csv references_dedup.csv --method title")
        sys.exit(1)

    input_csv = sys.argv[1]
    output_csv = sys.argv[2]
    method = sys.argv[3] if len(sys.argv) > 3 else 'isbn'

    print("="*60)
    print("Reference Deduplication")
    print("="*60)
    print(f"\nInput: {input_csv}")
    print(f"Output: {output_csv}")
    print(f"Method: {method}")

    # Check if CSV has ISBN column
    has_isbn = False
    with open(input_csv, 'r', encoding='utf-8') as f:
        first_line = f.readline()
        if 'ISBN' in first_line or 'isbn' in first_line:
            has_isbn = True

    if method == 'isbn' and has_isbn:
        print("\nDeduplicating by ISBN...")
        deduplicate_by_isbn(input_csv, output_csv)
    else:
        print("\nDeduplicating by title/author...")
        deduplicate_by_title_author(input_csv, output_csv)

    print("\n" + "="*60)
    print("✓ Done!")
    print("="*60)


if __name__ == "__main__":
    main()
