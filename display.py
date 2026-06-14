# display.py —— 模块二：悬浮字幕显示窗口（Windows）
# 职责：在屏幕上显示一个透明置顶、鼠标可穿透的答案字幕条
# 独立可测试：直接运行此文件可测试显示效果

import tkinter as tk
import threading
import time


# ─────────────────────────────────────────────
# 配置参数（可按需调整）
# ─────────────────────────────────────────────

CONFIG = {
    'bg_color':       '#1a1a2e',   # 背景色（深蓝黑）
    'text_color':     '#00ff88',   # 文字色（亮绿，类字幕风格）
    'answer_color':   '#ffdd57',   # 答案高亮色（黄色）
    'font_question':  ('微软雅黑', 13),
    'font_answer':    ('微软雅黑', 18, 'bold'),
    'alpha':          0.88,        # 窗口透明度（0~1）
    'position':       'bottom',    # 显示位置：'bottom' / 'top' / 'center'
    'margin_bottom':  60,          # 距屏幕底部像素
    'auto_hide_sec':  8,           # 自动隐藏秒数（0=不自动隐藏）
    'max_question_len': 40,        # 题干最多显示字数（超出截断+省略号）
}


# ─────────────────────────────────────────────
# 悬浮窗口类
# ─────────────────────────────────────────────

