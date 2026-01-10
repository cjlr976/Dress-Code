"""
ML pipeline for clothing image processing using ResNet-50 trained on DeepFashion. 

Processing steps:
1. Background removal using rembg (U2-Net)
2. Clothing type classification
3. Color detection
4. Style and season tagging
5. Feature embedding extraction
"""
import io
from dataclasses import dataclass
from typing import List, Optional

import numpy as np
import torch
from PIL import Image
from rembg import remove
from torchvision import transforms
from torchvision.models import resnet50, ResNet50_Weights
import cv2
from sklearn.cluster import KMeans


class MLProcessingError(Exception):
    """Exception raised for ML processing errors."""
    pass


@dataclass
class MLProcessingResult:
    """Result of ML pipeline processing."""
    type: Optional[str]
    colors: List[str]
    style_tags: List[str]
    season_tags:  List[str]
    embedding:  np.ndarray  # Feature vector from ResNet
    processed_image_bytes: bytes  # PNG with background removed


# DeepFashion category mapping (46 categories)
DEEPFASHION_CATEGORIES = [
    "Shirt", "Sweater", "Cardigan", "Jacket", "Vest", "Pants", "Shorts",
    "Skirt", "Coat", "Dress", "Jumpsuit", "Cape", "Glasses", "Hat",
    "Headband", "Tie", "Glove", "Watch", "Belt", "Leg Warmer", "Tights",
    "Sock", "Shoe", "Bag", "Scarf", "Umbrella", "Hood", "Collar",
    "Lapel", "Epaulette", "Sleeve", "Pocket", "Neckline", "Buckle",
    "Zipper", "Applique", "Bead", "Bow", "Flower", "Fringe", "Ribbon",
    "Rivet", "Ruffle", "Sequin", "Tassel", "Other"
]

# Color names for dominant color detection
COLOR_NAMES = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "red": (255, 0, 0),
    "blue": (0, 0, 255),
    "green": (0, 255, 0),
    "yellow": (255, 255, 0),
    "orange": (255, 165, 0),
    "pink": (255, 192, 203),
    "purple": (128, 0, 128),
    "brown": (165, 42, 42),
    "gray": (128, 128, 128),
    "beige": (245, 245, 220),
    "navy": (0, 0, 128),
    "burgundy": (128, 0, 32),
}


class ResNetDeepFashionModel:
    """
    ResNet-50 model fine-tuned on DeepFashion dataset. 
    
    In production, load your fine-tuned weights here.
    For now, uses pretrained ResNet-50 with custom classification head.
    """
    
    def __init__(self):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
        # Load ResNet-50 backbone
        self.model = resnet50(weights=ResNet50_Weights.IMAGENET1K_V2)
        
        # Replace classification head for DeepFashion categories
        num_features = self.model.fc.in_features
        self.model. fc = torch.nn.Linear(num_features, len(DEEPFASHION_CATEGORIES))
        
        # TODO: Load fine-tuned weights
        # checkpoint_path = os.getenv("DEEPFASHION_MODEL_PATH")
        # if checkpoint_path:
        #     self.model.load_state_dict(torch.load(checkpoint_path, map_location=self.device))
        
        self.model = self.model.to(self. device)
        self.model. eval()
        
        # Image preprocessing
        self.transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225]
            ),
        ])
    
    def extract_features(self, image:  Image.Image) -> np.ndarray:
        """
        Extract 2048-dimensional feature vector from ResNet-50.
        
        Args:
            image: PIL Image
            
        Returns:
            Feature vector (2048,)
        """
        # Preprocess
        img_tensor = self.transform(image).unsqueeze(0).to(self.device)
        
        # Extract features from penultimate layer
        with torch. no_grad():
            # Remove classification head temporarily
            features = torch.nn.Sequential(*list(self.model.children())[:-1])
            feature_vector = features(img_tensor)
            feature_vector = feature_vector.squeeze()
        
        return feature_vector.cpu().numpy()
    
    def classify(self, image: Image.Image) -> str:
        """
        Classify clothing type. 
        
        Args:
            image: PIL Image
            
        Returns:
            Predicted clothing category
        """
        img_tensor = self.transform(image).unsqueeze(0).to(self.device)
        
        with torch.no_grad():
            outputs = self.model(img_tensor)
            _, predicted = outputs.max(1)
        
        return DEEPFASHION_CATEGORIES[predicted.item()]


# Global model instance (lazy loaded)
_model_instance:  Optional[ResNetDeepFashionModel] = None


def _get_model() -> ResNetDeepFashionModel:
    """Get or initialize model instance."""
    global _model_instance
    if _model_instance is None:
        _model_instance = ResNetDeepFashionModel()
    return _model_instance


def remove_background(image_bytes: bytes) -> Image.Image:
    """
    Remove background from image using rembg (U2-Net).
    
    Args:
        image_bytes: Input image bytes
        
    Returns: 
        PIL Image with transparent background
    """
    try:
        # Remove background
        output_bytes = remove(image_bytes)
        
        # Convert to PIL Image
        image = Image.open(io.BytesIO(output_bytes)).convert("RGBA")
        
        return image
    except Exception as e:
        raise MLProcessingError(f"Background removal failed: {str(e)}")


