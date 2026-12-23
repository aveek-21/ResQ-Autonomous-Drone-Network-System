"""Create or reset a local GCS operator using a securely prompted password."""

from __future__ import annotations

import argparse
import getpass
import os

from resq.api.dependencies import GCSState


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operator-id", default="OP001")
    parser.add_argument(
        "--database",
        default=os.getenv("RESQ_DATABASE_PATH", "data/resq.sqlite3"),
    )
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="allow updating an operator account that already exists",
    )
    args = parser.parse_args()

    state = GCSState(database_path=args.database)
    if args.operator_id in state.operators and not args.reset_password:
        parser.error(
            f"Operator {args.operator_id!r} already exists; use --reset-password "
            "to replace its password."
        )

    password = getpass.getpass("Set operator password (minimum 12 characters): ")
    confirmation = getpass.getpass("Confirm operator password: ")
    if password != confirmation:
        parser.error("Passwords do not match.")
    if len(password) < 12:
        parser.error("Password must contain at least 12 characters.")

    state.bootstrap_operator(args.operator_id, password)
    state.operator_store.close()
    print(f"Operator {args.operator_id} saved to {args.database}.")


if __name__ == "__main__":
    main()
