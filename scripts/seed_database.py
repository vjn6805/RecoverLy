#!/usr/bin/env python
"""Load synthetic dataset into database."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.services.dataset_service import load_dataset_to_database


def main():
    print("Loading dataset into database...")

    try:
        result = load_dataset_to_database()
        print(f"Success! Loaded {result['records_loaded']} records into database")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()