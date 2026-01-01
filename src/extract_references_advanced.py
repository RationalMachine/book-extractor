#!/usr/bin/env python3
"""
Advanced Reference Extractor with NLP and ISBN Support

This script uses:
- pdfplumber/pymupdf for better PDF text extraction
- NLP-based text sanitization to fix concatenated words
- ISBN lookup and metadata enrichment
- ISBN-based deduplication

Usage:
    python extract_references_advanced.py <input_pdf> <output_csv> [options]
"""

import argparse
import csv
import re
import sys
import time
import urllib.parse
from pathlib import Path

# Try to import advanced libraries
try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False
    print("Warning: pdfplumber not available, falling back to PyPDF2")

try:
    import fitz  # pymupdf
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False
    print("Warning: pymupdf not available")

try:
    from textblob import TextBlob
    TEXTBLOB_AVAILABLE = True
except ImportError:
    TEXTBLOB_AVAILABLE = False
    print("Warning: textblob not available, NLP features disabled")

import PyPDF2
import requests


# ============================================================================
# NLP TEXT SANITIZATION
# ============================================================================

def fix_with_nlp(text):
    """
    Use NLP to fix concatenated words and spelling issues.
    """
    if not TEXTBLOB_AVAILABLE:
        return text

    try:
        # Use TextBlob for spell checking and word segmentation
        blob = TextBlob(text)

        # Get corrected text
        corrected = blob.correct()

        # Convert back to string
        return str(corrected)
    except:
        # If NLP fails, return original
        return text


def smart_word_split(text):
    """
    Intelligently split concatenated words while preserving proper nouns.
    """
    if not text:
        return text

    # Common English words that should be separate
    common_words = {
        'and', 'of', 'the', 'in', 'on', 'for', 'with', 'from', 'to', 'at',
        'or', 'by', 'an', 'as', 'is', 'it', 'be', 'are', 'was', 'were'
    }

    # First pass: Add spaces before capitals after lowercase
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)

    # Second pass: Split common words that are concatenated
    for word in common_words:
        # Pattern: word followed by capital (e.g., "andThe" -> "and The")
        text = re.sub(rf'([a-z])({word})([A-Z])', r'\1 \2 \3', text)
        # Pattern: lowercase followed by word followed by lowercase
        text = re.sub(rf'([a-z])({word})([a-z])', r'\1 \2 \3', text)

    # Use NLP if available for final cleanup
    if TEXTBLOB_AVAILABLE:
        text = fix_with_nlp(text)

    # Normalize spaces
    text = re.sub(r'\s+', ' ', text).strip()

    return text


# ============================================================================
# ADVANCED PDF EXTRACTION
# ============================================================================

def extract_with_pdfplumber(pdf_path):
    """
    Extract text using pdfplumber (better layout preservation).
    """
    if not PDFPLUMBER_AVAILABLE:
        return None

    text = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        return text
    except Exception as e:
        print(f"  pdfplumber extraction failed: {e}")
        return None


def extract_with_pymupdf(pdf_path):
    """
    Extract text using pymupdf/fitz (fast and accurate).
    """
    if not PYMUPDF_AVAILABLE:
        return None

    text = ""
    try:
        doc = fitz.open(pdf_path)
        for page in doc:
            text += page.get_text() + "\n"
        doc.close()
        return text
    except Exception as e:
        print(f"  pymupdf extraction failed: {e}")
        return None


def extract_with_pypdf2(pdf_path):
    """
    Fallback: Extract text using PyPDF2.
    """
    text = ""
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            for page in reader.pages:
                text += page.extract_text() + "\n"
        return text
    except Exception as e:
        print(f"  PyPDF2 extraction failed: {e}")
        return None


def extract_text_from_pdf(pdf_path, method='auto'):
    """
    Extract text from PDF using the best available method.

    Methods:
    - 'auto': Try pymupdf, then pdfplumber, then pypdf2
    - 'pymupdf': Use pymupdf only
    - 'pdfplumber': Use pdfplumber only
    - 'pypdf2': Use pypdf2 only
    """
    print(f"Extracting text from PDF (method: {method})...")

    if method == 'auto':
        # Try pymupdf first (fastest and most accurate)
        text = extract_with_pymupdf(pdf_path)
        if text and len(text) > 1000:
            print(f"  ✓ Used pymupdf: {len(text)} characters")
            return text

        # Try pdfplumber
        text = extract_with_pdfplumber(pdf_path)
        if text and len(text) > 1000:
            print(f"  ✓ Used pdfplumber: {len(text)} characters")
            return text

        # Fallback to PyPDF2
        text = extract_with_pypdf2(pdf_path)
        if text:
            print(f"  ✓ Used PyPDF2: {len(text)} characters")
            return text

    elif method == 'pymupdf':
        text = extract_with_pymupdf(pdf_path)
        if text:
            return text
    elif method == 'pdfplumber':
        text = extract_with_pdfplumber(pdf_path)
        if text:
            return text
    elif method == 'pypdf2':
        text = extract_with_pypdf2(pdf_path)
        if text:
            return text

    raise Exception("All PDF extraction methods failed")


