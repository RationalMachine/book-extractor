#!/usr/bin/env python3
"""
SQLite Database Management for Book Reference System

This module handles all database operations including schema creation,
data insertion, querying, and export functionality.
"""

import sqlite3
import csv
import json
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from datetime import datetime


class ReferenceDatabase:
    """Manage SQLite database for book references."""

    def __init__(self, db_path: str = None):
        """
        Initialize database connection.

        Args:
            db_path: Path to SQLite database file. Defaults to data/database/library.db
        """
        if db_path is None:
            # Default to data/database/library.db
            project_root = Path(__file__).parent.parent
            db_path = project_root / 'data' / 'database' / 'library.db'

        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = None

    def connect(self):
        """Create database connection."""
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row  # Enable dict-like access
        return self.conn

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()

    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

    def create_schema(self):
        """
        Create database schema with books, authors, and sources tables.

        Schema:
        - sources: PDF documents (where references came from)
        - authors: Unique author information
        - books: Book references with foreign keys to authors and sources
        """
        cursor = self.conn.cursor()

        # Sources table - tracks which PDF a reference came from
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                file_path TEXT,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Authors table - unique authors (normalized)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS authors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                normalized_name TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Books table - main references
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                normalized_title TEXT NOT NULL,
                type TEXT DEFAULT 'Book',
                isbn TEXT,
                year INTEGER,
                cover_url TEXT,
                metadata_json TEXT,
                author_id INTEGER,
                source_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (author_id) REFERENCES authors(id) ON DELETE SET NULL
                FOREIGN KEY (source_id) REFERENCES sources(id) ON DELETE SET NULL
            )
        ''')

        # Create indexes for faster lookups
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_books_title
            ON books(normalized_title)
        ''')

        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_books_author
            ON books(author_id)
        ''')

        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_books_source
            ON books(source_id)
        ''')

        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_books_isbn
            ON books(isbn)
        ''')

        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_authors_name
            ON authors(normalized_name)
        ''')

        self.conn.commit()
        print(f"✓ Database schema created at: {self.db_path}")

    def add_source(self, name: str, file_path: str = None, description: str = None) -> int:
        """
        Add a source (PDF document) to the database.

        Args:
            name: Human-readable name (e.g., "Nastik: Why I Am Not an Atheist")
            file_path: Path to the PDF file
            description: Optional description

        Returns:
            Source ID
        """
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT OR IGNORE INTO sources (name, file_path, description)
            VALUES (?, ?, ?)
        ''', (name, file_path, description))

        if cursor.lastrowid == 0:
            # Source already existed, get its ID
            cursor.execute('SELECT id FROM sources WHERE name = ?', (name,))
            return cursor.fetchone()[0]

        self.conn.commit()
        return cursor.lastrowid

    def add_author(self, name: str) -> int:
        """
        Add an author to the database (normalized).

        Args:
            name: Author name (e.g., "Shashi Tharoor")

        Returns:
            Author ID
        """
        cursor = self.conn.cursor()
        normalized_name = self._normalize_name(name)

        cursor.execute('''
            INSERT OR IGNORE INTO authors (name, normalized_name)
            VALUES (?, ?)
        ''', (name, normalized_name))

        if cursor.lastrowid == 0:
            # Author already existed, get its ID
            cursor.execute('SELECT id FROM authors WHERE normalized_name = ?',
                         (normalized_name,))
            return cursor.fetchone()[0]

        self.conn.commit()
        return cursor.lastrowid

    def add_book(self, title: str, author: str = None, book_type: str = 'Book',
                 isbn: str = None, year: int = None, cover_url: str = None,
                 metadata: Dict = None, source_id: int = None) -> int:
        """
        Add a book reference to the database.

        Args:
            title: Book title
            author: Author name (optional)
            book_type: Type (Book, Article, Paper)
            isbn: ISBN (optional)
            year: Publication year (optional)
            cover_url: URL to cover image (optional)
            metadata: Additional metadata as dict (optional)
            source_id: Foreign key to sources table (optional)

        Returns:
            Book ID
        """
        cursor = self.conn.cursor()
        normalized_title = self._normalize_title(title)

        # Handle author
        author_id = None
        if author and author.strip():
            author_id = self.add_author(author)

        # Convert metadata dict to JSON string
        metadata_json = json.dumps(metadata) if metadata else None

        cursor.execute('''
            INSERT INTO books
            (title, normalized_title, type, isbn, year, cover_url, metadata_json, author_id, source_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (title, normalized_title, book_type, isbn, year, cover_url,
              metadata_json, author_id, source_id))

        self.conn.commit()
        return cursor.lastrowid

    def get_books_by_source(self, source_id: int) -> List[Dict]:
        """Get all books from a specific source."""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT b.*, a.name as author_name, s.name as source_name
            FROM books b
            LEFT JOIN authors a ON b.author_id = a.id
            LEFT JOIN sources s ON b.source_id = s.id
            WHERE b.source_id = ?
            ORDER BY b.title
        ''', (source_id,))

        return [dict(row) for row in cursor.fetchall()]

    def get_books_by_author(self, author_name: str) -> List[Dict]:
        """Get all books by a specific author."""
        cursor = self.conn.cursor()
        normalized_name = self._normalize_name(author_name)

        cursor.execute('''
            SELECT b.*, a.name as author_name, s.name as source_name
            FROM books b
            LEFT JOIN authors a ON b.author_id = a.id
            LEFT JOIN sources s ON b.source_id = s.id
            WHERE a.normalized_name = ?
            ORDER BY b.year DESC, b.title
        ''', (normalized_name,))

        return [dict(row) for row in cursor.fetchall()]

    def search_books(self, query: str, limit: int = 50) -> List[Dict]:
        """Search books by title or author."""
        cursor = self.conn.cursor()
        search_term = f'%{query}%'

        cursor.execute('''
            SELECT b.*, a.name as author_name, s.name as source_name
            FROM books b
            LEFT JOIN authors a ON b.author_id = a.id
            LEFT JOIN sources s ON b.source_id = s.id
            WHERE b.title LIKE ? OR a.name LIKE ?
            ORDER BY b.title
            LIMIT ?
        ''', (search_term, search_term, limit))

        return [dict(row) for row in cursor.fetchall()]

    def get_statistics(self) -> Dict:
        """Get database statistics."""
        cursor = self.conn.cursor()

        stats = {}

        cursor.execute('SELECT COUNT(*) FROM books')
        stats['total_books'] = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM authors')
        stats['total_authors'] = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM sources')
        stats['total_sources'] = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM books WHERE isbn IS NOT NULL')
        stats['books_with_isbn'] = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) FROM books WHERE year IS NOT NULL')
        stats['books_with_year'] = cursor.fetchone()[0]

        cursor.execute('''
            SELECT s.name, COUNT(b.id) as book_count
            FROM sources s
            LEFT JOIN books b ON s.id = b.source_id
            GROUP BY s.id
            ORDER BY book_count DESC
        ''')
        stats['sources'] = [dict(row) for row in cursor.fetchall()]

        return stats

    def export_to_json(self, output_path: str = None, include_metadata: bool = True) -> str:
        """
        Export all books to JSON format.

        Args:
            output_path: Path to output JSON file
            include_metadata: Whether to include database metadata

        Returns:
            Path to exported JSON file
        """
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT b.*, a.name as author_name, s.name as source_name
            FROM books b
            LEFT JOIN authors a ON b.author_id = a.id
            LEFT JOIN sources s ON b.source_id = s.id
            ORDER BY b.title
        ''')

        books = []
        for row in cursor.fetchall():
            book = dict(row)
            # Parse metadata_json if present
            if book.get('metadata_json'):
                book['metadata'] = json.loads(book['metadata_json'])
            # Remove internal fields
            book.pop('metadata_json', None)
            book.pop('normalized_title', None)
            books.append(book)

        output_data = {
            'books': books,
            'exported_at': datetime.now().isoformat(),
            'total_books': len(books)
        }

        if include_metadata:
            stats = self.get_statistics()
            output_data['metadata'] = stats

        if output_path is None:
            output_path = self.db_path.parent / 'export.json'

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)

        print(f"✓ Exported {len(books)} books to: {output_path}")
        return str(output_path)

    def import_from_csv(self, csv_path: str, source_name: str = None,
                        source_id: int = None) -> int:
        """
        Import books from a CSV file.

        Args:
            csv_path: Path to CSV file
            source_name: Name of source (if source_id not provided)
            source_id: Existing source ID (optional)

        Returns:
            Number of books imported
        """
        csv_path = Path(csv_path)
        if not csv_path.exists():
            raise FileNotFoundError(f"CSV file not found: {csv_path}")

        # Get or create source
        if source_id is None:
            if source_name is None:
                source_name = csv_path.stem
            source_id = self.add_source(source_name, str(csv_path))

        # Read CSV and import
        imported_count = 0
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                title = row.get('Title', '').strip()
                author = row.get('Author', '').strip()
                book_type = row.get('Type', row.get('Paper/Book/Article', 'Book')).strip()

                if not title or title.lower() == 'title':
                    continue  # Skip header or empty rows

                self.add_book(
                    title=title,
                    author=author if author else None,
                    book_type=book_type,
                    source_id=source_id
                )
                imported_count += 1

        print(f"✓ Imported {imported_count} books from: {csv_path}")
        return imported_count

    @staticmethod
    def _normalize_name(name: str) -> str:
        """Normalize author name for deduplication."""
        if not name:
            return ''
        # Remove extra spaces, convert to lowercase
        return ' '.join(name.lower().split())

    @staticmethod
    def _normalize_title(title: str) -> str:
        """Normalize title for deduplication."""
        if not title:
            return ''
        # Remove extra spaces, convert to lowercase
        normalized = ' '.join(title.lower().split())
        # Remove common subtitle separators
        for sep in [': ', '; ', ' - ']:
            if sep in normalized:
                normalized = normalized.split(sep)[0]
        return normalized


