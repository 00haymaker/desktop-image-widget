import ctypes
import tkinter as tk
from tkinter import filedialog
from pathlib import Path
from PIL import Image, ImageTk, ImageSequence

# 윈도우 투명 처리용 배경 키 색상
TRANSPARENT_COLOR = "#010203"


class DesktopImageWidget:
    def __init__(self, config: dict, on_save_callback):
        self.config = config
        self.on_save = on_save_callback

        self.root = tk.Tk()
        self.root.title("DesktopImageWidget")

        # 1. 테두리 제거 및 작업 표시줄 / Alt+Tab 숨김 설정 (Windows 전용)
        self.root.overrideredirect(True)
        self.root.attributes("-toolwindow", True)
        self.root.config(bg=TRANSPARENT_COLOR)
        self.root.attributes("-transparentcolor", TRANSPARENT_COLOR)

        # 초기 위치 설정
        x = self.config.get("x", 100)
        y = self.config.get("y", 100)
        self.root.geometry(f"+{x}+{y}")

        # 상태 변수
        self.locked = tk.BooleanVar(value=self.config.get("locked", False))
        self._drag_x = 0
        self._drag_y = 0
        self._frames = []
        self._frame_delays = []
        self._anim_job = None

        # 이미지 표시 라벨
        self.label = tk.Label(self.root, bg=TRANSPARENT_COLOR, bd=0, highlightthickness=0)
        self.label.pack()

        # 마우스 이벤트 바인딩 (좌클릭 드래그 / 우클릭 메뉴)
        self.label.bind("<ButtonPress-1>", self._on_drag_start)
        self.label.bind("<B1-Motion>", self._on_drag_motion)
        self.label.bind("<ButtonRelease-1>", self._on_drag_end)
        self.label.bind("<Button-3>", self._show_context_menu)

        # 우클릭 메뉴 구성
        self._build_context_menu()

        # 이미지 로드 및 바탕화면 레이어 고정 (Win + D 최소화 방지)
        self.load_image(self.config.get("image_path", ""))
        self._pin_to_desktop()

    def _pin_to_desktop(self):
        """위젯 창을 윈도우 바탕화면(Progman)에 연결해 Win + D에도 최소화되지 않게 합니다."""
        self.root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
        progman = ctypes.windll.user32.FindWindowW("Progman", None)
        if progman:
            set_window_long = getattr(
                ctypes.windll.user32,
                "SetWindowLongPtrW",
                ctypes.windll.user32.SetWindowLongW,
            )
            set_window_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
            set_window_long.restype = ctypes.c_void_p
            # GWLP_HWNDPARENT(-8): 소유자를 바탕화면 창으로 지정
            set_window_long(hwnd, -8, progman)

    def _build_context_menu(self):
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="이미지 변경...", command=self.change_image)
        self.menu.add_separator()
        self.menu.add_command(label="크기 확대 (+10%)", command=lambda: self.change_scale(0.1))
        self.menu.add_command(label="크기 축소 (-10%)", command=lambda: self.change_scale(-0.1))
        self.menu.add_command(label="원래 크기로 (100%)", command=self.reset_scale)
        self.menu.add_separator()
        self.menu.add_checkbutton(
            label="위치 잠금",
            variable=self.locked,
            command=self._toggle_lock,
        )
        self.menu.add_separator()
        self.menu.add_command(label="종료", command=self.quit)

    def _prepare_frame(self, pil_img: Image.Image, scale: float) -> ImageTk.PhotoImage:
        """투명 배경 PNG/GIF의 외곽선이 깨지지 않도록 키 색상과 합성 후 리사이즈합니다."""
        new_w = max(10, int(pil_img.width * scale))
        new_h = max(10, int(pil_img.height * scale))
        resized = pil_img.convert("RGBA").resize((new_w, new_h), Image.Resampling.LANCZOS)

        bg = Image.new("RGBA", resized.size, (1, 2, 3, 255))
        alpha = resized.getchannel("A")
        mask = alpha.point(lambda a: 255 if a >= 128 else 0)
        bg.paste(resized, (0, 0), mask)
        return ImageTk.PhotoImage(bg.convert("RGB"))

    def load_image(self, image_path: str):
        if self._anim_job:
            self.root.after_cancel(self._anim_job)
            self._anim_job = None

        path = Path(image_path)
        if not path.is_file():
            return

        self.config["image_path"] = str(path)
        scale = float(self.config.get("scale", 1.0))

        self._frames.clear()
        self._frame_delays.clear()

        with Image.open(path) as img:
            if getattr(img, "is_animated", False):
                for frame in ImageSequence.Iterator(img):
                    self._frames.append(self._prepare_frame(frame, scale))
                    self._frame_delays.append(frame.info.get("duration", 80))
                self._animate(0)
            else:
                photo = self._prepare_frame(img, scale)
                self._frames.append(photo)
                self.label.config(image=photo)

    def _animate(self, idx: int):
        if not self._frames:
            return
        self.label.config(image=self._frames[idx])
        next_idx = (idx + 1) % len(self._frames)
        delay = max(20, self._frame_delays[idx])
        self._anim_job = self.root.after(delay, self._animate, next_idx)

    # --- 마우스 드래그 이동 ---
    def _on_drag_start(self, event):
        if self.locked.get():
            return
        self._drag_x = event.x
        self._drag_y = event.y

    def _on_drag_motion(self, event):
        if self.locked.get():
            return
        new_x = self.root.winfo_x() + (event.x - self._drag_x)
        new_y = self.root.winfo_y() + (event.y - self._drag_y)
        self.root.geometry(f"+{new_x}+{new_y}")

    def _on_drag_end(self, event):
        if self.locked.get():
            return
        self.config["x"] = self.root.winfo_x()
        self.config["y"] = self.root.winfo_y()
        self.on_save(self.config)

    # --- 우클릭 메뉴 기능 ---
    def _show_context_menu(self, event):
        self.menu.tk_popup(event.x_root, event.y_root)

    def change_image(self):
        file_path = filedialog.askopenfilename(
            title="바탕화면에 띄울 이미지 선택",
            filetypes=[
                ("이미지 파일", "*.png *.jpg *.jpeg *.webp *.gif *.bmp"),
                ("모든 파일", "*.*"),
            ],
        )
        if file_path:
            self.load_image(file_path)
            self.on_save(self.config)

    def change_scale(self, delta: float):
        current = float(self.config.get("scale", 1.0))
        new_scale = round(max(0.1, min(5.0, current + delta)), 2)
        self.config["scale"] = new_scale
        self.load_image(self.config.get("image_path", ""))
        self.on_save(self.config)

    def reset_scale(self):
        self.config["scale"] = 1.0
        self.load_image(self.config.get("image_path", ""))
        self.on_save(self.config)

    def _toggle_lock(self):
        self.config["locked"] = self.locked.get()
        self.on_save(self.config)

    def quit(self):
        self.config["x"] = self.root.winfo_x()
        self.config["y"] = self.root.winfo_y()
        self.on_save(self.config)
        self.root.destroy()

    def run(self):
        self.root.mainloop()