import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, ForeignKey, DateTime, Integer, Boolean, UniqueConstraint, Index, text
from .core import Base

def uid(): return str(uuid.uuid4())
def now(): return datetime.now(timezone.utc).replace(tzinfo=None)
class Row:
    id = Column(String(36), primary_key=True, default=uid)
    created_at = Column(DateTime, default=now, nullable=False)
class User(Row, Base):
    __tablename__='users'
    email=Column(String(254), unique=True, nullable=False)
    name=Column(String(80), nullable=False)
    password_hash=Column(String(256), nullable=False)
    role=Column(String(24), nullable=False, default='user', server_default='user')
    is_active=Column(Boolean, nullable=False, default=True, server_default='1')
    __table_args__=(Index('uq_users_single_super_admin','role',unique=True,sqlite_where=text("role = 'super_admin'"),postgresql_where=text("role = 'super_admin'")),)
class UserSession(Row, Base):
    __tablename__='user_sessions'
    user_id=Column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    token_hash=Column(String(64), unique=True, nullable=False)
    expires_at=Column(DateTime, nullable=False)
class Pet(Row, Base):
    __tablename__='pets'
    user_id=Column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    name=Column(String(80), nullable=False)
    species=Column(String(10), nullable=False)
    color=Column(String(60), default='奶油色')
    personality=Column(String(200), default='')
    birthday=Column(String(10), default='')
class PetRow(Row):
    pet_id=Column(ForeignKey('pets.id', ondelete='CASCADE'), nullable=False, index=True)
class Photo(PetRow, Base):
    __tablename__='pet_photos'
    path=Column(String(100), nullable=False)
class Appearance(PetRow, Base):
    __tablename__='pet_appearance_profiles'
    description=Column(Text, nullable=False)
    source=Column(String(30), default='manual')
class PetModel(PetRow, Base):
    __tablename__='pet_models'
    name=Column(String(80), nullable=False)
class ModelVersion(Row, Base):
    __tablename__='pet_model_versions'
    model_id=Column(ForeignKey('pet_models.id', ondelete='CASCADE'), nullable=False, index=True)
    path=Column(String(200), nullable=False)
    source=Column(String(30), nullable=False)
    version=Column(Integer, nullable=False, default=1)
    __table_args__=(UniqueConstraint('model_id','version'),)
class Job(PetRow, Base):
    __tablename__='pet_3d_jobs'
    status=Column(String(20), nullable=False, default='queued')
    kind=Column(String(20), default='preset')
    error=Column(Text, default='')
    model_id=Column(ForeignKey('pet_models.id', ondelete='SET NULL'), nullable=True)
    attempts=Column(Integer, default=0)
class Outfit(Row, Base):
    __tablename__='pet_outfits'
    name=Column(String(60), nullable=False)
    color=Column(String(10), nullable=False)
class OutfitRecord(PetRow, Base):
    __tablename__='pet_outfit_records'
    outfit_id=Column(ForeignKey('pet_outfits.id', ondelete='RESTRICT'), nullable=False)
class Interaction(PetRow, Base):
    __tablename__='pet_interaction_records'
    action=Column(String(20), nullable=False)
class Growth(PetRow, Base):
    __tablename__='pet_growth_events'
    title=Column(String(120), nullable=False)
    content=Column(Text, default='')
class Memory(PetRow, Base):
    __tablename__='pet_memories'
    title=Column(String(120), nullable=False)
    content=Column(Text, default='')
class Work(PetRow, Base):
    __tablename__='works'
    title=Column(String(120), nullable=False)
class WorkMedia(Row, Base):
    __tablename__='work_media'
    work_id=Column(ForeignKey('works.id', ondelete='CASCADE'), nullable=False)
    path=Column(String(100), nullable=False)
class Notification(Row, Base):
    __tablename__='notifications'
    user_id=Column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    message=Column(String(200), nullable=False)
class Audit(Row, Base):
    __tablename__='audit_logs'
    user_id=Column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    action=Column(String(80), nullable=False)

class Challenge(Row, Base):
    __tablename__='challenges'
    title=Column(String(100), nullable=False)
    description=Column(Text, nullable=False, default='')
    rules=Column(Text, nullable=False, default='')
    starts_at=Column(String(40), nullable=False)
    ends_at=Column(String(40), nullable=False)
    status=Column(String(24), nullable=False, default='draft', index=True)
    created_by=Column(ForeignKey('users.id', ondelete='SET NULL'), nullable=True)

class ChallengeEntry(Row, Base):
    __tablename__='challenge_entries'
    challenge_id=Column(ForeignKey('challenges.id', ondelete='CASCADE'), nullable=False, index=True)
    user_id=Column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    pet_id=Column(ForeignKey('pets.id', ondelete='CASCADE'), nullable=False, index=True)
    work_id=Column(ForeignKey('works.id', ondelete='CASCADE'), nullable=False)
    caption=Column(String(500), nullable=False, default='')
    award_label=Column(String(80), nullable=False, default='')
    __table_args__=(UniqueConstraint('challenge_id','user_id'),UniqueConstraint('challenge_id','work_id'))

class ChallengeVote(Row, Base):
    __tablename__='challenge_votes'
    challenge_id=Column(ForeignKey('challenges.id', ondelete='CASCADE'), nullable=False, index=True)
    entry_id=Column(ForeignKey('challenge_entries.id', ondelete='CASCADE'), nullable=False, index=True)
    user_id=Column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    __table_args__=(UniqueConstraint('challenge_id','user_id'),)


class PasswordResetToken(Row, Base):
    __tablename__='password_reset_tokens'
    user_id=Column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    token_hash=Column(String(64), unique=True, nullable=False)
    expires_at=Column(DateTime, nullable=False)
    used_at=Column(DateTime, nullable=True)
