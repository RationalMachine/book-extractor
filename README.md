# Book Extractor

A Python-based system for extracting bibliographic references from PDFs with automatic cleanup, NLP-based text sanitization, ISBN metadata enrichment, and SQLite database storage with Datasette web interface.

## Features

### ✅ Automatic Format Detection
- Detects spaced-out text vs standard text
- Handles bibliography formats automatically
- Works with multiple PDF types

### ✅ Smart Text Sanitization
- Fixes concatenated words ("Politicsand" → "Politics and")
- Removes publisher information
- Cleans up author names

### ✅ SQLite Database
- **Robust querying** with SQL power
- **Relationship tracking** (one author → many books)
- **Data integrity** with foreign keys
- **Author normalization** for deduplication
- **Source tracking** - know which PDF each reference came from

### ✅ Datasette Web Interface
- **Faceted Search** - Click "Filter by Shashi Tharoor" to instantly see only his books
- **SQL Power** - Bookmark complex views like "Books published before 1950"
- **Interactive browsing** of your reference library
- **JSON API** for programmatic access

### ✅ Optional Metadata Lookup
- Searches Open Library and Google Books APIs
- Fetches ISBNs, publication years, cover art
- Enriches reference data automatically

### ✅ JSON Export
- Export entire database to JSON
- Interoperable with other tools
- Includes metadata and statistics

## Project Structure

```
Book Extractor/
├── README.md                     # This file
├── requirements.txt              # Python dependencies
├── .gitignore                    # Version control exclusions
├── extract.py                    # CLI wrapper for extraction
├── serve.py                      # Launch Datasette web interface
├── datasette-metadata.json       # Datasette configuration
│
├── src/                          # The "Engine Room" - All Python scripts
│   ├── __init__.py
│   ├── main.py                   # Main extraction script (SQLite-based)
│   ├── database.py               # SQLite database management
│   ├── cleaners.py               # Text cleaning utilities
│   ├── utils.py                  # Shared helpers (metadata, PDF extraction)
│   ├── extract_references_advanced.py  # Advanced extraction
│   ├── deduplicate_by_isbn.py    # ISBN-based deduplication
│   └── migrate_to_sqlite.py      # CSV to SQLite migration script
│
├── data/                         # The "Library" - Only data lives here
│   ├── inbox/                    # Drop new PDFs here for processing
│   ├── processed/                # CSV exports (optional)
│   ├── raw_text/                 # Intermediate text dumps
│   └── database/                 # SQLite database and exports
│       ├── library.db            # Main SQLite database
│       └── export.json           # JSON export
│
├── archive/                      # The "Attic" - Old files kept for reference
│   ├── legacy_scripts/           # Old extraction scripts
│   └── old_csvs/                 # Original/backup CSV files
│
└── venv/                         # Python virtual environment (gitignored)
```

## Quick Start

### 1. Installation

```bash
# Clone or navigate to the project
cd "/Users/aditya/Documents/Scripts/Book Extractor"

# Create virtual environment (if not exists)
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Initial Setup (Migrate Existing Data)

If you have existing CSV files, migrate them to SQLite:

```bash
# Migrate all CSV files to SQLite database
python src/migrate_to_sqlite.py
```

This will:
- Create `data/database/library.db` with proper schema
- Import all books from CSV files
- Create normalized author entries
- Track sources (which PDF each book came from)
- Export to `data/database/export.json`

**Expected Output:**
```
============================================================
CSV to SQLite Migration
============================================================

Step 1: Creating database schema...
✓ Database schema created at: .../data/database/library.db

Step 2: Importing CSV files...
  📄 Processing: Nastik: Why I Am Not an Atheist
  ✓ Imported 466 books from: data/processed/nastik_references.csv
  📄 Processing: Babur: The Chessboard King
  ✓ Imported 1215 books from: data/processed/babur_references.csv
  📄 Processing: The Battle of Belonging
  ✓ Imported 268 books from: data/processed/tharoor_references.csv

Step 3: Migration complete!
  ✓ Total books imported: 1949
  Total Books: 1949
  Total Authors: 344
  Total Sources: 3
```

### 3. Extract References from a New PDF

```bash
# Basic extraction (saves to SQLite database)
python extract.py "path/to/document.pdf" "Book Title by Author"

# With online metadata lookup (first 50 entries)
python extract.py "path/to/document.pdf" "Book Title by Author" --lookup-metadata --limit 50

# With metadata lookup AND optional CSV export
python extract.py "path/to/document.pdf" "Book Title by Author" --lookup-metadata --output-csv output.csv

