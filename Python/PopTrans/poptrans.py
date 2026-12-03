"""
PopTrans — 드래그 번역 팝업
- 텍스트를 드래그한 뒤 단축키(기본 Control+Command+T)를 누르면
  마우스 옆에 작은 번역 창이 뜹니다.
- 창 안에서 원본/대상 언어를 직접 고를 수 있고, 선택은 자동 저장됩니다.
- Esc 또는 창 밖 클릭 시 닫힙니다. 트레이 대신 작은 설정 창이 함께 실행됩니다.

설치:  pip install pynput pyperclip deep-translator
실행:  python3 poptrans.py

macOS 권한 (최초 1회):
  시스템 설정 > 개인정보 보호 및 보안 > 손쉬운 사용, 입력 모니터링 에
  실행하는 터미널(Terminal / iTerm / VS Code)을 추가하고 켠 뒤 다시 실행하세요.
"""
import json
import os
import queue
import threading
import time
import tkinter as tk
import ssl
import urllib.parse
import urllib.request
from tkinter import ttk

import pyperclip
from deep_translator import GoogleTranslator
from pynput import keyboard

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".poptrans.json")
DEFAULT_CONFIG = {"source": "auto", "target": "korean", "hotkey": "<ctrl>+<cmd>+t"}

LANGS = {"auto (자동 감지)": "auto"}
LANGS.update({k: k for k in sorted(GoogleTranslator().get_supported_languages(as_dict=True))})
LANG_NAMES = list(LANGS.keys())


LANG_CODES = GoogleTranslator().get_supported_languages(as_dict=True)

try:
    import certifi
    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    SSL_CTX = ssl.create_default_context()


def translate_text(text, src, tgt):
    sl = "auto" if src == "auto" else LANG_CODES.get(src, src)
    tl = LANG_CODES.get(tgt, tgt)
    errors = []
    # 1) Google 공개 엔드포인트
    try:
        q = urllib.parse.urlencode({"client": "gtx", "sl": sl, "tl": tl, "dt": "t", "q": text})
        req = urllib.request.Request("https://translate.googleapis.com/translate_a/single?" + q,
                                     headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8, context=SSL_CTX) as r:
            data = json.loads(r.read().decode("utf-8"))
        out = "".join(seg[0] for seg in data[0] if seg and seg[0])
        if out:
            return out
    except Exception as e:
        errors.append(f"Google: {e}")
    # 2) MyMemory (백업)
    try:
        pair = f"{'autodetect' if sl == 'auto' else sl}|{tl}"
        q = urllib.parse.urlencode({"q": text[:480], "langpair": pair})
        with urllib.request.urlopen("https://api.mymemory.translated.net/get?" + q, timeout=8, context=SSL_CTX) as r:
            data = json.loads(r.read().decode("utf-8"))
        out = data.get("responseData", {}).get("translatedText")
        if out:
            return out
    except Exception as e:
        errors.append(f"MyMemory: {e}")
    return "[번역 실패] " + " / ".join(errors)


def load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return {**DEFAULT_CONFIG, **json.load(f)}
    except Exception:
        return dict(DEFAULT_CONFIG)


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def display_name(code):
    for k, v in LANGS.items():
        if v == code:
            return k
    return code