# ============================================================================
# ISBN LOOKUP AND METADATA ENRICHMENT
# ============================================================================

def search_open_library_with_isbn(title, author=""):
    """
    Search Open Library and get ISBN and full metadata.
    """
    query = f'{title} {author}'.strip()
    encoded_query = urllib.parse.quote(query)

    url = f'https://openlibrary.org/search.json?q={encoded_query}&limit=1&fields=title,author_name,key,isbn,first_publish_year,cover_i'

    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()

            if data.get('docs') and len(data['docs']) > 0:
                book = data['docs'][0]

                return {
                    'title': book.get('title', ''),
                    'authors': book.get('author_name', []),
                    'isbn': book.get('isbn', [''])[0] if book.get('isbn') else '',
                    'year': book.get('first_publish_year', ''),
                    'cover_id': book.get('cover_i', ''),
                    'cover_url': f"https://covers.openlibrary.org/b/id/{book.get('cover_i', '')}-M.jpg" if book.get('cover_i') else ''
                }
    except Exception as e:
        pass

    return None


def search_google_books_with_isbn(title, author=""):
    """
    Search Google Books and get ISBN and full metadata.
    """
    query = f'{title} {author}'.strip()
    encoded_query = urllib.parse.quote(query)

    url = f'https://www.googleapis.com/books/v1/volumes?q={encoded_query}&maxResults=1&printType=books'

    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()

            if data.get('items') and len(data['items']) > 0:
                book = data['items'][0]['volumeInfo']

                # Get ISBN (try ISBN_13 first, then ISBN_10)
                industry_identifiers = book.get('industryIdentifiers', [])
                isbn = ''
                for id_obj in industry_identifiers:
                    if id_obj.get('type') == 'ISBN_13':
                        isbn = id_obj.get('identifier', '')
                        break
                    elif id_obj.get('type') == 'ISBN_10' and not isbn:
                        isbn = id_obj.get('identifier', '')

                return {
                    'title': book.get('title', ''),
                    'authors': book.get('authors', []),
                    'isbn': isbn,
                    'year': book.get('publishedDate', '')[:4] if book.get('publishedDate') else '',
                    'cover_url': book.get('imageLinks', {}).get('thumbnail', ''),
                    'description': book.get('description', '')[:500] if book.get('description') else ''
                }
    except Exception as e:
        pass

    return None


# ============================================================================
# REFERENCE EXTRACTION WITH ENRICHMENT
# ============================================================================

def extract_references_from_text(pdf_text):
    """
    Extract references from PDF text (same logic as before).
    """
    references = []
    lines = pdf_text.split('\n')

    # Detect spaced-out text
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

    # Use spaced extraction if needed
    if total_lines > 0 and (spaced_count / total_lines) > 0.3:
        return extract_from_spaced_text(pdf_text)

    return extract_from_standard_text(pdf_text)


def extract_from_spaced_text(pdf_text):
    """
    Extract from spaced-out text (Tharoor-style).
    """
    # Import the fix_spaced_text function
    def fix_spaced_text(text):
        no_space = re.sub(r'\s+', '', text)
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


def extract_from_standard_text(pdf_text):
    """
    Extract from standard formatted bibliography (Author, Title: Subtitle, City: Publisher, Year).
    Handles multi-line entries.
    """
    references = []
    lines = pdf_text.split('\n')

    i = 0
    while i < len(lines):
        line = lines[i].strip()

        # Skip headers and empty lines
        if not line or 'BIBLIOGRAPHY' in line or 'BOOKS' in line:
            i += 1
            continue

        # Check if line starts with author pattern (Lastname, Firstname)
        # Examples: "Abbas, Khwaja Ahmad", "Adeney, Katharine"
        author_match = re.match(r'^([A-Z][a-z]+),\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)', line)

        if author_match:
            author = f"{author_match.group(1)} {author_match.group(2)}".strip()

            # Get rest of the line after author name
            rest_of_line = line[author_match.end():].strip()

            # Collect the full entry (may span multiple lines)
            full_entry = rest_of_line
            j = i + 1

            # Continue collecting until we hit another author or end
            while j < len(lines):
                next_line = lines[j].strip()

                # Stop if empty line or next author
                if not next_line:
                    break

                # Check if next line starts with a new author
                if re.match(r'^([A-Z][a-z]+),\s+([A-Z][a-z])', next_line):
                    # But check if it's a continuation (like "_____" for same author)
                    if not next_line.startswith('_____'):
                        break

                full_entry += ' ' + next_line
                j += 1

            # Parse the entry to extract title
            # Remove publisher info (pattern: "City: Publisher, Year")
            pub_match = re.search(r',\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*:\s*[^,]+\s*,\s*\d{4})', full_entry)

            if pub_match:
                title = full_entry[:pub_match.start()].strip()
            else:
                # Fallback: remove year at the end
                title = re.sub(r',\s*\d{4}\s*$', '', full_entry).strip()

            # Clean up title
            # Remove trailing commas, colons
            title = re.sub(r'[,;:]\s*$', '', title)

            # Skip if title is too short (just author name repeated)
            if len(title) > 10:
                references.append({
                    'Title': title,
                    'Author': author,
                    'Type': 'Book'
                })

            i = j
        else:
            i += 1

    return references


