"""Explicit desktop-only administrator initialization; never reset an account."""
import os
from .models import User, Audit
from .security import hash_password


def initialize_local_admin(db):
    if os.getenv('PAW_ENV', 'development').strip().lower() not in ('development', 'test'):
        raise RuntimeError('Local admin initialization is only available in development or test mode')
    if os.getenv('PAW_ADMIN_EMAILS', '').strip():
        raise RuntimeError('Administrator allowlist is configured; local initialization is disabled')
    existing = db.query(User).filter_by(role='super_admin').first()
    if existing:
        return False
    if db.query(User).filter_by(email='admin').first():
        raise RuntimeError('The admin login already exists; refusing to elevate or reset it')
    user = User(email='admin', name='本地管理员', password_hash=hash_password('admin'), role='super_admin')
    try:
        db.add(user)
        db.flush()
        db.add(Audit(user_id=user.id, action='bootstrap_local_admin'))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return True
