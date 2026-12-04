import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, ForeignKey, DateTime, Integer, Boolean, UniqueConstraint, CheckConstraint, Index, text
from .core import Base

def uid(): return str(uuid.uuid4())
def now(): return datetime.now(timezone.utc).replace(tzinfo=None)
class Row:
    id = Column(String(36), primary_key=True, default=uid)
    created_at = Column(DateTime, default=now, nullable=False)

class CommerceCartItem(Row, Base):
    __tablename__ = 'commerce_cart_items'
    user_id = Column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    product_id = Column(ForeignKey('commerce_products.id', ondelete='CASCADE'), nullable=False)
    quantity = Column(Integer, nullable=False)
    __table_args__ = (
        UniqueConstraint('user_id', 'product_id', name='uq_cart_user_product'),
        CheckConstraint('quantity >= 1 AND quantity <= 20', name='ck_cart_quantity'),
    )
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
    kind=Column(String(24),nullable=False,default='community',server_default='community',index=True)
    pageant_group=Column(String(12),nullable=False,default='mixed',server_default='mixed')
    jury_weight=Column(Integer,nullable=False,default=70,server_default='70')
    public_vote_weight=Column(Integer,nullable=False,default=30,server_default='30')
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

class PageantJudgeScore(Row, Base):
    __tablename__='pageant_judge_scores'
    challenge_id=Column(ForeignKey('challenges.id',ondelete='CASCADE'),nullable=False,index=True)
    entry_id=Column(ForeignKey('challenge_entries.id',ondelete='CASCADE'),nullable=False,index=True)
    judge_user_id=Column(ForeignKey('users.id',ondelete='CASCADE'),nullable=False,index=True)
    score=Column(Integer,nullable=False)
    comment=Column(String(500),nullable=False,default='')
    __table_args__=(UniqueConstraint('entry_id','judge_user_id',name='uq_pageant_judge_entry'),)

class ChallengeVote(Row, Base):
    __tablename__='challenge_votes'
    challenge_id=Column(ForeignKey('challenges.id', ondelete='CASCADE'), nullable=False, index=True)
    entry_id=Column(ForeignKey('challenge_entries.id', ondelete='CASCADE'), nullable=False, index=True)
    user_id=Column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    device_hash=Column(String(64),nullable=True,index=True)
    __table_args__=(UniqueConstraint('challenge_id','user_id'),UniqueConstraint('challenge_id','device_hash'))


class PasswordResetToken(Row, Base):
    __tablename__='password_reset_tokens'
    user_id=Column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    token_hash=Column(String(64), unique=True, nullable=False)
    expires_at=Column(DateTime, nullable=False)
    used_at=Column(DateTime, nullable=True)


class EventTemplate(Row, Base):
    __tablename__='event_templates'
    name=Column(String(100),nullable=False)
    category=Column(String(40),nullable=False,default='community')
    duration_days=Column(Integer,nullable=False,default=14)
    stages_json=Column(Text,nullable=False)
    watermark_enabled=Column(Boolean,nullable=False,default=True,server_default='1')
    is_active=Column(Boolean,nullable=False,default=True,server_default='1')

class Event(Row, Base):
    __tablename__='events'
    template_id=Column(ForeignKey('event_templates.id',ondelete='SET NULL'),nullable=True,index=True)
    legacy_challenge_id=Column(ForeignKey('challenges.id',ondelete='SET NULL'),nullable=True,unique=True,index=True)
    signup_starts_at=Column(DateTime,nullable=True)
    signup_ends_at=Column(DateTime,nullable=True)
    voting_starts_at=Column(DateTime,nullable=True)
    voting_ends_at=Column(DateTime,nullable=True)
    title=Column(String(120),nullable=False)
    description=Column(Text,nullable=False,default='')
    status=Column(String(24),nullable=False,default='draft',index=True)
    starts_at=Column(DateTime,nullable=False)
    ends_at=Column(DateTime,nullable=False)
    created_by=Column(ForeignKey('users.id',ondelete='SET NULL'),nullable=True)

