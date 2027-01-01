"""Set (or reset) the login password.

Run from the backend directory:
    venv/bin/python -m app.set_password <new-password>
"""
import sys
from dotenv import load_dotenv

load_dotenv()

from app.database import init_db  # noqa: E402  (must come after load_dotenv for DATABASE_URL)
from app.auth import hash_password, set_setting  # noqa: E402

if len(sys.argv) != 2:
    print(__doc__)
    sys.exit(1)

init_db()
set_setting("password_hash", hash_password(sys.argv[1]))
print("Password updated.")
