import subprocess
from pathlib import Path
import shutil
import tempfile

def remove_bg(img_path: Path) -> Path:
    out_path = Path(tempfile.gettempdir()) / f"{img_path.stem}_nobg.png"
    # rembg CLI for speed; could also use python API
    subprocess.run(["rembg", "i", str(img_path), str(out_path)], check=True)
    return out_path