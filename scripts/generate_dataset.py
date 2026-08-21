#!/usr/bin/env python
"""Generate synthetic dataset for Recoverly."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.services.dataset_service import generate_synthetic_dataset
from backend.app.config import settings


def main():
    size = settings.dataset_size
    seed = settings.dataset_seed

    print(f"Generating synthetic dataset: size={size}, seed={seed}")

    result = generate_synthetic_dataset(size=size, seed=seed)

    print(f"Success! Generated {result['records_generated']} records")
    print(f"Saved to: {result['file_path']}")


if __name__ == "__main__":
    main()