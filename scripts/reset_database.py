#!/usr/bin/env python
"""Reset database - drop all tables and recreate."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.database import reset_db


def main():
    print("Resetting database...")
    reset_db()
    print("Database reset complete!")


if __name__ == "__main__":
    main()