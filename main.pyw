import json
import tkinter as tk
from tkinter import filedialog
from pathlib import Path
from PIL import Image, ImageDraw
from widget import DesktopImageWidget

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
CONFIG_PATH = BASE_DIR / "config.json"
DEFAULT_IMAGE_PATH = ASSETS_DIR / "target.png"

DEFAULT_CONFIG = {
    "image_path": str(DEFAULT_IMAGE_PATH),
    "x": 200,
    "y": 200,
    "scale": 1.0,
    "locked": False,
}


def load_config() -> dict:
    if CONFIG_PATH.is_file():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
                return {**DEFAULT_CONFIG, **saved}
        except (json.JSONDecodeError, OSError):
            pass
    return dict(DEFAULT_CONFIG)


def save_config(config: dict):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def ensure_initial_image(config: dict) -> dict:
    """설정된 이미지가 없을 경우 사용자에게 선택받거나 기본 샘플 이미지를 생성합니다."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    img_path = Path(config.get("image_path", ""))

    if img_path.is_file():
        return config

    # 임시 숨김 루트 창으로 파일 선택 대화상자 표시
    temp_root = tk.Tk()
    temp_root.withdraw()
    selected = filedialog.askopenfilename(
        title="바탕화면에 띄울 첫 이미지를 선택해 주세요",
        filetypes=[
            ("이미지 파일", "*.png *.jpg *.jpeg *.webp *.gif *.bmp"),
            ("모든 파일", "*.*"),
        ],
    )
    temp_root.destroy()

    if selected:
        config["image_path"] = selected
    else:
        # 선택을 취소한 경우 기본 샘플 원형 스티커 생성
        sample = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
        draw = ImageDraw.Draw(sample)
        draw.ellipse((10, 10, 170, 170), fill=(70, 130, 230, 255))
        sample.save(DEFAULT_IMAGE_PATH)
        config["image_path"] = str(DEFAULT_IMAGE_PATH)

    save_config(config)
    return config


def main():
    config = load_config()
    config = ensure_initial_image(config)

    app = DesktopImageWidget(config=config, on_save_callback=save_config)
    app.run()


if __name__ == "__main__":
    main()