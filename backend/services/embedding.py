"""
Text embedding generation for semantic search.
Uses CLIP text encoder. 
"""
import numpy as np
import torch
from transformers import CLIPModel, CLIPTokenizer


class EmbeddingError(Exception):
    """Raised when embedding generation fails."""
    pass


# Global model cache
_text_model = None
_tokenizer = None


def _init_text_model():
    """Lazy load CLIP text encoder."""
    global _text_model, _tokenizer
    
    if _text_model is None:
        _text_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
        _tokenizer = CLIPTokenizer.from_pretrained("openai/clip-vit-base-patch32")
        _text_model.eval()


def get_text_embedding(text: str) -> np.ndarray:
    """
    Generate text embedding for semantic search.
    
    Note: This uses CLIP's text encoder (512-dim) but pads to 2048-dim
    to match ResNet embeddings in the database.
    
    Args:
        text: Search query text
        
    Returns:
        Embedding vector (2048-dim, zero-padded)
        
    Raises: 
        EmbeddingError: If embedding generation fails
    """
    try:
        _init_text_model()
        
        inputs = _tokenizer([text], padding=True, return_tensors="pt")
        
        with torch.no_grad():
            text_features = _text_model. get_text_features(**inputs)
            embedding = text_features.squeeze().numpy()  # Shape: (512,)
        
        # Pad to 2048 dimensions to match ResNet
        padded = np.zeros(2048, dtype=np.float32)
        padded[: 512] = embedding
        
        return padded
        
    except Exception as e:
        raise EmbeddingError(f"Text embedding failed: {e}")