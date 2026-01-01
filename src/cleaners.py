"""
Text cleaning utilities for reference data.

Functions to clean up word boundaries, remove publisher info,
and sanitize extracted text.
"""

import re
from .utils import smart_word_split, remove_publisher_info, remove_trailing_junk


def clean_reference(ref):
    """
    Apply all cleanup functions to a single reference.

    Args:
        ref: dict with 'Title', 'Author', 'Type' keys

    Returns:
        Cleaned reference dict or None if title is empty
    """
    # Clean title
    title = ref.get('Title', '')
    author = ref.get('Author', '')

    # Remove publisher info first
    title = remove_publisher_info(title)

    # Fix word boundaries
    title = smart_word_split(title)
    author = smart_word_split(author)

    # Remove trailing junk from title
    title = remove_trailing_junk(title)

    # Update reference
    ref['Title'] = title
    ref['Author'] = author

    # Only keep if we have a title
    return ref if title else None


def clean_references(references):
    """
    Clean a list of references.

    Args:
        references: list of reference dicts

    Returns:
        List of cleaned reference dicts
    """
    cleaned = []
    for ref in references:
        cleaned_ref = clean_reference(ref)
        if cleaned_ref:
            cleaned.append(cleaned_ref)
    return cleaned


def clean_csv_file(input_path, output_path):
    """
    Clean a CSV file of references.

    Args:
        input_path: Path to input CSV
        output_path: Path to output CSV
    """
    import csv

    references = []

    with open(input_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            cleaned = clean_reference(row)
            if cleaned:
                references.append(cleaned)

    # Write cleaned CSV
    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        fieldnames = ['Title', 'Author', 'Type']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(references)

    return len(references)


def fix_word_boundaries_in_text(text):
    """
    Fix word boundaries in raw text (e.g., from spaced PDFs).

    Args:
        text: Raw text with potential word boundary issues

    Returns:
        Text with fixed word boundaries
    """
    # Remove all spaces and reconstruct word boundaries
    no_space = re.sub(r'\s+', '', text)

    # Add space before capital letters that follow lowercase
    with_spaces = re.sub(r'([a-z])([A-Z])', r'\1 \2', no_space)

    # Fix common patterns
    with_spaces = re.sub(r'([.,])([A-Z])', r'\1 \2', with_spaces)
    with_spaces = re.sub(r'([)])([A-Z])', r'\1 \2', with_spaces)
    with_spaces = re.sub(r'([a-z])([(])', r'\1 \2', with_spaces)
    with_spaces = re.sub(r'([a-z])and([A-Z])', r'\1 and \2', with_spaces)

    # Normalize spaces
    with_spaces = re.sub(r'\s+', ' ', with_spaces).strip()

    return with_spaces
