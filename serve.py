#!/usr/bin/env python3
"""
Launch Datasette web interface for the book reference database.

This script starts a local web server with a faceted search interface
for browsing and querying the SQLite database.
"""

import subprocess
import sys
from pathlib import Path


def main():
    """Launch Datasette with the library database."""

    # Get database path
    project_root = Path(__file__).parent
    db_path = project_root / 'data' / 'database' / 'library.db'
    metadata_path = project_root / 'datasette-metadata.json'

    if not db_path.exists():
        print(f"Error: Database not found at {db_path}")
        print("\nPlease run the migration first:")
        print("  python src/migrate_to_sqlite.py")
        sys.exit(1)

    print("=" * 60)
    print("Starting Datasette Web Interface")
    print("=" * 60)
    print(f"\nDatabase: {db_path}")
    print(f"Metadata: {metadata_path}")
    print("\nStarting server at http://127.0.0.1:8001")
    print("Press Ctrl+C to stop the server")
    print("=" * 60)
    print()

    # Build datasette command
    cmd = [
        'datasette',
        'serve',
        str(db_path),
        '--metadata', str(metadata_path),
        '--port', '8001',
        '--reload'
    ]

    # Launch datasette
    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\n\nServer stopped.")
    except FileNotFoundError:
        print("\nError: Datasette not found.")
        print("Install it with: pip install datasette")
        sys.exit(1)


if __name__ == '__main__':
    main()