class EventStage(Row, Base):
    __tablename__='event_stages'
    event_id=Column(ForeignKey('events.id',ondelete='CASCADE'),nullable=False,index=True)
    stage_key=Column(String(32),nullable=False)
    label=Column(String(80),nullable=False)
    starts_at=Column(DateTime,nullable=False)
    ends_at=Column(DateTime,nullable=False)
    status=Column(String(20),nullable=False,default='pending')
    __table_args__=(UniqueConstraint('event_id','stage_key',name='uq_event_stage_key'),)

class EventWatermark(Row, Base):
    __tablename__='event_watermarks'
    event_id=Column(ForeignKey('events.id',ondelete='CASCADE'),nullable=False,index=True)
    code=Column(String(32),nullable=False,unique=True,index=True)
    owner_user_id=Column(ForeignKey('users.id',ondelete='CASCADE'),nullable=False,index=True)
    target_url=Column(String(500),nullable=False)
    is_active=Column(Boolean,nullable=False,default=True,server_default='1')

class EventAttribution(Row, Base):
    __tablename__='event_attributions'
    event_id=Column(ForeignKey('events.id',ondelete='CASCADE'),nullable=False,index=True)
    watermark_id=Column(ForeignKey('event_watermarks.id',ondelete='CASCADE'),nullable=False,index=True)
    action=Column(String(24),nullable=False)
    idempotency_key=Column(String(64),nullable=False)
    occurred_at=Column(DateTime,nullable=False,default=now)
    __table_args__=(UniqueConstraint('watermark_id','idempotency_key',name='uq_event_attribution_idempotency'),)

class EventTransition(Row, Base):
    __tablename__='event_transitions'
    event_id=Column(ForeignKey('events.id',ondelete='CASCADE'),nullable=False,index=True)
    from_status=Column(String(32),nullable=False)
    to_status=Column(String(32),nullable=False)
    actor_user_id=Column(ForeignKey('users.id',ondelete='SET NULL'),nullable=True)
    note=Column(String(300),nullable=False,default='')

class ChallengeAssist(Row, Base):
    __tablename__='challenge_assists'
    challenge_id=Column(ForeignKey('challenges.id',ondelete='CASCADE'),nullable=False,index=True)
    entry_id=Column(ForeignKey('challenge_entries.id',ondelete='CASCADE'),nullable=False,index=True)
    user_id=Column(ForeignKey('users.id',ondelete='SET NULL'),nullable=True,index=True)
    device_hash=Column(String(64),nullable=False)
    __table_args__=(UniqueConstraint('challenge_id','entry_id','device_hash',name='uq_challenge_assist_device'),)

class EventAward(Row, Base):
    __tablename__='event_awards'
    event_id=Column(ForeignKey('events.id',ondelete='CASCADE'),nullable=False,index=True)
    challenge_entry_id=Column(ForeignKey('challenge_entries.id',ondelete='CASCADE'),nullable=False,unique=True)
    label=Column(String(80),nullable=False)
    awarded_by=Column(ForeignKey('users.id',ondelete='SET NULL'),nullable=True)

class WorkEventTag(Row, Base):
    __tablename__='work_event_tags'
    work_id=Column(ForeignKey('works.id',ondelete='CASCADE'),nullable=False,index=True)
    event_id=Column(ForeignKey('events.id',ondelete='CASCADE'),nullable=False,index=True)
    tag=Column(String(120),nullable=False)
    __table_args__=(UniqueConstraint('work_id','event_id',name='uq_work_event_tag'),)


class Marathon(Row, Base):
    __tablename__='marathons'
    event_id=Column(ForeignKey('events.id',ondelete='CASCADE'),nullable=False,unique=True,index=True)
    title=Column(String(120),nullable=False)
    description=Column(Text,nullable=False,default='')
    target_km=Column(Integer,nullable=False)
    starts_at=Column(DateTime,nullable=False)
    ends_at=Column(DateTime,nullable=False)
    created_by=Column(ForeignKey('users.id',ondelete='SET NULL'),nullable=True)

class MarathonParticipant(Row, Base):
    __tablename__='marathon_participants'
    marathon_id=Column(ForeignKey('marathons.id',ondelete='CASCADE'),nullable=False,index=True)
    user_id=Column(ForeignKey('users.id',ondelete='CASCADE'),nullable=False,index=True)
    pet_id=Column(ForeignKey('pets.id',ondelete='CASCADE'),nullable=False,index=True)
    status=Column(String(20),nullable=False,default='registered')
    __table_args__=(UniqueConstraint('marathon_id','user_id',name='uq_marathon_participant_user'),)

