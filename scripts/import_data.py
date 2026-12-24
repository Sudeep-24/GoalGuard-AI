"""CLI script to import real datasets into SQLite and generate processed CSVs."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data_loader import ensure_database_initialized


def main() -> None:
    db, has_real = ensure_database_initialized()
    print(f"Database initialized at: {db.db_path}")
    print(f"Real data active: {has_real}")
    print("\nDataset Sources:")
    print(db.get_dataset_sources().to_string(index=False))


if __name__ == "__main__":
    main()