# ============================================================================
# MAIN FUNCTION
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='Advanced reference extractor with NLP and ISBN support'
    )
    parser.add_argument('input_pdf', help='Input PDF file path')
    parser.add_argument('output_csv', help='Output CSV file path')
    parser.add_argument('--method', choices=['auto', 'pymupdf', 'pdfplumber', 'pypdf2'],
                       default='auto', help='PDF extraction method')
    parser.add_argument('--nlp', action='store_true',
                       help='Enable NLP-based text sanitization')
    parser.add_argument('--isbn', action='store_true',
                       help='Enable ISBN lookup and metadata enrichment')
    parser.add_argument('--limit', type=int, default=None,
                       help='Limit ISBN lookup to N entries')
    parser.add_argument('--api', choices=['openlibrary', 'google', 'both'],
                       default='openlibrary', help='API for ISBN lookup')

    args = parser.parse_args()

    print("="*60)
    print("Advanced Reference Extractor")
    print("="*60)
    print(f"\nInput: {args.input_pdf}")
    print(f"Output: {args.output_csv}")
    print(f"PDF Method: {args.method}")
    print(f"NLP Sanitization: {'Enabled' if args.nlp else 'Disabled'}")
    print(f"ISBN Lookup: {'Enabled' if args.isbn else 'Disabled'}")

    # Extract text
    try:
        pdf_text = extract_text_from_pdf(args.input_pdf, args.method)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

    # Extract references
    print("\nExtracting references...")
    references = extract_references_from_text(pdf_text)
    print(f"  ✓ Found {len(references)} references")

    # Apply NLP sanitization if enabled
    if args.nlp:
        print("\nApplying NLP text sanitization...")
        for ref in references:
            ref['Title'] = smart_word_split(ref.get('Title', ''))
            ref['Author'] = smart_word_split(ref.get('Author', ''))
        print(f"  ✓ Sanitized {len(references)} references")

    # ISBN lookup if enabled
    if args.isbn:
        print(f"\nLooking up ISBNs and metadata (using {args.api})...")
        limit = args.limit if args.limit else len(references)

        enriched = 0
        for i, ref in enumerate(references[:limit]):
            title = ref.get('Title', '')[:60]
            print(f"  [{i+1}/{limit}] {title}...", end=' ')

            metadata = None
            if args.api in ['openlibrary', 'both']:
                metadata = search_open_library_with_isbn(
                    ref.get('Title', ''),
                    ref.get('Author', '')
                )

            if not metadata and args.api in ['google', 'both']:
                metadata = search_google_books_with_isbn(
                    ref.get('Title', ''),
                    ref.get('Author', '')
                )

            if metadata:
                ref['ISBN'] = metadata.get('isbn', '')
                ref['Year'] = metadata.get('year', '')
                ref['Cover_URL'] = metadata.get('cover_url', '')
                enriched += 1
                print(f"✓ (ISBN: {ref['ISBN']})")
            else:
                print("✗")

            time.sleep(0.3)  # Rate limiting

        print(f"  ✓ Enriched {enriched} references with ISBN/metadata")

    # Write to CSV
    print(f"\nWriting to {args.output_csv}...")

    output_path = Path(args.output_csv)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Determine fieldnames based on what we have
    fieldnames = ['Title', 'Author', 'Type']
    if args.isbn and any('ISBN' in ref for ref in references):
        fieldnames.extend(['ISBN', 'Year', 'Cover_URL'])

    with open(args.output_csv, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(references)

    print(f"  ✓ Wrote {len(references)} references")

    print("\n" + "="*60)
    print("✓ Done!")
    print("="*60)


if __name__ == "__main__":
    main()
