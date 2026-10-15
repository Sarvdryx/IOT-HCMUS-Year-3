"""CLI: create (or promote) an admin account.

    docker compose exec backend python -m app.scripts.create_admin \
        --email admin@example.com --username admin --password 'S3cure-pass'
"""

import argparse
import asyncio

from app.core.security import hash_password
from app.crud import user as user_crud
from app.db.session import AsyncSessionLocal
from app.models.user import UserRole


async def main(email: str, username: str, password: str) -> None:
    async with AsyncSessionLocal() as db:
        existing = await user_crud.get_by_email(db, email)
        if existing:
            existing.role = UserRole.ADMIN
            existing.is_active = True
            await user_crud.save(db, existing)
            print(f"Promoted existing user {existing.username} to admin.")
            return
        user = await user_crud.create(
            db, email=email, username=username, hashed_password=hash_password(password), role=UserRole.ADMIN
        )
        print(f"Created admin {user.username} ({user.email}).")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--email", required=True)
    p.add_argument("--username", required=True)
    p.add_argument("--password", required=True)
    a = p.parse_args()
    asyncio.run(main(a.email, a.username, a.password))