def main():
    """CLI interface for database operations."""
    import argparse

    parser = argparse.ArgumentParser(description='Manage book reference database')
    parser.add_argument('--db', default=None, help='Path to database file')
    parser.add_argument('--init', action='store_true', help='Initialize database schema')
    parser.add_argument('--import-csv', help='Import books from CSV file')
    parser.add_argument('--source', help='Source name for import')
    parser.add_argument('--export-json', help='Export to JSON file')
    parser.add_argument('--stats', action='store_true', help='Show database statistics')
    parser.add_argument('--search', help='Search books by title or author')

    args = parser.parse_args()

    db = ReferenceDatabase(args.db)

    with db:
        if args.init:
            db.create_schema()

        if args.import_csv:
            db.import_from_csv(args.import_csv, args.source)

        if args.export_json:
            db.export_to_json(args.export_json)

        if args.stats:
            stats = db.get_statistics()
            print("\n📊 Database Statistics")
            print("=" * 50)
            print(f"Total Books: {stats['total_books']}")
            print(f"Total Authors: {stats['total_authors']}")
            print(f"Total Sources: {stats['total_sources']}")
            print(f"Books with ISBN: {stats['books_with_isbn']}")
            print(f"Books with Year: {stats['books_with_year']}")
            print("\n📚 Sources:")
            for source in stats['sources']:
                print(f"  - {source['name']}: {source['book_count']} books")

        if args.search:
            books = db.search_books(args.search)
            print(f"\n🔍 Search Results for '{args.search}':")
            print("=" * 50)
            for book in books:
                print(f"  - {book['title']}")
                if book['author_name']:
                    print(f"    Author: {book['author_name']}")
                if book['year']:
                    print(f"    Year: {book['year']}")


if __name__ == '__main__':
    main()
