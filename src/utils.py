"""
Utility functions for metadata fetching, text cleaning, and PDF extraction.

Shared helpers used across multiple extraction scripts.
"""

import re
import time
import urllib.parse

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

try:
    import PyPDF2
    PYPDF2_AVAILABLE = True
except ImportError:
    PYPDF2_AVAILABLE = False

try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False

try:
    import fitz  # pymupdf
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

try:
    from textblob import TextBlob
    TEXTBLOB_AVAILABLE = True
except ImportError:
    TEXTBLOB_AVAILABLE = False


# ============================================================================
# METADATA LOOKUP FUNCTIONS
# ============================================================================

def search_open_library(title, author="", isbn=False):
    """
    Search Open Library API for book metadata.

    Args:
        title: Book title
        author: Optional author name
        isbn: If True, fetch ISBN and other metadata

    Returns:
        dict with metadata if found, None otherwise
    """
    if not REQUESTS_AVAILABLE:
        return None

    query = f'{title} {author}'.strip()
    encoded_query = urllib.parse.quote(query)

    # Build fields based on what we need
    if isbn:
        fields = 'title,author_name,key,isbn,first_publish_year,cover_i'
    else:
        fields = 'title,author_name,key'

    url = f'https://openlibrary.org/search.json?q={encoded_query}&limit=1&fields={fields}'

    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()

            if data.get('docs') and len(data['docs']) > 0:
                book = data['docs'][0]

                result = {
                    'title': book.get('title', ''),
                    'authors': book.get('author_name', [])
                }

                if isbn:
                    result['isbn'] = book.get('isbn', [''])[0] if book.get('isbn') else ''
                    result['year'] = book.get('first_publish_year', '')
                    result['cover_id'] = book.get('cover_i', '')
                    result['cover_url'] = f"https://covers.openlibrary.org/b/id/{book.get('cover_i', '')}-M.jpg" if book.get('cover_i') else ''

                return result
    except Exception:
        pass

    return None


def search_google_books(title, author="", isbn=False):
    """
    Search Google Books API for book metadata.

    Args:
        title: Book title
        author: Optional author name
        isbn: If True, fetch ISBN and other metadata

    Returns:
        dict with metadata if found, None otherwise
    """
    if not REQUESTS_AVAILABLE:
        return None

    query = f'{title} {author}'.strip()
    encoded_query = urllib.parse.quote(query)

    url = f'https://www.googleapis.com/books/v1/volumes?q={encoded_query}&maxResults=1&printType=books'

    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()

            if data.get('items') and len(data['items']) > 0:
                book = data['items'][0]['volumeInfo']

                result = {
                    'title': book.get('title', ''),
                    'authors': book.get('authors', [])
                }

                if isbn:
                    # Get ISBN (try ISBN_13 first, then ISBN_10)
                    industry_identifiers = book.get('industryIdentifiers', [])
                    isbn_found = ''
                    for id_obj in industry_identifiers:
                        if id_obj.get('type') == 'ISBN_13':
                            isbn_found = id_obj.get('identifier', '')
                            break
                        elif id_obj.get('type') == 'ISBN_10' and not isbn_found:
                            isbn_found = id_obj.get('identifier', '')

                    result['isbn'] = isbn_found
                    result['year'] = book.get('publishedDate', '')[:4] if book.get('publishedDate') else ''
                    result['cover_url'] = book.get('imageLinks', {}).get('thumbnail', '')

                return result
    except Exception:
        pass

    return None


# ============================================================================
# TEXT CLEANING FUNCTIONS
# ============================================================================

def fix_word_boundaries(text):
    """
    Fix word boundaries in text where words are concatenated.
    """
    if not text:
        return text

    # Add space before capital letters after lowercase
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)

    # Fix common concatenated words (apply multiple times for chains)
    for _ in range(3):
        text = re.sub(r'([a-z])and([A-Z])', r'\1 and \2', text)
        text = re.sub(r'([a-z])of([A-Z])', r'\1 of \2', text)
        text = re.sub(r'([a-z])the([A-Z])', r'\1 the \2', text)
        text = re.sub(r'([a-z])in([A-Z])', r'\1 in \2', text)
        text = re.sub(r'([a-z])on([A-Z])', r'\1 on \2', text)
        text = re.sub(r'([a-z])for([A-Z])', r'\1 for \2', text)
        text = re.sub(r'([a-z])with([A-Z])', r'\1 with \2', text)
        text = re.sub(r'([a-z])from([A-Z])', r'\1 from \2', text)
        text = re.sub(r'([a-z])to([A-Z])', r'\1 to \2', text)
        text = re.sub(r'([a-z])at([A-Z])', r'\1 at \2', text)
        text = re.sub(r'([a-z])or([A-Z])', r'\1 or \2', text)
        text = re.sub(r'([a-z])by([A-Z])', r'\1 by \2', text)

    # Clean up multiple spaces
    text = re.sub(r'\s+', ' ', text).strip()

    return text


