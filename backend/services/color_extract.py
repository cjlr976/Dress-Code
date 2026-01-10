import cv2, numpy as np
from pathlib import Path

def dominant_colors(img_path: Path, k=3):
    img = cv2.imread(str(img_path))
    if img is None:
        return []
    data = img.reshape((-1,3))
    data = np.float32(data)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
    _, labels, centers = cv2.kmeans(data, k, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
    centers = np.uint8(centers)
    counts = np.bincount(labels.flatten())
    # return top colors as RGB
    order = np.argsort(counts)[::-1]
    return [centers[i].tolist()[::-1] for i in order]  # BGR→RGB