class OverlayWindow:
    """
    透明悬浮答案字幕窗口。
    - 始终置顶，不抢焦点
    - 鼠标点击穿透（Windows 专属设置）
    - 线程安全：可从任意线程调用 show() / hide()
    """

    def __init__(self):
        self._root: tk.Tk | None = None
        self._hide_timer: threading.Timer | None = None
        self._ready = threading.Event()
        self._queue: list[tuple] = []
        self._lock = threading.Lock()

    # ── 公开接口 ────────────────────────────────

    def show(self, answer: str, question: str = '', matched_by: str = 'exact'):
        """
        显示答案。线程安全，可从监听线程直接调用。
        answer      : 答案文字（如 "A"、"Y"、"N"）
        question    : 题干摘要（可选）
        matched_by  : 匹配方式，用于显示置信度标记
        """
        with self._lock:
            self._queue.append(('show', answer, question, matched_by))
        if self._root:
            self._root.after(0, self._process_queue)

    def hide(self):
        """隐藏窗口。"""
        with self._lock:
            self._queue.append(('hide',))
        if self._root:
            self._root.after(0, self._process_queue)

    def show_not_found(self, query: str = ''):
        """显示"未找到"提示。"""
        short = (query[:20] + '…') if len(query) > 20 else query
        self.show('未找到', question=short, matched_by='none')

    def start(self):
        """在当前线程启动 tkinter 主循环（阻塞）。应在主线程调用。"""
        self._build_window()
        self._ready.set()
        self._root.mainloop()

    def wait_ready(self):
        """等待窗口初始化完成。"""
        self._ready.wait()

    # ── 内部实现 ────────────────────────────────

    def _build_window(self):
        root = tk.Tk()
        self._root = root

        # 窗口基本设置
        root.overrideredirect(True)          # 无边框、无标题栏
        root.attributes('-topmost', True)    # 始终最前
        root.attributes('-alpha', CONFIG['alpha'])
        root.configure(bg=CONFIG['bg_color'])
        root.withdraw()                      # 初始隐藏

        # Windows 专属：设置鼠标点击穿透
        # WS_EX_TRANSPARENT(0x20) | WS_EX_LAYERED(0x80000) → 点击事件穿透到下层窗口
        try:
            import ctypes
            hwnd = int(root.frame(), 16)
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x80000
            WS_EX_TRANSPARENT = 0x20
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ctypes.windll.user32.SetWindowLongW(
                hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT
            )
        except Exception:
            pass  # 非 Windows 环境忽略

        # 布局：题干行 + 答案行
        frame = tk.Frame(root, bg=CONFIG['bg_color'], padx=20, pady=10)
        frame.pack()

        self._lbl_question = tk.Label(
            frame,
            text='',
            font=CONFIG['font_question'],
            fg=CONFIG['text_color'],
            bg=CONFIG['bg_color'],
            anchor='w',
        )
        self._lbl_question.pack(fill='x')

        self._lbl_answer = tk.Label(
            frame,
            text='',
            font=CONFIG['font_answer'],
            fg=CONFIG['answer_color'],
            bg=CONFIG['bg_color'],
            anchor='w',
        )
        self._lbl_answer.pack(fill='x')

        self._lbl_meta = tk.Label(
            frame,
            text='',
            font=('微软雅黑', 10),
            fg='#666688',
            bg=CONFIG['bg_color'],
            anchor='w',
        )
        self._lbl_meta.pack(fill='x')

        # 启动队列轮询（兜底，处理 after(0) 之前入队的消息）
        root.after(50, self._poll_queue)

    def _poll_queue(self):
        """定期轮询队列（兜底机制），每 50ms 运行一次。"""
        self._process_queue()
        if self._root:
            self._root.after(50, self._poll_queue)

    def _process_queue(self, _event=None):
        with self._lock:
            items = self._queue[:]
            self._queue.clear()

        for item in items:
            if item[0] == 'show':
                _, answer, question, matched_by = item
                self._do_show(answer, question, matched_by)
            elif item[0] == 'hide':
                self._do_hide()

    def _do_show(self, answer: str, question: str, matched_by: str):
        # 取消已有的自动隐藏计时器
        if self._hide_timer:
            self._hide_timer.cancel()
            self._hide_timer = None

        # 更新内容
        q_display = self._truncate(question, CONFIG['max_question_len'])
        if matched_by == 'none':
            self._lbl_question.config(text=f'❓ {q_display}' if q_display else '')
            self._lbl_answer.config(text='── 未在题库中找到 ──', fg='#ff6b6b')
            self._lbl_meta.config(text='')
        else:
            confidence = '精确匹配' if matched_by == 'exact' else '模糊匹配'
            self._lbl_question.config(text=f'📋 {q_display}' if q_display else '')
            self._lbl_answer.config(text=f'答案：{answer}', fg=CONFIG['answer_color'])
            self._lbl_meta.config(text=confidence)

        # 定位窗口
        self._reposition()

        # 显示
        self._root.deiconify()
        self._root.lift()
        self._root.update()

        # 设置自动隐藏
        if CONFIG['auto_hide_sec'] > 0:
            self._hide_timer = threading.Timer(CONFIG['auto_hide_sec'], self.hide)
            self._hide_timer.daemon = True
            self._hide_timer.start()

    def _do_hide(self):
        if self._hide_timer:
            self._hide_timer.cancel()
            self._hide_timer = None
        if self._root:
            self._root.withdraw()

    def _reposition(self):
        """计算并设置窗口位置。"""
        self._root.update_idletasks()
        w = self._root.winfo_reqwidth()
        h = self._root.winfo_reqheight()
        sw = self._root.winfo_screenwidth()
        sh = self._root.winfo_screenheight()

        pos = CONFIG['position']
        if pos == 'bottom':
            x = (sw - w) // 2
            y = sh - h - CONFIG['margin_bottom']
        elif pos == 'top':
            x = (sw - w) // 2
            y = 40
        else:  # center
            x = (sw - w) // 2
            y = (sh - h) // 2

        self._root.geometry(f'+{x}+{y}')

    @staticmethod
    def _truncate(text: str, max_len: int) -> str:
        if not text:
            return ''
        return text if len(text) <= max_len else text[:max_len] + '…'


# ─────────────────────────────────────────────
# 独立测试入口
# ─────────────────────────────────────────────

if __name__ == '__main__':
    overlay = OverlayWindow()

    def demo():
        overlay.wait_ready()
        time.sleep(0.5)

        print("显示：精确匹配答案 A")
        overlay.show('A', '高压电气设备:电压等级在（）者', 'exact')
        time.sleep(4)

        print("显示：模糊匹配答案 B")
        overlay.show('B', '铁路供电设备对地电压（）者称为高压供电设备。', 'contains')
        time.sleep(4)

        print("显示：未找到")
        overlay.show_not_found('这道题不在题库里面')
        time.sleep(4)

        print("隐藏窗口")
        overlay.hide()

    t = threading.Thread(target=demo, daemon=True)
    t.start()

    overlay.start()  # 主线程阻塞在此
