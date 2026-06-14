# main.py —— 主程序入口：整合三个模块
# 运行方式：python main.py 题库.xlsx
# 退出方式：关闭终端窗口，或 Ctrl+C

import sys
import threading
import time

from searcher import QuestionBank
from listener import ClipboardListener
from display import OverlayWindow, CONFIG


# ─────────────────────────────────────────────
# 核心流程：剪贴板变化 → 检索 → 显示
# ─────────────────────────────────────────────

def build_pipeline(bank: QuestionBank, overlay: OverlayWindow):
    """
    构建处理管道，返回剪贴板变化时的回调函数。
    """
    def on_clipboard(text: str):
        result = bank.search(text)
        if result:
            overlay.show(
                answer=result.answer,
                question=result.question,
                matched_by=result.matched_by,
            )
            # 控制台同步输出（方便调试）
            print(f"[匹配] 第{result.index}题 → 答案：{result.answer}（{result.matched_by}）")
        else:
            overlay.show_not_found(text)
            short = text[:30] + ('…' if len(text) > 30 else '')
            print(f"[未找到] {short}")

    return on_clipboard


# ─────────────────────────────────────────────
# 启动入口
# ─────────────────────────────────────────────

def main():
    # ── 参数处理 ──
    if len(sys.argv) < 2:
        print("用法: python main.py <题库.xlsx>")
        print("示例: python main.py 必知必会题库.xlsx")
        sys.exit(1)

    xlsx_path = sys.argv[1]

    # ── 加载题库 ──
    print(f"正在加载题库：{xlsx_path}")
    bank = QuestionBank(xlsx_path)
    try:
        count = bank.load()
        print(f"✅ 题库加载完成，共 {count} 道题")
    except FileNotFoundError as e:
        print(f"❌ {e}")
        sys.exit(1)

    # ── 初始化显示窗口 ──
    overlay = OverlayWindow()

    # ── 构建回调管道 ──
    on_clipboard = build_pipeline(bank, overlay)

    # ── 启动剪贴板监听（后台线程）──
    listener = ClipboardListener(
        on_change=on_clipboard,
        poll_interval_ms=300,
        debounce_ms=200,
        min_length=6,      # 至少6个字符才触发搜索，过滤误触
    )

    def start_listener():
        overlay.wait_ready()   # 等待窗口就绪后再启动监听
        listener.start()
        print("✅ 剪贴板监听已启动")
        print("📋 现在可以在浏览器中复制题干，答案将显示在屏幕上")
        print("   按 Ctrl+C 或关闭窗口退出\n")

    t = threading.Thread(target=start_listener, daemon=True)
    t.start()

    # ── 启动 UI（主线程阻塞）──
    try:
        overlay.start()
    except KeyboardInterrupt:
        pass
    finally:
        listener.stop()
        print("\n程序已退出")


if __name__ == '__main__':
    main()
