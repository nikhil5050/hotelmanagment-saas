"""Create (or promote) a Super Admin.

    python -m app.scripts.create_admin --email you@example.com --name "Your Name"

The password is read from the ADMIN_PASSWORD env var or prompted - never passed on the command line.
"""
import argparse
import getpass
import os

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import User
from app.schemas.auth import _check_password


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", required=True)
    ap.add_argument("--name", default="Super Admin")
    args = ap.parse_args()
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Admin password: ")
    _check_password(password)
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == args.email.lower()))
        if u:
            u.is_super_admin, u.password_hash = True, hash_password(password)
            print("Existing user promoted to super admin")
        else:
            db.add(User(email=args.email.lower(), full_name=args.name, password_hash=hash_password(password), is_super_admin=True))
            print("Super admin created")
        db.commit()


if __name__ == "__main__":
    main()
