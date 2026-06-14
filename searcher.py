# searcher.py —— 模块一：题库加载与检索
# 职责：读取 xlsx 题库，提供 search(query) 接口
# 独立可测试：直接运行此文件可进行命令行搜索测试

import re
import openpyxl
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


# ─────────────────────────────────────────────
# 数据结构
# ─────────────────────────────────────────────

@dataclass
class SearchResult:
    index: int          # 题库序号
    question: str       # 原始题干
    answer: str         # 标准答案
    sheet: str          # 来源 Sheet 名称
    matched_by: str     # 匹配方式：'exact' / 'contains' / 'none'


# ─────────────────────────────────────────────
# 文本归一化
# ─────────────────────────────────────────────

def normalize(text: str) -> str:
    """
    归一化处理，用于搜索比对。
    - 去除所有空白字符（半角空格、全角空格、换行、制表符）
    - 全角冒号/分号等易混淆标点 → 半角（题库与复制内容可能不一致）
    - 连续多个 ~ 压缩为单个 ~（避免 ~ 与 ~~ 不匹配的问题）
    注意：只用于比对，不改变存储的原始文本。
    """
    if not text:
        return ""
    # 全角空格转半角
    text = text.replace('\u3000', ' ')
    # 全角标点 → 半角（仅处理容易出现全/半角混用的符号）
    # 括号（）不转换，因为题库和复制内容通常都是全角括号，保持一致
    FULL2HALF = {
        '：': ':',   # 全角冒号
        '；': ';',   # 全角分号
        '\uff0e': '.', # 全角句点（英文场景）
    }
    for full, half in FULL2HALF.items():
        text = text.replace(full, half)
    # 去除所有空白字符
    text = re.sub(r'\s+', '', text)
    # 连续波浪号归一为单个（解决 ~ 与 ~~ 不匹配问题）
    text = re.sub(r'~+', '~', text)
    return text


# ─────────────────────────────────────────────
# 题库加载器
# ─────────────────────────────────────────────

class QuestionBank:
    """
    加载 xlsx 题库文件，构建内存索引供快速检索。
    支持多个 Sheet，每个 Sheet 格式：序号 | 题目内容 | 标准答案
    """

    def __init__(self, xlsx_path: str):
        self.xlsx_path = xlsx_path
        self.questions: list[dict] = []   # 原始数据
        self._index: list[tuple[str, dict]] = []  # (归一化题干, 原始记录)
        self._loaded = False

    def load(self) -> int:
        """加载题库，返回加载的题目总数。"""
        path = Path(self.xlsx_path)
        if not path.exists():
            raise FileNotFoundError(f"题库文件不存在: {self.xlsx_path}")

        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        self.questions.clear()
        self._index.clear()

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            first_row = True
            for row in ws.iter_rows(values_only=True):
                # 跳过表头行（第一行，或序号不是数字的行）
                if first_row:
                    first_row = False
                    continue

                idx, question, answer = row[0], row[1], row[2]

                # 跳过空行
                if question is None or str(question).strip() == '':
                    continue

                record = {
                    'index': idx,
                    'question': str(question).strip(),
                    'answer': str(answer).strip() if answer else '',
                    'sheet': sheet_name,
                }
                self.questions.append(record)
                self._index.append((normalize(record['question']), record))

        wb.close()
        self._loaded = True
        return len(self.questions)

    def search(self, query: str) -> Optional[SearchResult]:
        """
        检索题目。优先精确全匹配，其次包含匹配（用于复制内容有截断的情况）。
        返回最佳匹配的 SearchResult，未找到返回 None。
        """
        if not self._loaded:
            raise RuntimeError("请先调用 load() 加载题库")

        q_norm = normalize(query)
        if not q_norm:
            return None

        # 第一轮：精确匹配（归一化后完全相同）
        for norm_q, record in self._index:
            if q_norm == norm_q:
                return SearchResult(
                    index=record['index'],
                    question=record['question'],
                    answer=record['answer'],
                    sheet=record['sheet'],
                    matched_by='exact',
                )

        # 第二轮：包含匹配（题库题干包含查询内容，或查询内容包含题库题干）
        # 适用于复制时多复制/少复制了部分文字
        best = None
        best_len = 0
        for norm_q, record in self._index:
            if q_norm in norm_q or norm_q in q_norm:
                # 取最长匹配（避免极短的字符串误匹配）
                overlap = min(len(q_norm), len(norm_q))
                if overlap > best_len and overlap >= 5:  # 至少5个字符才算有效匹配
                    best_len = overlap
                    best = record

        if best:
            return SearchResult(
                index=best['index'],
                question=best['question'],
                answer=best['answer'],
                sheet=best['sheet'],
                matched_by='contains',
            )

        return None

    @property
    def count(self) -> int:
        return len(self.questions)


# ─────────────────────────────────────────────
# 独立测试入口
# ─────────────────────────────────────────────

if __name__ == '__main__':
    import sys

    xlsx = sys.argv[1] if len(sys.argv) > 1 else '题库.xlsx'
    bank = QuestionBank(xlsx)
    count = bank.load()
    print(f"✅ 题库加载完成，共 {count} 道题（来自文件：{xlsx}）\n")

    print("输入题干搜索（输入 q 退出）：")
    while True:
        try:
            query = input(">>> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if query.lower() == 'q':
            break
        if not query:
            continue

        result = bank.search(query)
        if result:
            print(f"  [找到] 第{result.index}题 | 答案：{result.answer} | 方式：{result.matched_by}")
            print(f"  题干：{result.question}")
        else:
            print("  [未找到] 题库中没有匹配题目")
        print()