def remove_publisher_info(title):
    """
    Remove publisher information from title field.
    """
    if not title:
        return title

    # Remove patterns like: "London: Verso Books, 1983"
    title = re.sub(r',\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*:\s*[^,]+,\s*\d{4}.*$', '', title)
    title = re.sub(r':\s*[A-Z][a-z]+.*$', '', title)
    title = re.sub(r',\s*\d{4}.*$', '', title)

    # Remove entries that are just publisher info
    if title.startswith(':') or re.match(r'^[A-Z][a-z]+:\s*$', title):
        return ''

    return title.strip()


def remove_trailing_junk(title):
    """
    Remove trailing junk like "andthe" fragments.
    """
    if not title:
        return title

    # Remove trailing fragments
    title = re.sub(r'\s+(and|of|the|in|on|for|with|from|to|at|or|by)$', '', title)

    return title.strip()


def fix_with_nlp(text):
    """
    Use NLP to fix concatenated words and spelling issues.
    """
    if not TEXTBLOB_AVAILABLE:
        return text

    try:
        blob = TextBlob(text)
        corrected = blob.correct()
        return str(corrected)
    except:
        return text


def smart_word_split(text):
    """
    Intelligently split concatenated words while preserving proper nouns.
    """
    if not text:
        return text

    # Common English words
    common_words = {
        'and', 'of', 'the', 'in', 'on', 'for', 'with', 'from', 'to', 'at',
        'or', 'by', 'an', 'as'
    }

    # First pass: Add spaces before capitals after lowercase
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)

    # Second pass: Split common words
    for word in common_words:
        text = re.sub(rf'([a-z])({word})([A-Z])', r'\1 \2 \3', text)
        text = re.sub(rf'([a-z])({word})([a-z])', r'\1 \2 \3', text)

    # Use NLP if available
    if TEXTBLOB_AVAILABLE:
        text = fix_with_nlp(text)

    # Normalize spaces
    text = re.sub(r'\s+', ' ', text).strip()

    return text


# ============================================================================
# PDF EXTRACTION FUNCTIONS
# ============================================================================

def extract_with_pdfplumber(pdf_path):
    """Extract text using pdfplumber."""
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
    except Exception:
        return None


def extract_with_pymupdf(pdf_path):
    """Extract text using pymupdf/fitz."""
    if not PYMUPDF_AVAILABLE:
        return None

    text = ""
    try:
        doc = fitz.open(pdf_path)
        for page in doc:
            text += page.get_text() + "\n"
        doc.close()
        return text
    except Exception:
        return None


def extract_with_pypdf2(pdf_path):
    """Extract text using PyPDF2."""
    if not PYPDF2_AVAILABLE:
        return None

    text = ""
    try:
        with open(pdf_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            for page in reader.pages:
                text += page.extract_text() + "\n"
        return text
    except Exception:
        return None


def extract_text_from_pdf(pdf_path, method='auto'):
    """
    Extract text from PDF using the best available method.

    Args:
        pdf_path: Path to PDF file
        method: 'auto', 'pymupdf', 'pdfplumber', or 'pypdf2'

    Returns:
        Extracted text as string
    """
    if method == 'auto':
        # Try pymupdf first (fastest and most accurate)
        text = extract_with_pymupdf(pdf_path)
        if text and len(text) > 1000:
            return text

        # Try pdfplumber
        text = extract_with_pdfplumber(pdf_path)
        if text and len(text) > 1000:
            return text

        # Fallback to PyPDF2
        return extract_with_pypdf2(pdf_path)

    elif method == 'pymupdf':
        return extract_with_pymupdf(pdf_path)
    elif method == 'pdfplumber':
        return extract_with_pdfplumber(pdf_path)
    elif method == 'pypdf2':
        return extract_with_pypdf2(pdf_path)

    raise Exception("All PDF extraction methods failed")


def rate_limit_delay(seconds=0.5):
    """
    Add a delay for rate limiting when calling APIs.
    """
    time.sleep(seconds)
