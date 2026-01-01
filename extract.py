#!/usr/bin/env python3
"""
CLI wrapper for running the reference extractor from anywhere.

Usage:
    python extract.py <input_pdf> <output.csv> [options]

Examples:
    python extract.py "data/inbox/document.pdf" "output.csv"
    python extract.py "path/to/document.pdf" "output.csv" --lookup-metadata --limit 50
"""

import sys
import subprocess
from pathlib import Path

def main():
    if len(sys.argv) < 3:
        print("Usage: python extract.py <input_pdf> <source_name> [options]")
        print("\nExamples:")
        print("  python extract.py \"data/inbox/document.pdf\" \"Book Title by Author\"")
        print("  python extract.py \"path/to/document.pdf\" \"Book Title\" --lookup-metadata")
        print("  python extract.py \"path/to/document.pdf\" \"Book Title\" --output-csv output.csv")
        print("\nOptions:")
        print("  --output-csv FILE     Also export to CSV file (optional)")
        print("  --no-cleanup          Skip automatic cleanup")
        print("  --lookup-metadata     Enable online metadata lookup")
        print("  --limit N             Limit metadata lookup to N entries")
        print("  --api openlibrary|google|both  Choose API (default: openlibrary)")
        sys.exit(1)

    # Get input PDF path
    input_pdf = sys.argv[1]
    source_name = sys.argv[2]

    # Get the directory where this script is located
    project_root = Path(__file__).parent.resolve()

    # Change to project root to ensure imports work
    import os
    os.chdir(project_root)

    # Import and run the main function directly
    from src import main as extraction_module

    # Override sys.argv to pass arguments to main()
    sys.argv = ['extract.py'] + sys.argv[1:]

    try:
        extraction_module.main()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(1)

if __name__ == "__main__":
    main()

