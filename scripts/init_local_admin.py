"""Run after migrations, against the same PAW_STORAGE / DATABASE_URL as the app."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from app.core import Session
from app.local_admin import initialize_local_admin

if __name__ == '__main__':
    with Session() as db:
        created = initialize_local_admin(db)
    print('Local admin initialized (login: admin).' if created else 'Existing administrator preserved; no password was changed.')
