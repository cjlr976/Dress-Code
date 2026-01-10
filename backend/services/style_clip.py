from transformers import CLIPProcessor, CLIPModel
from PIL import Image
from pathlib import Path
import torch

# load once
_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
_proc = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
_labels = ["casual", "formal", "sporty", "streetwear", "business-casual"]

def predict_style(img_path: Path):
    image = Image.open(img_path).convert("RGB")
    inputs = _proc(text=_labels, images=image, return_tensors="pt", padding=True)
    with torch.no_grad():
        out = _model(**inputs)
        scores = out.logits_per_image.softmax(dim=1).squeeze()
    top = torch.topk(scores, k=2)
    return [{"label": _labels[i], "score": float(scores[i])} for i in top.indices]