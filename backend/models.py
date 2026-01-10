"""
SQLAlchemy ORM models for wardrobe items.
Uses pgvector for embedding storage and similarity search.
"""
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import Column, String, DateTime, ARRAY, Text, Index
from sqlalchemy.orm import DeclarativeBase
from pgvector.sqlalchemy import Vector


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""
    pass


# Embedding dimension for ResNet-50 DeepFashion model
# DeepFashion feature extraction typically uses 2048-dim from ResNet-50
EMBEDDING_DIM = 2048


class WardrobeItem(Base):
    """
    Represents a clothing item in user's wardrobe.
    
    Attributes:
        id:  Unique identifier (UUID)
        user_id: Firebase user ID
        type:  Clothing type (e.g., 'shirt', 'pants', 'dress')
        brand: Brand or label for the garment
        colors: List of detected colors
        style_tags: Style classifications (e.g., 'casual', 'formal')
        season_tags:  Seasonal appropriateness (e.g., 'summer', 'winter')
        image_url: Original uploaded image URL
        processed_image_url: Background-removed image URL
        embedding: Feature vector from ResNet-50 DeepFashion model
        created_at: Timestamp when item was added
    """
    __tablename__ = "wardrobe_items"
    
    # Primary key
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        nullable=False
    )
    
    # User association
    user_id = Column(String(128), index=True, nullable=False)
    
    # Attributes (stored lowercase for case-insensitive search)
    type = Column(String(50), index=True)
    brand = Column(String(80), index=True)
    colors = Column(ARRAY(String(30)))
    style_tags = Column(ARRAY(String(50)))
    season_tags = Column(ARRAY(String(20)))
    
    # Image URLs
    image_url = Column(Text, nullable=False)
    processed_image_url = Column(Text)
    
    # Feature embedding from ResNet-50 DeepFashion
    embedding = Column(Vector(EMBEDDING_DIM))
    
    # Timestamps
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
        nullable=False
    )
    
    # Indexes for efficient queries
    __table_args__ = (
        Index('ix_wardrobe_items_user_type', 'user_id', 'type'),
        Index('ix_wardrobe_items_user_created', 'user_id', 'created_at'),
        # Vector similarity index (HNSW for approximate nearest neighbor)
        Index(
            'ix_wardrobe_items_embedding_hnsw',
            'embedding',
            postgresql_using='hnsw',
            postgresql_with={'m': 16, 'ef_construction': 64},
            postgresql_ops={'embedding': 'vector_cosine_ops'}
        ),
    )
    
    def __repr__(self) -> str:
        return f"<WardrobeItem(id={self.id}, type={self.type}, user_id={self.user_id})>"