# Without cleanup
python extract.py "path/to/document.pdf" "Book Title by Author" --no-cleanup
```

**What happens:**
1. Extracts text from PDF
2. Parses references using automatic format detection
3. Cleans references (fixes word boundaries, removes junk)
4. Looks up metadata (if `--lookup-metadata` flag used)
5. **Saves to SQLite database** (`data/database/library.db`)
6. Optionally exports to CSV (if `--output-csv` specified)

### 4. Launch Web Interface

```bash
# Start Datasette web server
python serve.py
```

Then open your browser to **http://127.0.0.1:8001**

## Using the Datasette Web Interface

### Faceted Search

Datasette automatically detects columns and provides faceted filtering:

1. **Browse by Source**: Click "Sources" to see all PDFs, then click a source to see only books from that PDF
2. **Filter by Author**: Click "Authors" → find an author → click to see all their books
3. **Search by Title**: Use the search box to find books by title

### SQL Queries

Bookmark complex SQL queries:

**Example 1: Books published before 1950**
```sql
SELECT * FROM books
WHERE year < 1950
ORDER BY year ASC, title
```

**Example 2: All books by a specific author with metadata**
```sql
SELECT
  b.title,
  b.year,
  b.isbn,
  a.name as author,
  s.name as source
FROM books b
LEFT JOIN authors a ON b.author_id = a.id
LEFT JOIN sources s ON b.source_id = s.id
WHERE a.name LIKE '%Shashi Tharoor%'
ORDER BY b.year DESC
```

**Example 3: Books with ISBN but missing year**
```sql
SELECT title, author_name
FROM books
LEFT JOIN authors ON books.author_id = authors.id
WHERE isbn IS NOT NULL AND year IS NULL
```

### JSON API

Every page has a JSON API. Add `.json` to any URL:

```
http://127.0.0.1:8001/library/books.json
http://127.0.0.1:8001/library/books.json?author_name__like=Tharoor
http://127.0.0.1:8001/library/books.json?year__gte=2000&_size=100
```

## Database Schema

### Tables

#### `sources`
Source documents (PDFs) that references were extracted from.

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| name | TEXT | Source name (e.g., "Nastik: Why I Am Not an Atheist") |
| file_path | TEXT | Path to PDF file |
| description | TEXT | Optional description |
| created_at | TIMESTAMP | When source was added |

#### `authors`
Unique authors (normalized for deduplication).

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| name | TEXT | Original author name |
| normalized_name | TEXT | Normalized name (lowercase, no extra spaces) |
| created_at | TIMESTAMP | When author was added |

#### `books`
Book references with foreign keys to authors and sources.

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| title | TEXT | Book title |
| normalized_title | TEXT | Normalized title (for deduplication) |
| type | TEXT | Type (Book, Article, Paper) |
| isbn | TEXT | ISBN identifier |
| year | INTEGER | Publication year |
| cover_url | TEXT | Link to cover image |
| metadata_json | TEXT | Additional metadata as JSON |
| author_id | INTEGER | Foreign key to authors |
| source_id | INTEGER | Foreign key to sources |
| created_at | TIMESTAMP | When book was added |

### Indexes

- `idx_books_title` - Fast title searches
- `idx_books_author` - Fast author lookups
- `idx_books_source` - Fast source filtering
- `idx_books_isbn` - Fast ISBN searches
- `idx_authors_name` - Fast author name searches

## Database CLI Commands

### View Statistics

```bash
python -m src.database --stats
```

Output:
```
📊 Database Statistics
==================================================
Total Books: 1949
Total Authors: 344
Total Sources: 3
Books with ISBN: 0
Books with Year: 0

📚 Sources:
  - Babur: The Chessboard King: 1215 books
  - Nastik: Why I Am Not an Atheist: 466 books
  - The Battle of Belonging: 268 books
```

### Search Books

```bash
python -m src.database --search "Gandhi"
```

### Export to JSON

```bash
python -m src.database --export-json data/database/my_export.json
```

### Import from CSV

```bash
python -m src.database --import-csv data/processed/new_references.csv --source "New Book"
```

## Data Locations

- **Drop PDFs for processing:** `data/inbox/`
- **SQLite database:** `data/database/library.db`
- **JSON export:** `data/database/export.json`
- **Optional CSV exports:** `data/processed/`
- **Raw text dumps:** `data/raw_text/`

## Advanced Features

### ISBN Lookup and Metadata Enrichment

Enable ISBN lookup to add:
- **ISBN**: Unique book identifier
- **Year**: Publication year
- **Cover_URL**: Link to book cover image

```bash
python extract.py "input.pdf" "Book Title" --lookup-metadata --limit 50
```

### Multiple API Sources

Choose which metadata API to use:

```bash
# Use Open Library (default)
python extract.py "input.pdf" "Book Title" --lookup-metadata --api openlibrary

# Use Google Books
python extract.py "input.pdf" "Book Title" --lookup-metadata --api google

# Try both (fallback)
python extract.py "input.pdf" "Book Title" --lookup-metadata --api both
```

### JSON Export

Export the entire database to JSON:

```bash
# Using Python
python -m src.database --export-json data/database/export.json

