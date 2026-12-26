"""Promote a verified user: python -m scripts.create_admin you@example.com"""
import sys

from sqlalchemy.orm import Session

from app.auth.service import find_user
from app.db.enums import Role
from app.db.session import get_engine


def main(email: str) -> None:
    with Session(get_engine()) as db:
        user = find_user(db, email)
        if user is None or not user.email_verified_at:
            sys.exit("No verified user with that email. Register and verify first.")
        user.role = Role.ADMIN
        db.commit()
    print("Admin role granted.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
