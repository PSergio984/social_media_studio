# mypy: ignore-errors
"""
SQLAlchemy models — Decision from #4
Mirrors schema.sql; use with DATABASE_URL=sqlite:///./app.db
"""
from sqlalchemy import Column, String, Text, DateTime, CheckConstraint, ForeignKey, Index, func
from sqlalchemy.orm import declarative_base, relationship
import uuid

Base = declarative_base()  # type: ignore[misc]

def gen_id() -> str:
    return str(uuid.uuid4())

class Post(Base):  # type: ignore[valid-type,misc]
    __tablename__ = "posts"
    id = Column(String, primary_key=True, default=gen_id)
    sourceUrl = Column(String, nullable=True)
    markdown = Column(Text, nullable=False)
    sourceOfTruthHash = Column(String, nullable=True)
    createdAt = Column(DateTime, server_default=func.current_timestamp())
    variants = relationship("Variant", back_populates="post", cascade="all, delete-orphan")

class Variant(Base):  # type: ignore[valid-type,misc]
    __tablename__ = "variants"
    __table_args__ = (
        CheckConstraint("platform IN ('discord','mock_x','mock_linkedin')", name="ck_variant_platform"),
        CheckConstraint("status IN ('draft','approved','rejected','published')", name="ck_variant_status"),
        Index("idx_variants_postId", "postId"),
        Index("idx_variants_platform_status", "platform", "status"),
    )
    id = Column(String, primary_key=True, default=gen_id)
    postId = Column(String, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    platform = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    tone = Column(String, nullable=False)
    status = Column(String, nullable=False, default="draft")
    constraintResult = Column(Text, nullable=True)  # JSON string
    createdAt = Column(DateTime, server_default=func.current_timestamp())
    updatedAt = Column(DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp())
    post = relationship("Post", back_populates="variants")
    slots = relationship("Slot", back_populates="variant", cascade="all, delete-orphan")

class Slot(Base):  # type: ignore[valid-type,misc]
    __tablename__ = "slots"
    __table_args__ = (
        CheckConstraint("status IN ('pending','publishing','published','failed')", name="ck_slot_status"),
        Index("idx_slots_variantId", "variantId"),
        Index("idx_slots_scheduledAt_status", "scheduledAt", "status"),
    )
    id = Column(String, primary_key=True, default=gen_id)
    variantId = Column(String, ForeignKey("variants.id", ondelete="CASCADE"), nullable=False)
    scheduledAt = Column(DateTime, nullable=False)
    status = Column(String, nullable=False, default="pending")
    createdAt = Column(DateTime, server_default=func.current_timestamp())
    variant = relationship("Variant", back_populates="slots")

class PublishAttempt(Base):  # type: ignore[valid-type,misc]
    __tablename__ = "publish_attempts"
    __table_args__ = (
        CheckConstraint("result IN ('success','failure')", name="ck_attempt_result"),
        Index("idx_attempts_slotId", "slotId"),
        Index("idx_attempts_variantId", "variantId"),
    )
    id = Column(String, primary_key=True, default=gen_id)
    idempotencyKey = Column(String, nullable=False, unique=True)
    slotId = Column(String, ForeignKey("slots.id", ondelete="CASCADE"), nullable=False)
    variantId = Column(String, ForeignKey("variants.id", ondelete="CASCADE"), nullable=False)
    platform = Column(String, nullable=False)
    attemptAt = Column(DateTime, server_default=func.current_timestamp())
    result = Column(String, nullable=False)
    liveUrl = Column(String, nullable=True)
    responseJson = Column(Text, nullable=True)