class LangPicker(tk.Entry):
    """입력하면 아래에 추천 언어가 뜨는 입력칸 (예: 'en' → english)."""

    def __init__(self, master, values, on_select=None, **kw):
        kw.setdefault("bg", "#3a3c45"); kw.setdefault("fg", "#f2f3f5")
        kw.setdefault("insertbackground", "#f2f3f5"); kw.setdefault("relief", "flat")
        kw.setdefault("highlightthickness", 1); kw.setdefault("highlightbackground", "#4a4c55")
        kw.setdefault("highlightcolor", "#5b8cff"); kw.setdefault("font", ("Apple SD Gothic Neo", 13))
        super().__init__(master, **kw)
        self.values, self.on_select, self.value = values, on_select, ""
        self.lb = tk.Listbox(self.winfo_toplevel(), height=6, takefocus=0, activestyle="none",
                             bg="#2c2d34", fg="#f2f3f5", selectbackground="#5b8cff",
                             selectforeground="white", relief="flat", highlightthickness=1,
                             highlightbackground="#4a4c55", font=("Apple SD Gothic Neo", 13))
        self.lb.bind("<ButtonRelease-1>", lambda e: self._choose())
        self.bind("<KeyRelease>", self._on_key)
        self.bind("<Down>", lambda e: self._move(1))
        self.bind("<Up>", lambda e: self._move(-1))
        self.bind("<Return>", lambda e: self._choose())
        self.bind("<Escape>", lambda e: (self._hide(), self.set(self.value), "break")[-1])
        self.bind("<FocusIn>", lambda e: self.select_range(0, "end"))
        # 오른쪽 ▼ 버튼: 누르면 전체 목록
        self.arrow = tk.Label(master, text="▾", bg="#5b8cff", fg="white", width=2,
                              font=("Apple SD Gothic Neo", 13, "bold"), cursor="hand2")
        self.arrow.bind("<Button-1>", self._toggle_all)
        self.bind("<Map>", lambda e: (self.arrow.place(in_=self, relx=1.0, x=-1, y=1, relheight=1.0,
                                                       height=-2, anchor="ne"), self.arrow.lift()))
        self.bind("<FocusOut>", lambda e: self.after(200, self._on_blur))

    def set(self, v):
        self.value = v
        self.delete(0, "end"); self.insert(0, v)

    def _toggle_all(self, _e=None):
        if self.lb.winfo_ismapped():
            self._hide()
        else:
            self.focus_set()
            self._show(self.values)
            if self.value in self.values:
                i = self.values.index(self.value)
                self.lb.selection_clear(0, "end"); self.lb.selection_set(i); self.lb.see(i)
        return "break"

    def _matches(self, q):
        q = q.strip().lower()
        if not q:
            return []
        pre = [v for v in self.values if v.lower().startswith(q)]
        return pre or [v for v in self.values if q in v.lower()]

    def _on_key(self, e):
        if e.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
            return
        self._show(self._matches(self.get()))

    def _show(self, items):
        self.lb.delete(0, "end")
        for v in items:
            self.lb.insert("end", v)
        if not items:
            self._hide(); return
        self.lb.selection_set(0)
        self.lb.config(height=min(6, len(items)))
        self.lb.place(in_=self, x=0, rely=1.0, relwidth=1.0, y=2)
        self.lb.lift()
        top = self.winfo_toplevel(); top.update_idletasks()
        need = self.winfo_rooty() - top.winfo_rooty() + self.winfo_height() + self.lb.winfo_reqheight() + 8
        if top.winfo_height() < need:
            self._orig_h = getattr(self, "_orig_h", None) or top.winfo_height()
            top.geometry(f"{top.winfo_width()}x{need}+{top.winfo_x()}+{top.winfo_y()}")

    def _hide(self):
        self.lb.place_forget()
        h = getattr(self, "_orig_h", None)
        if h:
            self._orig_h = None
            top = self.winfo_toplevel()
            top.geometry(f"{top.winfo_width()}x{h}+{top.winfo_x()}+{top.winfo_y()}")

    def _move(self, d):
        if not self.lb.winfo_ismapped():
            self._show(self._matches(self.get()))
        cur = self.lb.curselection()
        i = max(0, min(self.lb.size() - 1, (cur[0] if cur else -1) + d))
        self.lb.selection_clear(0, "end"); self.lb.selection_set(i); self.lb.see(i)
        return "break"

    def _choose(self):
        cur = self.lb.curselection()
        if self.lb.winfo_ismapped() and cur:
            v = self.lb.get(cur[0])
        else:
            m = self._matches(self.get())
            v = m[0] if m else self.value
        self.set(v); self._hide(); self.icursor("end")
        if self.on_select:
            self.on_select(v)
        return "break"

    def _on_blur(self):
        if self.focus_get() is self:
            return
        self._hide()
        if self.get() not in self.values:
            self.set(self.value)


