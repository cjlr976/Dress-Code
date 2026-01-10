import os
from typing import Optional, Annotated

from fastapi import (
    FastAPI, 
    UploadFile, 
    File, 
    Depends,
    Form,
    HTTPException,
    Query,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from datetime import datetime, timezone
from sqlalchemy import select, and_, func
from sqlalchemy.orm import Session
from database import get_db
from services.storage import S3StorageService
from services.ml_pipeline import process_image_pipeline, MLProcessingError
from services.embedding import get_text_embedding, EmbeddingError
from auth import get_current_user

# Dependency injection
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[str, Depends(get_current_user)]

from schemas import (
    ItemResponse,
    ItemCreateResponse,
    ItemListResponse,
    SearchResponse,
    HealthResponse,
    ErrorResponse,
)
from models import Base, WardrobeItem

app = FastAPI(
    title="Wardrobe Organizer API",
    description="ML-powered clothing organization with semantic search",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Constants
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/jpg",
}


def _parse_csv_tags(raw: Optional[str]) -> list[str]:
    """Convert comma-separated form values into a lowercase list."""
    if not raw:
        return []
    return [part.strip().lower() for part in raw.split(",") if part.strip()]


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["System"],
)
def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="ok",
        timestamp=datetime.now(timezone.utc),
    )


@app.post(
    "/items",
    response_model=ItemCreateResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Items"],
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
    },
)
async def create_item(
    image: UploadFile = File(... , description="Clothing image to upload"),
    category: Optional[str] = Form(None, description="Override clothing category/type"),
    brand: Optional[str] = Form(None, description="Brand or label for the item"),
    color_tags: Optional[str] = Form(None, description="Comma-separated colors"),
    style_tags: Optional[str] = Form(None, description="Comma-separated styles"),
    season_tags: Optional[str] = Form(None, description="Comma-separated seasons"),
    user_id: CurrentUser = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    """
    Upload a new clothing item with automatic ML processing.
    
    Processing includes:
    - Background removal
    - Clothing type classification
    - Color detection
    - Style and season tagging
    - Feature embedding extraction
    
    Accepted formats: JPEG, PNG, WebP
    Max size: 10MB
    """
    # Validate content type
    if image.content_type not in ALLOWED_CONTENT_TYPES:  
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed: {', '.join(ALLOWED_CONTENT_TYPES)}",
        )
    
    # Read image bytes
    img_bytes = await image.read()
    
    # Validate file size
    if len(img_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum size: {MAX_FILE_SIZE / 1024 / 1024}MB",
        )
    
    # Validate non-empty file
    if len(img_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty file uploaded",
        )
    
    try:
        # Process image through ML pipeline
        result = process_image_pipeline(img_bytes)
    except MLProcessingError as e:  
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Image processing failed: {str(e)}",
        )
    except Exception as e:
        print(f"Unexpected ML pipeline error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Image processing failed",
        )
    
    try:
        # Upload to S3
        storage = S3StorageService()
        
        original_url = storage.upload_bytes(
            img_bytes,
            user_id=user_id,
            file_extension=".jpg",
            content_type=image.content_type or "image/jpeg",
        )
        
        processed_url = storage.upload_bytes(
            result.processed_image_bytes,
            user_id=user_id,
            file_extension=".png",
            content_type="image/png",
        )
    except Exception as e:
        print(f"Storage upload error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload images to storage",
        )
    
    # Normalize to lowercase for case-insensitive filtering
    colors_lower = [c.lower() for c in (result.colors or [])]
    style_lower = [s.lower() for s in (result.style_tags or [])]
    season_lower = [s.lower() for s in (result.season_tags or [])]
    user_colors = _parse_csv_tags(color_tags)
    user_styles = _parse_csv_tags(style_tags)
    user_seasons = _parse_csv_tags(season_tags)
    brand_value = brand.strip().lower() if brand else None
    type_value = category.strip().lower() if category else ((result.type or "").lower() if result.type else None)

    colors_lower = sorted(set(colors_lower + user_colors))
    style_lower = sorted(set(style_lower + user_styles))
    season_lower = sorted(set(season_lower + user_seasons))
    
    try:
        # Create database record
        item = WardrobeItem(
            user_id=user_id,
            type=type_value,
            brand=brand_value,
            colors=colors_lower,
            style_tags=style_lower,
            season_tags=season_lower,
            image_url=original_url,
            processed_image_url=processed_url,
            embedding=result.embedding.tolist(),  # Convert numpy to list
        )
        
        db.add(item)
        db.commit()
        db.refresh(item)
        
        return ItemCreateResponse.model_validate(item)
        
    except Exception as e:
        db.rollback()
        print(f"Database error: {e}")
        # Attempt cleanup of uploaded files
        try:
            storage.delete_by_url(original_url)
            storage.delete_by_url(processed_url)
        except Exception:  
            pass  # Best effort cleanup
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save item",
        )