# Or from Datasette web interface
# Click "JSON" link on any page
```

JSON format:
```json
{
  "books": [
    {
      "id": 1,
      "title": "Imagined Communities",
      "author_name": "Anderson, Benedict",
      "year": 1983,
      "isbn": "978-1844670864",
      "source_name": "The Battle of Belonging"
    }
  ],
  "exported_at": "2025-12-27T10:30:00",
  "total_books": 1949,
  "metadata": {
    "total_books": 1949,
    "total_authors": 344,
    "total_sources": 3
  }
}
```

## Scripts

### `extract.py` (Recommended CLI)
Simple wrapper for extracting references from PDFs directly to SQLite.

### `serve.py`
Launch Datasette web interface for browsing the database.

### `src/main.py`
Main extraction script with automatic cleanup and SQLite storage.

### `src/database.py`
SQLite database management module with:
- Schema creation
- Data import/export
- Search and statistics
- JSON export functionality

### `src/migrate_to_sqlite.py`
Migration script to import existing CSV files into SQLite database.

### `src/cleaners.py`
Text cleaning utilities - word boundary fixes, publisher info removal.

### `src/utils.py`
Shared helpers for:
- PDF extraction (pymupdf, pdfplumber, PyPDF2)
- Metadata fetching (Open Library, Google Books)
- Text cleaning and sanitization

### `src/extract_references_advanced.py`
Advanced extraction with:
- pymupdf/pdfplumber support
- NLP text sanitization
- ISBN lookup

### `src/deduplicate_by_isbn.py`
Remove duplicates using ISBN matching.

## Development

### Project Structure Philosophy

- **src/**: All Python code (the "engine room")
- **data/**: All data files (the "library")
- **archive/**: Old code we can't delete (the "attic")

### Adding New Features

1. Add utility functions to `src/utils.py`
2. Add database operations to `src/database.py`
3. Add new cleaning functions to `src/cleaners.py`
4. Update `src/main.py` for new CLI options

### Testing

```bash
# Test extraction on a sample PDF
python extract.py "path/to/test.pdf" "Test Book" --lookup-metadata --limit 5

# Check database stats
python -m src.database --stats

# Launch web interface
python serve.py
```

## Troubleshooting

### "Module not found" errors

Make sure you've activated the virtual environment:
```bash
source venv/bin/activate
```

### Database not found

Run the migration script first:
```bash
python src/migrate_to_sqlite.py
```

### Datasette won't start

Make sure Datasette is installed:
```bash
pip install datasette datasette-json-html datasette-vega
```

### PDF extraction fails

Try different extraction methods using the advanced extractor:
```bash
python -m src.extract_references_advanced "input.pdf" "output.csv" --method pdfplumber
```

### Metadata lookup not working

Check internet connection and API availability. Rate limiting is built-in (0.5 second delay between requests).

## Dependencies

See `requirements.txt` for full list. Key dependencies:

- **PyPDF2**: Basic PDF extraction
- **pymupdf (fitz)**: Advanced PDF extraction with layout awareness
- **pdfplumber**: Alternative PDF extraction for complex layouts
- **textblob**: NLP-based text correction
- **requests**: API calls for metadata lookup
- **datasette**: Web interface for SQLite database
- **datasette-json-html**: JSON rendering in Datasette
- **datasette-vega**: Data visualization in Datasette

## Benefits of SQLite + Datasette

### Compared to CSV

| Feature | CSV | SQLite + Datasette |
|---------|-----|-------------------|
| Querying | Manual filtering | SQL power |
| Relationships | None | Foreign keys, joins |
| Deduplication | Manual | Built-in |
| Faceted search | No | Yes, automatic |
| Web interface | No | Yes, Datasette |
| Data integrity | No | Yes, constraints |
| Scalability | Poor | Excellent |
| Version control | Good | Good (use .db export) |

### Example Queries

**Find all books by a specific author:**
```sql
SELECT b.*, a.name as author_name, s.name as source_name
FROM books b
JOIN authors a ON b.author_id = a.id
JOIN sources s ON b.source_id = s.id
WHERE a.name LIKE '%Tharoor%'
ORDER BY b.year DESC
```

**Find duplicate books (same title, different sources):**
```sql
SELECT title, COUNT(*) as count, GROUP_CONCAT(source_name) as sources
FROM books
JOIN sources ON books.source_id = sources.id
GROUP BY normalized_title
HAVING count > 1
```

**Books with ISBN but no year:**
```sql
SELECT title, isbn
FROM books
WHERE isbn IS NOT NULL AND year IS NULL
```

## Future Enhancements

- [ ] Automatic deduplication on extraction
- [ ] Integration with Calibre
- [ ] Export to BibTeX format
- [ ] Full-text search with FTS5
- [ ] Citation style export (APA, MLA, Chicago)
- [ ] PDF annotation extraction

## License

MIT License - See LICENSE file for details