class MarathonCheckin(Row, Base):
    __tablename__='marathon_checkins'
    participant_id=Column(ForeignKey('marathon_participants.id',ondelete='CASCADE'),nullable=False,index=True)
    checkin_date=Column(String(10),nullable=False)
    distance_m=Column(Integer,nullable=False)
    photo_id=Column(ForeignKey('pet_photos.id',ondelete='SET NULL'),nullable=True,index=True)
    source=Column(String(24),nullable=False,default='manual')
    note=Column(String(300),nullable=False,default='')
    __table_args__=(UniqueConstraint('participant_id','checkin_date',name='uq_marathon_checkin_day'),)

class MarathonCompletion(Row, Base):
    __tablename__='marathon_completions'
    participant_id=Column(ForeignKey('marathon_participants.id',ondelete='CASCADE'),nullable=False,unique=True,index=True)
    certificate_code=Column(String(32),nullable=False,unique=True,index=True)
    completed_km=Column(Integer,nullable=False)
    completed_m=Column(Integer,nullable=False,default=0)


class CommerceProduct(Row, Base):
    __tablename__='commerce_products'
    sku=Column(String(64),nullable=False,unique=True,index=True)
    title=Column(String(160),nullable=False)
    description=Column(Text,nullable=False,default='')
    product_type=Column(String(24),nullable=False,index=True)  # virtual_item, physical_cps, event_fee, membership
    price_cents=Column(Integer,nullable=False)
    currency=Column(String(3),nullable=False,default='CNY',server_default='CNY')
    stock_on_hand=Column(Integer,nullable=True)
    stock_reserved=Column(Integer,nullable=False,default=0,server_default='0')
    external_url=Column(String(1000),nullable=False,default='')
    event_id=Column(ForeignKey('events.id',ondelete='SET NULL'),nullable=True,index=True)
    membership_days=Column(Integer,nullable=True)
    status=Column(String(20),nullable=False,default='draft',server_default='draft',index=True)
    created_by=Column(ForeignKey('users.id',ondelete='SET NULL'),nullable=True)

class CommerceOrder(Row, Base):
    __tablename__='commerce_orders'
    order_no=Column(String(32),nullable=False,unique=True,index=True)
    user_id=Column(ForeignKey('users.id',ondelete='RESTRICT'),nullable=False,index=True)
    pet_id=Column(ForeignKey('pets.id',ondelete='RESTRICT'),nullable=False,index=True)
    status=Column(String(24),nullable=False,default='pending_payment',server_default='pending_payment',index=True)
    total_cents=Column(Integer,nullable=False)
    currency=Column(String(3),nullable=False,default='CNY',server_default='CNY')
    idempotency_key=Column(String(80),nullable=False)
    expires_at=Column(DateTime,nullable=False)
    __table_args__=(UniqueConstraint('user_id','idempotency_key',name='uq_commerce_order_user_idempotency'),)

class CommerceOrderItem(Row, Base):
    __tablename__='commerce_order_items'
    order_id=Column(ForeignKey('commerce_orders.id',ondelete='CASCADE'),nullable=False,index=True)
    product_id=Column(ForeignKey('commerce_products.id',ondelete='RESTRICT'),nullable=False,index=True)
    pet_id=Column(ForeignKey('pets.id',ondelete='RESTRICT'),nullable=False,index=True)
    product_type=Column(String(24),nullable=False)
    sku_snapshot=Column(String(64),nullable=False)
    title_snapshot=Column(String(160),nullable=False)
    unit_price_cents=Column(Integer,nullable=False)
    quantity=Column(Integer,nullable=False)
    line_total_cents=Column(Integer,nullable=False)
    event_id=Column(ForeignKey('events.id',ondelete='SET NULL'),nullable=True)
    membership_days=Column(Integer,nullable=True)

class CommercePayment(Row, Base):
    __tablename__='commerce_payments'
    order_id=Column(ForeignKey('commerce_orders.id',ondelete='RESTRICT'),nullable=False,index=True)
    provider=Column(String(40),nullable=False,default='unconfigured')
    status=Column(String(24),nullable=False,default='not_configured',index=True)
    amount_cents=Column(Integer,nullable=False)
    currency=Column(String(3),nullable=False,default='CNY')
    provider_payment_id=Column(String(120),nullable=True,unique=True)
    idempotency_key=Column(String(80),nullable=False,unique=True)
    message=Column(String(300),nullable=False,default='')

