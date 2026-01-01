#!/usr/bin/env python3
"""
Main Reference Extractor with Automatic Cleanup

This is the primary script for extracting references from PDFs.
It automatically detects PDF format, extracts references, and cleans the data.
"""

import argparse
import csv
import sys
from pathlib import Path

# Import from our modules
from .utils import (
    extract_text_from_pdf,
    fix_word_boundaries,
    search_open_library,
    search_google_books,
    rate_limit_delay
)
from .cleaners import clean_references
from .database import ReferenceDatabase


def extract_references_from_standard_text(pdf_text):
    """
    Extract references from standard formatted text.
    """
    references = []
    lines = pdf_text.split('\n')

    for line in lines:
        # Remove numbering
        line = re.sub(r'^\d+\.\s*', '', line.strip())

        if not line:
            continue

        # Pattern: Author - Title
        if ' - ' in line:
            parts = line.split(' - ', 1)
            author_part = parts[0].strip()
            title_part = parts[1].strip()

            if author_part.lower() in ['book', 'article', 'paper']:
                author = ""
            else:
                author = author_part

            references.append({
                'Title': title_part,
                'Author': author,
                'Type': 'Book'
            })

    return references


def extract_references_from_spaced_text(pdf_text):
    """
    Extract references from spaced-out text (like Tharoor bibliography).
    """
    import re

    def fix_spaced_text(line):
        no_space = re.sub(r'\s+', '', line)
        with_spaces = re.sub(r'([a-z])([A-Z])', r'\1 \2', no_space)
        with_spaces = re.sub(r'([.,])([A-Z])', r'\1 \2', with_spaces)
        with_spaces = re.sub(r'([)])([A-Z])', r'\1 \2', with_spaces)
        with_spaces = re.sub(r'([a-z])([(])', r'\1 \2', with_spaces)
        with_spaces = re.sub(r'([a-z])and([A-Z])', r'\1 and \2', with_spaces)
        with_spaces = re.sub(r'\s+', ' ', with_spaces)
        return with_spaces.strip()

    references = []
    lines = [fix_spaced_text(line.strip()) for line in pdf_text.split('\n') if line.strip()]
    lines = [l for l in lines if 'BIBLIOGRAPHY' not in l and 'BOOKS' not in l]

    i = 0
    while i < len(lines):
        line = lines[i]

        author_match = re.match(r'^([A-Z][a-z]+,\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*(?:\s+and\s+[A-Z][a-z]+,\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)?)', line)

        if author_match:
            author = author_match.group(1).strip()
            rest_of_line = line[author_match.end():].strip()

            full_entry = rest_of_line
            j = i + 1

            while j < len(lines):
                next_line = lines[j]
                if re.match(r'^[A-Z][a-z]+,\s*[A-Z][a-z]+', next_line):
                    break
                full_entry += ' ' + next_line
                if re.search(r',\s*\d{4}', full_entry):
                    break
                j += 1

            pub_match = re.search(r',\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*:\s*[^,]+\s*,\s*\d{4})', full_entry)

            if pub_match:
                title = full_entry[:pub_match.start()].strip()
            else:
                title = re.sub(r',\s*\d{4}\s*\.\s*$', '', full_entry).strip()
                title = re.sub(r',\s*\d{4}\s*$', '', title).strip()

            title = re.sub(r'^,\s*', '', title)
            title = re.sub(r'\s+', ' ', title)

            if title and len(title) > 10:
                references.append({
                    'Title': title,
                    'Author': author,
                    'Type': 'Book'
                })

            i = j
        else:
            i += 1

    return references


def extract_references_from_text(pdf_text):
    """
    Extract references from PDF text with automatic format detection.
    """
    # Detect if this is spaced-out text
    lines = pdf_text.split('\n')
    spaced_count = 0
    total_lines = 0

    for line in lines[:50]:
        if line.strip():
            total_lines += 1
            words = line.split()
            if words and len(words) > 5:
                avg_len = sum(len(w) for w in words) / len(words)
                if avg_len < 2:
                    spaced_count += 1

    # If more than 30% spaced, use spaced extraction
    if total_lines > 0 and (spaced_count / total_lines) > 0.3:
        return extract_references_from_spaced_text(pdf_text)

    return extract_references_from_standard_text(pdf_text)