def extract_dominant_colors(image:  Image.Image, n_colors: int = 3) -> List[str]:
    """
    Extract dominant colors from image using k-means clustering.
    
    Args:
        image: PIL Image
        n_colors: Number of colors to extract
        
    Returns:
        List of color names
    """
    try:
        # Convert to RGB and remove alpha channel
        if image.mode == "RGBA": 
            # Create white background
            background = Image.new("RGB", image.size, (255, 255, 255))
            background.paste(image, mask=image.split()[3])  # Use alpha as mask
            image = background
        elif image.mode != "RGB":
            image = image.convert("RGB")
        
        # Resize for faster processing
        image = image.resize((150, 150))
        
        # Convert to numpy array
        img_array = np.array(image)
        img_array = img_array. reshape(-1, 3)
        
        # Remove pure white pixels (background)
        mask = ~((img_array[:, 0] > 250) & (img_array[:, 1] > 250) & (img_array[:, 2] > 250))
        img_array = img_array[mask]
        
        if len(img_array) == 0:
            return ["white"]
        
        # K-means clustering
        kmeans = KMeans(n_clusters=min(n_colors, len(img_array)), random_state=42, n_init=10)
        kmeans.fit(img_array)
        
        # Get cluster centers (dominant colors)
        colors = kmeans.cluster_centers_. astype(int)
        
        # Map to color names
        color_names = []
        for color in colors:
            color_name = _find_closest_color(tuple(color))
            if color_name not in color_names:
                color_names.append(color_name)
        
        return color_names[: n_colors]
        
    except Exception as e:
        print(f"Color extraction warning: {e}")
        return []


def _find_closest_color(rgb: tuple) -> str:
    """Find closest named color to RGB value."""
    min_distance = float('inf')
    closest_color = "gray"
    
    for name, color_rgb in COLOR_NAMES.items():
        distance = sum((a - b) ** 2 for a, b in zip(rgb, color_rgb))
        if distance < min_distance:
            min_distance = distance
            closest_color = name
    
    return closest_color


def infer_style_tags(clothing_type: str, colors: List[str]) -> List[str]:
    """
    Infer style tags based on clothing type and colors.
    
    This is a simple heuristic.  In production, use a trained classifier.
    """
    tags = []
    
    # Type-based tags
    formal_items = {"Suit", "Blazer", "Dress Shirt", "Tie", "Coat"}
    casual_items = {"T-Shirt", "Jeans", "Shorts", "Sneakers", "Hoodie"}
    
    clothing_lower = clothing_type.lower()
    
    if any(item. lower() in clothing_lower for item in formal_items):
        tags.append("formal")
    elif any(item.lower() in clothing_lower for item in casual_items):
        tags.append("casual")
    
    # Color-based tags
    dark_colors = {"black", "navy", "gray", "brown"}
    bright_colors = {"yellow", "orange", "pink", "red"}
    
    if any(c in dark_colors for c in colors):
        tags.append("minimalist")
    if any(c in bright_colors for c in colors):
        tags.append("bold")
    
    # Default
    if not tags:
        tags.append("everyday")
    
    return tags


def infer_season_tags(clothing_type: str, colors:  List[str]) -> List[str]:
    """
    Infer season tags based on clothing type and colors.
    
    This is a simple heuristic. In production, use a trained classifier.
    """
    tags = []
    
    clothing_lower = clothing_type.lower()
    
    # Heavy/warm items
    winter_keywords = ["coat", "jacket", "sweater", "boot", "scarf"]
    if any(kw in clothing_lower for kw in winter_keywords):
        tags.extend(["winter", "fall"])
    
    # Light items
    summer_keywords = ["shorts", "tank", "sandal", "dress"]
    if any(kw in clothing_lower for kw in summer_keywords):
        tags.extend(["summer", "spring"])
    
    # Color-based
    warm_colors = {"orange", "red", "yellow", "burgundy"}
    cool_colors = {"blue", "white", "gray"}
    
    if any(c in warm_colors for c in colors):
        tags.append("fall")
    if any(c in cool_colors for c in colors):
        tags.append("summer")
    
    # All-season items
    if not tags:
        tags.extend(["spring", "summer", "fall", "winter"])
    
    return list(set(tags))  # Remove duplicates


def process_image_pipeline(image_bytes: bytes) -> MLProcessingResult:
    """
    Complete ML processing pipeline for clothing image.
    
    Args:
        image_bytes: Input image bytes
        
    Returns: 
        MLProcessingResult with all extracted information
        
    Raises:
        MLProcessingError: If processing fails
    """
    try:
        # 1. Load original image
        original_image = Image.open(io.BytesIO(image_bytes))
        
        # 2. Remove background
        processed_image = remove_background(image_bytes)
        
        # 3. Get model
        model = _get_model()
        
        # 4. Classify clothing type
        clothing_type = model. classify(original_image)
        
        # 5. Extract feature embedding
        embedding = model.extract_features(original_image)
        
        # 6. Extract dominant colors
        colors = extract_dominant_colors(processed_image)
        
        # 7. Infer style tags
        style_tags = infer_style_tags(clothing_type, colors)
        
        # 8. Infer season tags
        season_tags = infer_season_tags(clothing_type, colors)
        
        # 9. Convert processed image to bytes (PNG with transparency)
        output_buffer = io.BytesIO()
        processed_image.save(output_buffer, format="PNG")
        processed_bytes = output_buffer.getvalue()
        
        return MLProcessingResult(
            type=clothing_type,
            colors=colors,
            style_tags=style_tags,
            season_tags=season_tags,
            embedding=embedding,
            processed_image_bytes=processed_bytes,
        )
        
    except MLProcessingError: 
        raise
    except Exception as e:
        raise MLProcessingError(f"Image processing failed: {str(e)}")
```