"""
Text embedding service for semantic search using CLIP.
"""
from typing import Optional

import numpy as np
import torch
from transformers import CLIPProcessor, CLIPModel


class EmbeddingError(Exception):
    """Exception raised for embedding errors."""
    pass


class CLIPTextEmbedder:
    """
    CLIP text encoder for semantic search.
    
    Uses OpenAI's CLIP model to encode text queries into the same
    embedding space as the image features.
    """
    
    def __init__(self, model_name: str = "openai/clip-vit-large-patch14"):
        """
        Initialize CLIP model.
        
        Args:
            model_name: HuggingFace model identifier
        """
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
        try:
            self.model = CLIPModel.from_pretrained(model_name).to(self.device)
            self.processor = CLIPProcessor. from_pretrained(model_name)
            self.model.eval()
        except Exception as e:
            raise EmbeddingError(f"Failed to load CLIP model: {str(e)}")
        
        self.embedding_dim = self.model.config.projection_dim
    
    def encode_text(self, text: str) -> np.ndarray:
        """
        Encode text into embedding vector.
        
        Args:
            text: Input text query
            
        Returns:
            Embedding vector (normalized)
        """
        try:
            # Process text
            inputs = self.processor(
                text=[text],
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=77,
            ).to(self.device)
            
            # Get text features
            with torch.no_grad():
                text_features = self.model.get_text_features(**inputs)
            
            # Normalize
            text_features = text_features / text_features.norm(dim=-1, keepdim=True)
            
            return text_features.cpu().numpy().squeeze()
            
        except Exception as e: 
            raise EmbeddingError(f"Text encoding failed: {str(e)}")


# Global embedder instance (lazy loaded)
_embedder_instance: Optional[CLIPTextEmbedder] = None


def _get_embedder() -> CLIPTextEmbedder:
    """Get or initialize embedder instance."""
    global _embedder_instance
    if _embedder_instance is None:
        _embedder_instance = CLIPTextEmbedder()
    return _embedder_instance


def get_text_embedding(text: str) -> np.ndarray:
    """
    Get embedding for text query.
    
    Args:
        text: Input text
        
    Returns:
        Embedding vector
        
    Raises:
        EmbeddingError: If encoding fails
    """
    if not text or not text.strip():
        raise EmbeddingError("Empty text query")
    
    embedder = _get_embedder()
    return embedder.encode_text(text. strip())
```