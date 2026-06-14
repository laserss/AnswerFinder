# listener.py —— 模块三：剪贴板监听器
# 职责：轮询剪贴板，检测到内容变化时触发回调
# 独立可测试：直接运行此文件可查看剪贴板变化日志

import time
import threading


# ─────────────────────────────────────────────
# 剪贴板读取（跨平台兼容）
# ─────────────────────────────────────────────

def _get_clipboard() -> str:
    """
    读取剪贴板文本。
    Windows 优先使用 win32clipboard（更稳定），
    回退到 tkinter，再回退到 pyperclip。
    """
    # 方法1：win32clipboard（Windows 最稳定）
    try:
        import win32clipboard
        win32clipboard.OpenClipboard()
        try:
            data = win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT)
            return data if isinstance(data, str) else ''
        except Exception:
            return ''
        finally:
            win32clipboard.CloseClipboard()
    except ImportError:
        pass

    # 方法2：tkinter（无需额外安装）
    try:
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
        text = root.clipboard_get()
        root.destroy()
        return text
    except Exception:
        pass

    # 方法3：pyperclip（跨平台兜底）
    try:
        import pyperclip
        return pyperclip.paste() or ''
    except Exception:
        return ''


# ─────────────────────────────────────────────
# 监听器类
# ─────────────────────────────────────────────

class ClipboardListener:
    """
    后台线程轮询剪贴板，内容变化时调用 on_change(text) 回调。
    防抖：变化后等待 debounce_ms 再触发，避免复制过程中的中间状态。
    """

    def __init__(
        self,
        on_change,                  # 回调函数，接收 str 参数
        poll_interval_ms: int = 300,   # 轮询间隔（毫秒）
        debounce_ms: int = 200,        # 防抖延迟（毫秒）
        min_length: int = 4,           # 最短触发长度（过滤误触）
    ):
        self.on_change = on_change
        self.poll_interval = poll_interval_ms / 1000
        self.debounce = debounce_ms / 1000
        self.min_length = min_length

        self._last_text = ''
        self._running = False
        self._thread: threading.Thread | None = None
        self._debounce_timer: threading.Timer | None = None

    def start(self):
        """启动后台监听线程。"""
        if self._running:
            return
        self._running = True
        # 初始化：读取当前剪贴板内容作为基准，避免启动时误触发
        self._last_text = _get_clipboard()

        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def stop(self):
        """停止监听。"""
        self._running = False
        if self._debounce_timer:
            self._debounce_timer.cancel()

    def _poll_loop(self):
        while self._running:
            try:
                current = _get_clipboard()
                if current != self._last_text:
                    self._last_text = current
                    self._schedule_callback(current)
            except Exception as e:
                # 读取剪贴板偶发失败（如其他程序正在操作），静默忽略
                pass
            time.sleep(self.poll_interval)

    def _schedule_callback(self, text: str):
        """防抖：取消上次未执行的回调，重新计时。"""
        if self._debounce_timer:
            self._debounce_timer.cancel()

        def fire():
            # 只处理有实质内容的文本
            stripped = text.strip()
            if len(stripped) >= self.min_length:
                self.on_change(stripped)

        self._debounce_timer = threading.Timer(self.debounce, fire)
        self._debounce_timer.daemon = True
        self._debounce_timer.start()


# ─────────────────────────────────────────────
# 独立测试入口
# ─────────────────────────────────────────────

if __name__ == '__main__':
    print("📋 剪贴板监听已启动，请复制一些文字来测试（Ctrl+C 退出）\n")

    def on_clipboard_change(text: str):
        preview = text[:60] + ('…' if len(text) > 60 else '')
        print(f"[检测到变化] 长度={len(text)} | 内容：{preview}")

    listener = ClipboardListener(on_change=on_clipboard_change)
    listener.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        listener.stop()
        print("\n已停止")
