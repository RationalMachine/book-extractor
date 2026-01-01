#!/usr/bin/env python3
"""
Migrate existing CSV files to SQLite database.

This script imports all cleaned CSV files from data/processed/
into the SQLite database with proper source tracking.
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.database import ReferenceDatabase


def main():
    """Migrate all CSV files to SQLite database."""

    print("=" * 60)
    print("CSV to SQLite Migration")
    print("=" * 60)

    # Initialize database
    db = ReferenceDatabase()

    with db:
        # Create schema
        print("\nStep 1: Creating database schema...")
        db.create_schema()

        # Define CSV files to import
        csv_files = [
            {
                'path': 'data/processed/nastik_references.csv',
                'name': 'Nastik: Why I Am Not an Atheist',
                'description': 'References from Nastik by Shashi Tharoor'
            },
            {
                'path': 'data/processed/babur_references.csv',
                'name': 'Babur: The Chessboard King',
                'description': 'References from Babur by Shashi Tharoor'
            },
            {
                'path': 'data/processed/tharoor_references.csv',
                'name': 'The Battle of Belonging',
                'description': 'References from The Battle of Belonging by Shashi Tharoor'
            }
        ]

        # Import each CSV file
        print("\nStep 2: Importing CSV files...")
        total_imported = 0

        for csv_info in csv_files:
            csv_path = Path(csv_info['path'])
            if not csv_path.exists():
                print(f"  ⚠ Warning: {csv_path} not found, skipping...")
                continue

            print(f"\n  📄 Processing: {csv_info['name']}")
            print(f"     File: {csv_path}")

            try:
                # Add source and import
                source_id = db.add_source(
                    name=csv_info['name'],
                    file_path=str(csv_path),
                    description=csv_info['description']
                )

                count = db.import_from_csv(csv_path, source_id=source_id)
                total_imported += count

            except Exception as e:
                print(f"  ✗ Error importing {csv_info['name']}: {e}")
                import traceback
                traceback.print_exc()

        # Show statistics
        print("\nStep 3: Migration complete!")
        print(f"  ✓ Total books imported: {total_imported}")

        stats = db.get_statistics()
        print(f"\n📊 Database Statistics:")
        print(f"  Total Books: {stats['total_books']}")
        print(f"  Total Authors: {stats['total_authors']}")
        print(f"  Total Sources: {stats['total_sources']}")
        print(f"  Books with ISBN: {stats['books_with_isbn']}")
        print(f"  Books with Year: {stats['books_with_year']}")

        print("\n📚 Sources:")
        for source in stats['sources']:
            print(f"  - {source['name']}: {source['book_count']} books")

        # Export to JSON
        print("\nStep 4: Exporting to JSON...")
        json_path = db.export_to_json('data/database/export.json')

        print("\n" + "=" * 60)
        print("✓ Migration Complete!")
        print("=" * 60)
        print(f"\nDatabase location: {db.db_path}")
        print(f"JSON export: {json_path}")


if __name__ == '__main__':
    main()