@app.delete(
    "/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Items"],
    responses={
        401: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
    },
)
def delete_item(
    item_id: str,
    user_id: CurrentUser,
    db: DbSession,
):
    """
    Delete a wardrobe item.
    
    Also removes associated images from S3 storage.
    """
    # Fetch and verify ownership
    item = db.get(WardrobeItem, item_id)
    
    if not item or item.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Item not found",
        )
    
    # Store URLs for cleanup
    original_url = item.image_url
    processed_url = item.processed_image_url
    
    try:  
        # Delete from database
        db.delete(item)
        db.commit()
        
        # Clean up storage (best effort)
        try:
            storage = S3StorageService()
            if original_url:
                storage.delete_by_url(original_url)
            if processed_url:
                storage.delete_by_url(processed_url)
        except Exception as e:
            print(f"Storage cleanup warning: {e}")
            # Don't fail the request if storage cleanup fails
        
        return None
        
    except Exception as e:
        db.rollback()
        print(f"Delete error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete item",
        )


@app.get(
    "/search",
    response_model=SearchResponse,
    tags=["Search"],
    responses={401: {"model": ErrorResponse}},
)
def search_items(
    user_id: CurrentUser,
    db: DbSession,
    q: Optional[str] = Query(None, description="Semantic text query"),
    item_type: Optional[str] = Query(None, max_length=50),
    brand: Optional[str] = Query(None, max_length=80),
    color: Optional[str] = Query(None, max_length=30),
    style: Optional[str] = Query(None, max_length=50),
    season: Optional[str] = Query(None, max_length=20),
    limit: int = Query(50, ge=1, le=100),
):
    """
    Search wardrobe items with optional filters and semantic search.
    
    Filters:
    - item_type:  Clothing type (e.g., 'shirt', 'pants')
    - color: Color filter (e.g., 'blue', 'red')
    - style: Style tag (e.g., 'casual', 'formal')
    - season: Season tag (e.g., 'summer', 'winter')
    - q:  Semantic text query (e.g., "blue summer dress")
    
    When semantic query is provided, results are ranked by similarity.  
    """
    # Build filters
    filters = [WardrobeItem.user_id == user_id]
    
    if item_type:  
        filters.append(WardrobeItem.type == item_type.lower())
    
    if brand:
        filters.append(WardrobeItem.brand == brand.lower())
    
    if color:
        filters.append(WardrobeItem.colors.contains([color.lower()]))
    
    if style:
        filters.append(WardrobeItem.style_tags.contains([style.lower()]))
    
    if season: 
        filters.append(WardrobeItem.season_tags.contains([season.lower()]))
    
    # Base query with filters
    stmt = select(WardrobeItem).where(and_(*filters))
    
    # Apply semantic search if query provided
    if q and q.strip():
        try:
            query_embedding = get_text_embedding(q)
            stmt = stmt.order_by(
                WardrobeItem.embedding.cosine_distance(query_embedding.tolist())
            ).limit(limit)
        except EmbeddingError as e:
            print(f"Embedding error: {e}")
            # Fall back to regular search without ranking
            stmt = stmt.limit(limit)
    else:
        # No semantic search, just return recent items
        stmt = stmt.order_by(WardrobeItem.created_at.desc()).limit(limit)
    
    # Execute query
    items = db.execute(stmt).scalars().all()
    
    return SearchResponse(
        items=[ItemResponse.model_validate(i) for i in items],
        total=len(items),
        query=q,
    )


@app.get(
    "/stats",
    tags=["System"],
    responses={401: {"model": ErrorResponse}},
)
def get_user_stats(
    user_id: CurrentUser,
    db: DbSession,
):
    """Get statistics about user's wardrobe."""
    total = db.execute(
        select(func.count(WardrobeItem.id)).where(WardrobeItem.user_id == user_id)
    ).scalar()
    
    # Count by type
    type_counts = db.execute(
        select(WardrobeItem.type, func.count(WardrobeItem.id))
        .where(WardrobeItem.user_id == user_id)
        .group_by(WardrobeItem.type)
    ).all()
    
    return {
        "total_items": total,
        "by_type": {type_name: count for type_name, count in type_counts if type_name},
    }


if __name__ == "__main__": 
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)