class App:
    def __init__(self):
        self.cfg = load_config()
        self.events = queue.Queue()
        self.kb = keyboard.Controller()
        self.popup = None

        self.root = tk.Tk()
        self.root.title("PopTrans")
        self.root.geometry("360x190")
        self.root.resizable(False, False)
        self._build_settings()
        self.root.protocol("WM_DELETE_WINDOW", self.quit)

        self._start_hotkey()
        self.root.after(50, self._poll)

    # ---------- 설정 창 ----------
    def _build_settings(self):
        f = ttk.Frame(self.root, padding=12)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="원본 언어").grid(row=0, column=0, sticky="w")
        self.set_src = LangPicker(f, LANG_NAMES, lambda v: self._save_settings(), width=24)
        self.set_src.set(display_name(self.cfg["source"]))
        self.set_src.grid(row=0, column=1, pady=4)
        ttk.Label(f, text="번역 언어").grid(row=1, column=0, sticky="w")
        self.set_tgt = LangPicker(f, LANG_NAMES[1:], lambda v: self._save_settings(), width=24)
        self.set_tgt.set(display_name(self.cfg["target"]))
        self.set_tgt.grid(row=1, column=1, pady=4)
        ttk.Label(f, text="단축키").grid(row=2, column=0, sticky="w")
        self.hk_var = tk.StringVar(value=self.cfg["hotkey"])
        ttk.Entry(f, textvariable=self.hk_var, width=26).grid(row=2, column=1, pady=4)
        ttk.Button(f, text="저장", command=self._save_settings).grid(row=3, column=1, sticky="e", pady=6)
        self.status = ttk.Label(f, text="", foreground="gray")
        self.status.grid(row=3, column=0, sticky="w")

    def _save_settings(self):
        self.cfg["source"] = LANGS.get(self.set_src.value, "auto")
        self.cfg["target"] = LANGS.get(self.set_tgt.value, "korean")
        new_hk = self.hk_var.get().strip()
        if new_hk != self.cfg["hotkey"]:
            self.cfg["hotkey"] = new_hk
            self._start_hotkey()
        save_config(self.cfg)
        self.status.config(text="저장됨")

    # ---------- 단축키 ----------
    def _start_hotkey(self):
        if getattr(self, "listener", None):
            self.listener.stop()
        try:
            self.listener = keyboard.GlobalHotKeys({self.cfg["hotkey"]: self._on_hotkey})
            self.listener.start()
        except Exception as e:
            self.cfg["hotkey"] = DEFAULT_CONFIG["hotkey"]
            self.listener = keyboard.GlobalHotKeys({self.cfg["hotkey"]: self._on_hotkey})
            self.listener.start()
            self.events.put(("error", f"단축키 형식 오류: {e}"))

    def _on_hotkey(self):
        threading.Thread(target=self._grab_selection, daemon=True).start()

    def _grab_selection(self):
        old = ""
        try:
            old = pyperclip.paste()
        except Exception:
            pass
        sentinel = f"__dt_{time.time()}__"
        pyperclip.copy(sentinel)
        time.sleep(0.15)  # 단축키에서 손 뗄 시간
        for k in (keyboard.Key.shift, keyboard.Key.alt, keyboard.Key.ctrl, keyboard.Key.cmd):
            self.kb.release(k)
        with self.kb.pressed(keyboard.Key.cmd):
            self.kb.tap("c")
        text = sentinel
        for _ in range(20):
            time.sleep(0.03)
            text = pyperclip.paste()
            if text != sentinel:
                break
        pyperclip.copy(old)  # 원래 클립보드 복원
        if text == sentinel or not text.strip():
            return
        self.events.put(("show", text.strip()))

    # ---------- 팝업 ----------
    def _poll(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "show":
                    self._show_popup(payload)
                elif kind == "result" and self.popup:
                    self._set_result(*payload)
                elif kind == "error":
                    self.status.config(text=payload)
        except queue.Empty:
            pass
        self.root.after(50, self._poll)

    def _show_popup(self, text):
        self._close_popup()
        BG, CARD, FG, SUB, ACC = "#1c1d22", "#26272e", "#f2f3f5", "#8b8e98", "#5b8cff"
        F = "Apple SD Gothic Neo"
        x, y = self.root.winfo_pointerxy()
        p = tk.Toplevel(self.root)
        p.overrideredirect(True)
        p.attributes("-topmost", True)
        p.configure(bg="#3a3c45")  # 얇은 테두리
        self.popup, self.src_text = p, text
        body = tk.Frame(p, bg=BG)
        body.pack(fill="both", expand=True, padx=1, pady=1)

        bar = tk.Frame(body, bg=BG)
        bar.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(bar, text="●", fg=ACC, bg=BG, font=(F, 10)).pack(side="left")
        self.p_src = LangPicker(bar, LANG_NAMES, self._on_lang_change, width=13)
        self.p_src.set(display_name(self.cfg["source"]))
        self.p_src.pack(side="left", padx=(6, 0))
        sw = tk.Label(bar, text="⇄", fg=SUB, bg=BG, font=(F, 14), cursor="hand2")
        sw.pack(side="left", padx=6)
        sw.bind("<Button-1>", self._swap_langs)
        self.p_tgt = LangPicker(bar, LANG_NAMES[1:], self._on_lang_change, width=13)
        self.p_tgt.set(display_name(self.cfg["target"]))
        self.p_tgt.pack(side="left")
        close = tk.Label(bar, text="✕", fg=SUB, bg=BG, font=(F, 12), cursor="hand2")
        close.pack(side="right")
        close.bind("<Button-1>", lambda e: self._close_popup())

        preview = text if len(text) <= 120 else text[:117] + "…"
        tk.Label(body, text=preview, bg=BG, fg=SUB, font=(F, 11), wraplength=400,
                 justify="left", anchor="w").pack(fill="x", padx=14, pady=(0, 8))

        card = tk.Frame(body, bg=CARD)
        card.pack(fill="both", padx=10, pady=(0, 10))
        self.p_label = tk.Label(card, text="번역 중…", bg=CARD, fg=FG, font=(F, 15),
                                wraplength=396, justify="left", anchor="w")
        self.p_label.pack(fill="both", padx=12, pady=(12, 4))
        foot = tk.Frame(card, bg=CARD)
        foot.pack(fill="x", padx=8, pady=(0, 8))
        self.copy_btn = tk.Label(foot, text="⧉ 복사", fg=ACC, bg=CARD, font=(F, 11, "bold"),
                                 cursor="hand2")
        self.copy_btn.pack(side="right", padx=4)
        self.copy_btn.bind("<Button-1>", lambda e: self._copy_result())

        def start(e):
            self._drag = (e.x_root - p.winfo_x(), e.y_root - p.winfo_y())

        def move(e):
            dx, dy = self._drag
            p.geometry(f"+{e.x_root - dx}+{e.y_root - dy}")

        for wdg in (body, bar, card, foot, self.p_label) + tuple(
                c for c in body.winfo_children() if isinstance(c, tk.Label)):
            wdg.bind("<ButtonPress-1>", start, add="+")
            wdg.bind("<B1-Motion>", move, add="+")
            wdg.config(cursor="fleur")

        p.update_idletasks()
        w, h = max(p.winfo_reqwidth(), 360), p.winfo_reqheight()
        sw_, sh_ = p.winfo_screenwidth(), p.winfo_screenheight()
        px, py = min(x + 15, sw_ - w - 10), min(y + 20, sh_ - h - 60)
        p.geometry(f"{w}x{h}+{px}+{py}")
        p.bind("<Escape>", lambda e: self._close_popup())
        p.bind("<FocusOut>", self._maybe_close)
        p.focus_force()
        self._translate()

    def _swap_langs(self, _e=None):
        if self.cfg["source"] == "auto":
            return
        s_, t_ = self.p_src.value, self.p_tgt.value
        self.p_src.set(t_)
        self.p_tgt.set(s_)
        if getattr(self, "result", None):
            self.src_text = self.result
        self._on_lang_change(None)

    def _resize_popup(self):
        if self.popup:
            self.popup.update_idletasks()
            g = self.popup.geometry().split("+")
            w = max(self.popup.winfo_reqwidth(), 360)
            h = self.popup.winfo_reqheight()
            self.popup.geometry(f"{w}x{h}+{g[1]}+{g[2]}")

    def _maybe_close(self, _e):
        # 콤보박스 드롭다운 열 때는 닫지 않음
        self.root.after(150, lambda: self.popup and self.popup.focus_get() is None and self._close_popup())

    def _on_lang_change(self, _e):
        self.cfg["source"] = LANGS[self.p_src.value]
        self.cfg["target"] = LANGS[self.p_tgt.value]
        self.set_src.set(self.p_src.value)
        self.set_tgt.set(self.p_tgt.value)
        save_config(self.cfg)
        self.result = None
        self.p_label.config(text="번역 중…")
        self._translate()

    def _translate(self):
        text, src, tgt = self.src_text, self.cfg["source"], self.cfg["target"]
        token = object()
        self._token = token

        def work():
            res = translate_text(text[:4900], src, tgt)
            self.events.put(("result", (token, res)))

        threading.Thread(target=work, daemon=True).start()

    def _set_result(self, token, res):
        if token is self._token:
            self.result = res
            self.p_label.config(text=res)
            self._resize_popup()

    def _copy_result(self):
        if getattr(self, "result", None):
            pyperclip.copy(self.result)
            self.copy_btn.config(text="✓ 복사됨")
            self.root.after(1200, lambda: self.popup and self.copy_btn.config(text="⧉ 복사"))

    def _close_popup(self):
        if self.popup:
            self.popup.destroy()
            self.popup = None

    def quit(self):
        self.listener.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
