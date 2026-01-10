"""
Pydantic schemas for request/response validation.
"""
from typing import List, Optional
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ItemResponse(BaseModel):
    """Response schema for wardrobe item."""
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    type: Optional[str] = None
    brand: Optional[str] = None
    colors: Optional[List[str]] = None
    style_tags: Optional[List[str]] = None
    season_tags: Optional[List[str]] = None
    image_url: str
    processed_image_url:  Optional[str] = None
    created_at: datetime


class ItemCreateResponse(ItemResponse):
    """Response schema for newly created item."""
    pass


class ItemListResponse(BaseModel):
    """Response schema for list of items."""
    items: List[ItemResponse]
    total: int = Field(description="Total number of items returned")


class SearchRequest(BaseModel):
    """Request schema for semantic search."""
    query: Optional[str] = Field(None, description="Semantic text query")
    item_type: Optional[str] = Field(None, max_length=50)
    brand: Optional[str] = Field(None, max_length=80)
    color: Optional[str] = Field(None, max_length=30)
    style:  Optional[str] = Field(None, max_length=50)
    season: Optional[str] = Field(None, max_length=20)
    limit: int = Field(50, ge=1, le=100, description="Maximum results to return")
    
    @field_validator('item_type', 'brand', 'color', 'style', 'season')
    @classmethod
    def lowercase_strings(cls, v:  Optional[str]) -> Optional[str]:
        """Convert filter strings to lowercase."""
        return v.lower() if v else v


class SearchResponse(BaseModel):
    """Response schema for search results."""
    items: List[ItemResponse]
    total: int = Field(description="Number of items returned")
    query: Optional[str] = Field(None, description="Original search query")


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    timestamp: datetime
    version:  str = "1.0.0"


class ErrorResponse(BaseModel):
    """Standard error response."""
    detail: str
    error_code: Optional[str] = None