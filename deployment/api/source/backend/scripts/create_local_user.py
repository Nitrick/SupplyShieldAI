"""Create a local SupplyShield account for manual development testing.

The password is entered interactively so it is not exposed in shell history.
This script is intentionally local-only and does not call an external service.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.repositories.auth.user_repository import (  # noqa: E402
    DuplicateEmailError,
    UserRepository,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a local SupplyShield authentication user."
    )
    parser.add_argument("--email", required=True)
    parser.add_argument(
        "--role",
        choices=sorted(UserRepository.ALLOWED_ROLES),
        default="ANALYST",
        type=str.upper,
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    password = getpass.getpass("Password (not stored in shell history): ")
    confirmation = getpass.getpass("Confirm password: ")

    if not password or password != confirmation:
        print("Passwords were empty or did not match.", file=sys.stderr)
        return 2

    repository = UserRepository(settings.auth_database_path)

    try:
        user = repository.create_user(
            email=args.email,
            password_hash=hash_password(password),
            role=args.role,
        )
    except DuplicateEmailError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(
        f"Created {user['role']} user {user['email']} "
        f"({user['user_id']}) in {settings.auth_database_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
