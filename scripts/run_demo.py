#!/usr/bin/env python
"""Run demo batch recovery."""

import sys
import os
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.database import init_db
from backend.app.orchestration.batch_runner import run_batch_recovery, get_batch_status


def main():
    print("Initializing database...")
    init_db()

    run_id = str(uuid.uuid4())
    print(f"Starting demo batch recovery (run_id: {run_id})...")

    run_batch_recovery(run_id, limit=50)

    status = get_batch_status(run_id)
    print("\n=== Batch Recovery Complete ===")
    print(f"Run ID: {status['run_id']}")
    print(f"Status: {status['status']}")
    print(f"Total Cases: {status['total_cases']}")
    print(f"Processed: {status['processed_cases']}")
    print(f"Succeeded: {status['succeeded_cases']}")
    print(f"Failed: {status['failed_cases']}")
    print(f"Escalated: {status['escalated_cases']}")
    print(f"Total Recovered: Rs. {status['total_recovered']:.2f}")


if __name__ == "__main__":
    main()