class MembershipEntitlement(Row, Base):
    __tablename__='membership_entitlements'
    user_id=Column(ForeignKey('users.id',ondelete='CASCADE'),nullable=False,index=True)
    pet_id=Column(ForeignKey('pets.id',ondelete='CASCADE'),nullable=False,index=True)
    order_item_id=Column(ForeignKey('commerce_order_items.id',ondelete='RESTRICT'),nullable=False,unique=True)
    membership_key=Column(String(40),nullable=False)
    starts_at=Column(DateTime,nullable=False)
    ends_at=Column(DateTime,nullable=False)
    status=Column(String(20),nullable=False,default='active',server_default='active')

class CpsClick(Row, Base):
    __tablename__='commerce_cps_clicks'
    product_id=Column(ForeignKey('commerce_products.id',ondelete='RESTRICT'),nullable=False,index=True)
    user_id=Column(ForeignKey('users.id',ondelete='SET NULL'),nullable=True,index=True)
    pet_id=Column(ForeignKey('pets.id',ondelete='SET NULL'),nullable=True,index=True)
    destination_url=Column(String(1000),nullable=False)


class MemorialLead(Row, Base):
    __tablename__='memorial_service_leads'
    user_id=Column(ForeignKey('users.id',ondelete='CASCADE'),nullable=False,index=True)
    pet_id=Column(ForeignKey('pets.id',ondelete='SET NULL'),nullable=True,index=True)
    contact_name=Column(String(80),nullable=False)
    phone=Column(String(32),nullable=False)
    city=Column(String(80),nullable=False)
    intent_type=Column(String(32),nullable=False)
    budget_range=Column(String(40),nullable=False,default='')
    preferred_contact_time=Column(String(80),nullable=False,default='')
    message=Column(Text,nullable=False,default='')
    source=Column(String(80),nullable=False,default='memorial_service_interest')
    consent_at=Column(DateTime,nullable=False)
    consent_withdrawn_at=Column(DateTime,nullable=True)
    status=Column(String(24),nullable=False,default='pending',index=True)
    assigned_to=Column(ForeignKey('users.id',ondelete='SET NULL'),nullable=True,index=True)

class MemorialLeadFollowup(Row, Base):
    __tablename__='memorial_lead_followups'
    lead_id=Column(ForeignKey('memorial_service_leads.id',ondelete='CASCADE'),nullable=False,index=True)
    actor_user_id=Column(ForeignKey('users.id',ondelete='SET NULL'),nullable=True)
    note=Column(Text,nullable=False)
    status=Column(String(24),nullable=False,default='')


class MemorialPage(Row, Base):
    __tablename__='memorial_pages'
    pet_id=Column(ForeignKey('pets.id',ondelete='SET NULL'),nullable=True,unique=True,index=True)
    owner_user_id=Column(ForeignKey('users.id',ondelete='CASCADE'),nullable=False,index=True)
    pet_name=Column(String(80),nullable=False)
    pet_species=Column(String(10),nullable=False)
    pet_birthday=Column(String(10),nullable=False,default='')
    memorial_text=Column(Text,nullable=False,default='')
    visibility=Column(String(16),nullable=False,default='private',server_default='private',index=True)
    share_token=Column(String(64),nullable=False,unique=True,index=True)
    timeline_json=Column(Text,nullable=False,default='[]')
    generated_at=Column(DateTime,nullable=False,default=now)
    preserved_after_pet_delete=Column(Boolean,nullable=False,default=False,server_default='0')

class MemorialInteraction(Row, Base):
    __tablename__='memorial_interactions'
    page_id=Column(ForeignKey('memorial_pages.id',ondelete='CASCADE'),nullable=False,index=True)
    kind=Column(String(12),nullable=False)
    visitor_key=Column(String(64),nullable=False)
    user_id=Column(ForeignKey('users.id',ondelete='SET NULL'),nullable=True,index=True)
    __table_args__=(UniqueConstraint('page_id','kind','visitor_key',name='uq_memorial_interaction_visitor'),)
