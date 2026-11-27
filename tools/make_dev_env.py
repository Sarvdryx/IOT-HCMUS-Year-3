"""Create the dev .env files for start_dev.bat when they are missing (fresh clone).

    python tools/make_dev_env.py

database/.env  PostgreSQL in Docker on port 5434 (project aiot-dev, own volume)
backend/.env   API run natively, random JWT secret / DB password / EDGE_TOKEN,
               first admin "admin" with a random password (printed once, kept in the file)
Existing files are never overwritten. Both are ignored by git.
"""

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    db_env, be_env = ROOT / "database" / ".env", ROOT / "backend" / ".env"
    if db_env.exists() and be_env.exists():
        print("database/.env and backend/.env already exist - nothing to do")
        return
    if db_env.exists() != be_env.exists():
        raise SystemExit("Only one of database/.env, backend/.env exists - remove it or create the other by hand")
    db_pw = "dev-" + secrets.token_hex(12)
    admin_pw = "Dev-" + secrets.token_hex(3) + "!Aa9"
    db_env.write_text(
        "# Dev database for start_dev.bat (port 5434, project aiot-dev, own volume)\n"
        f"POSTGRES_USER=posture\nPOSTGRES_PASSWORD={db_pw}\nPOSTGRES_DB=posture\n"
        "DB_BIND_ADDRESS=127.0.0.1\nDB_PORT=5434\nDB_MAX_CONNECTIONS=100\n", encoding="utf-8")
    be_env.write_text(
        "# Dev settings for running the API natively (start_dev.bat). Not used by docker compose.\n"
        "ENVIRONMENT=development\nPUBLIC_APP_URL=http://localhost:5173\nBACKEND_CORS_ORIGINS=http://localhost:5173\n"
        f"POSTGRES_HOST=127.0.0.1\nPOSTGRES_PORT=5434\nPOSTGRES_USER=posture\nPOSTGRES_PASSWORD={db_pw}\n"
        "POSTGRES_DB=posture\nDB_SSL_MODE=disable\n"
        f"JWT_SECRET_KEY={secrets.token_hex(32)}\nCOOKIE_SECURE=false\n"
        f"FIRST_ADMIN_EMAIL=admin@example.com\nFIRST_ADMIN_USERNAME=admin\nFIRST_ADMIN_PASSWORD={admin_pw}\n"
        f"UVICORN_WORKERS=1\nWIFI_LOG_PORT=4210\nEDGE_TOKEN={secrets.token_hex(24)}\n"
        "APP_TIMEZONE=Asia/Ho_Chi_Minh\nTELEGRAM_BOT_TOKEN=\n", encoding="utf-8")
    print(f"Created {db_env.relative_to(ROOT)} and {be_env.relative_to(ROOT)}")
    print("Admin login: admin / see FIRST_ADMIN_PASSWORD in backend/.env")


if __name__ == "__main__":
    main()