def main():
    parser = argparse.ArgumentParser(
        description='Extract references from PDF with automatic cleanup'
    )
    parser.add_argument('input_pdf', help='Input PDF file path')
    parser.add_argument('source_name', help='Source name (e.g., "Book Title by Author")')
    parser.add_argument('--output-csv', help='Also export to CSV file (optional)')
    parser.add_argument('--no-cleanup', action='store_true', help='Skip automatic cleanup')
    parser.add_argument('--lookup-metadata', action='store_true', help='Enable online metadata lookup')
    parser.add_argument('--limit', type=int, default=None, help='Limit metadata lookup to N entries')
    parser.add_argument('--api', choices=['openlibrary', 'google', 'both'], default='openlibrary')

    args = parser.parse_args()

    print("="*60)
    print("Reference Extractor with SQLite Database")
    print("="*60)
    print(f"\nInput PDF: {args.input_pdf}")
    print(f"Source Name: {args.source_name}")
    print(f"\nOptions:")
    print(f"  - Cleanup: {'Disabled' if args.no_cleanup else 'Enabled'}")
    print(f"  - Metadata lookup: {'Enabled' if args.lookup_metadata else 'Disabled'}")

    # Extract text from PDF
    print("\nStep 1: Extracting text from PDF...")
    try:
        pdf_text = extract_text_from_pdf(args.input_pdf)
        print(f"  ✓ Extracted {len(pdf_text)} characters")
    except Exception as e:
        print(f"  ✗ Error: {e}")
        sys.exit(1)

    # Extract references
    print("\nStep 2: Parsing references...")
    try:
        references = extract_references_from_text(pdf_text)
        print(f"  ✓ Found {len(references)} references")
    except Exception as e:
        print(f"  ✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # Apply cleanup
    if not args.no_cleanup:
        print("\nStep 3: Cleaning references...")
        references = clean_references(references)
        print(f"  ✓ Cleaned {len(references)} references")

    # Optional: Metadata lookup
    if args.lookup_metadata:
        print(f"\nStep 4: Looking up metadata (using {args.api})...")
        fixed_count = 0

        limit = args.limit if args.limit else len(references)

        for i, ref in enumerate(references[:limit]):
            title = ref.get('Title', '')[:60]
            if len(title) == 60:
                title += "..."

            print(f"  [{i+1}/{limit}] {title}", end='')

            original_title = ref.get('Title', '')

            # Try to find metadata
            metadata = None
            if args.api in ['openlibrary', 'both']:
                metadata = search_open_library(ref.get('Title', ''), ref.get('Author', ''))

            if not metadata and args.api in ['google', 'both']:
                metadata = search_google_books(ref.get('Title', ''), ref.get('Author', ''))

            if metadata:
                if metadata['title'] and len(metadata['title']) > len(original_title):
                    ref['Title'] = metadata['title']
                if metadata['authors'] and not ref.get('Author'):
                    ref['Author'] = ' & '.join(metadata['authors'])
                # Store additional metadata
                ref['isbn'] = metadata.get('isbn')
                ref['year'] = metadata.get('year')
                ref['cover_url'] = metadata.get('cover_url')
                print(f" ✓")
                fixed_count += 1
            else:
                print(f" -")

            rate_limit_delay()

        if limit < len(references):
            print(f"  (Skipped {len(references) - limit} entries)")

        print(f"  ✓ Fixed {fixed_count} entries")

    # Save to SQLite database
    print(f"\nStep 5: Saving to SQLite database...")
    try:
        db = ReferenceDatabase()
        with db:
            # Add source
            source_id = db.add_source(
                name=args.source_name,
                file_path=args.input_pdf,
                description=f"Extracted from {Path(args.input_pdf).name}"
            )

            # Add books to database
            for ref in references:
                db.add_book(
                    title=ref.get('Title', ''),
                    author=ref.get('Author', '') if ref.get('Author', '').strip() else None,
                    book_type=ref.get('Type', 'Book'),
                    isbn=ref.get('isbn'),
                    year=ref.get('year'),
                    cover_url=ref.get('cover_url'),
                    source_id=source_id
                )

        print(f"  ✓ Successfully saved {len(references)} references to database")

    except Exception as e:
        print(f"  ✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # Optional: Export to CSV
    if args.output_csv:
        print(f"\nStep 6: Exporting to CSV...")
        try:
            output_path = Path(__file__).parent.parent / 'data' / 'processed' / args.output_csv
            output_path.parent.mkdir(parents=True, exist_ok=True)

            with open(output_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=['Title', 'Author', 'Type'])
                writer.writeheader()
                writer.writerows(references)

            print(f"  ✓ Successfully exported {len(references)} references to {args.output_csv}")
        except Exception as e:
            print(f"  ✗ Error: {e}")
            sys.exit(1)

    print("\n" + "="*60)
    print("✓ Done!")
    print("="*60)
    print(f"\nDatabase location: {db.db_path}")
    print(f"Total books in database: {db.get_statistics()['total_books']}")


if __name__ == "__main__":
    import re
    main()
