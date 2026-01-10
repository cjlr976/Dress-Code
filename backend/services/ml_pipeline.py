"""
ML processing pipeline for clothing images.
Combines background removal, CLIP classification, and feature extraction.
"""
import io
from typing import Optional, List
from dataclasses import dataclass

import numpy as np
from PIL import Image
import torch
from torchvision import models, transforms
from transformers import CLIPProcessor, CLIPModel
from rembg import remove


class MLProcessingError(Exception):
    """Raised when ML processing fails."""
    pass


@dataclass
class MLProcessingResult:
    """Result from ML pipeline."""
    processed_image_bytes: bytes
    type: Optional[str]
    colors: List[str]
    style_tags: List[str]
    season_tags: List[str]
    embedding: np.ndarray


# Global model cache (load once)
_clip_model = None
_clip_processor = None
_resnet_model = None
_resnet_transform = None


def _init_models():
    """Lazy load ML models."""
    global _clip_model, _clip_processor, _resnet_model, _resnet_transform
    
    if _clip_model is None: 
        _clip_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
        _clip_processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
        _clip_model.eval()
    
    if _resnet_model is None:
        # ResNet-50 for feature extraction (2048-dim)
        _resnet_model = models.resnet50(weights=models.ResNet50_Weights.IMAGENET1K_V2)
        _resnet_model.eval()
        
        # Remove final classification layer to get features
        _resnet_model = torch.nn.Sequential(*list(_resnet_model.children())[:-1])
        
        _resnet_transform = transforms. Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])


def process_image_pipeline(image_bytes: bytes) -> MLProcessingResult:
    """
    Process clothing image through full ML pipeline.
    
    Steps:
    1. Remove background
    2. Extract ResNet-50 features (2048-dim embedding)
    3. Classify type, style, season with CLIP
    4. Extract dominant colors
    
    Args:
        image_bytes: Input image bytes
        
    Returns: 
        MLProcessingResult with all extracted features
        
    Raises:
        MLProcessingError: If processing fails
    """
    try:
        _init_models()
        
        # 1. Remove background
        output_bytes = remove(image_bytes)
        output_image = Image.open(io. BytesIO(output_bytes)).convert("RGB")
        
        # 2. Extract ResNet features
        resnet_input = _resnet_transform(output_image).unsqueeze(0)
        with torch.no_grad():
            features = _resnet_model(resnet_input)
            embedding = features.squeeze().numpy()  # Shape: (2048,)
        
        # 3. CLIP classification
        type_labels = ["shirt", "pants", "dress", "jacket", "shoes", "skirt", "shorts", "sweater"]
        style_labels = ["casual", "formal", "sporty", "business", "streetwear", "vintage"]
        season_labels = ["summer", "winter", "spring", "fall", "all-season"]
        
        type_result = _clip_classify(output_image, type_labels, top_k=1)
        style_result = _clip_classify(output_image, style_labels, top_k=2)
        season_result = _clip_classify(output_image, season_labels, top_k=1)
        
        # 4. Color extraction (basic implementation)
        colors = _extract_colors(output_image)
        
        # Convert processed image back to bytes
        output_buf = io.BytesIO()
        output_image.save(output_buf, format='PNG')
        processed_bytes = output_buf.getvalue()
        
        return MLProcessingResult(
            processed_image_bytes=processed_bytes,
            type=type_result[0] if type_result else None,
            colors=colors,
            style_tags=style_result,
            season_tags=season_result,
            embedding=embedding,
        )
        
    except Exception as e:
        raise MLProcessingError(f"ML processing failed: {e}")


def _clip_classify(image: Image.Image, labels: List[str], top_k: int = 1) -> List[str]:
    """Classify image using CLIP."""
    inputs = _clip_processor(
        text=labels,
        images=image,
        return_tensors="pt",
        padding=True
    )
    
    with torch.no_grad():
        outputs = _clip_model(**inputs)
        probs = outputs.logits_per_image.softmax(dim=1).squeeze()
    
    top_indices = torch.topk(probs, k=min(top_k, len(labels))).indices
    return [labels[i] for i in top_indices]


def _extract_colors(image: Image.Image, k: int = 3) -> List[str]:
    """
    Extract dominant colors using simple quantization.
    
    Note: For production, use k-means clustering with OpenCV. 
    This is a simplified version using PIL.
    """
    # Convert to RGB and get dominant colors via quantization
    img_small = image.resize((150, 150))
    img_quantized = img_small.quantize(colors=k, method=2)
    palette = img_quantized.getpalette()[:k*3]
    
    # Convert RGB values to color names (simplified)
    color_names = []
    for i in range(0, len(palette), 3):
        r, g, b = palette[i: i+3]
        color_name = _rgb_to_name(r, g, b)
        if color_name not in color_names:
            color_names.append(color_name)
    
    return color_names[: 3]


def _rgb_to_name(r: int, g:  int, b: int) -> str:
    """Convert RGB to basic color name (simplified)."""
    if r > 200 and g > 200 and b > 200:
        return "white"
    elif r < 50 and g < 50 and b < 50:
        return "black"
    elif r > g and r > b:
        return "red"
    elif g > r and g > b:
        return "green"
    elif b > r and b > g: 
        return "blue"
    elif r > 150 and g > 150:
        return "yellow"
    elif r > 100 and b > 100:
        return "purple"
    elif g > 100 and b > 100:
        return "cyan"
    else:
        return "gray"