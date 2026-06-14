# 考试题库辅助工具

剪贴板监听 + 题库检索 + 悬浮字幕显示，三模块独立、可单独测试。

## 文件说明

```
exam_helper/
├── searcher.py      # 模块一：题库加载与检索
├── display.py       # 模块二：悬浮字幕显示窗口
├── listener.py      # 模块三：剪贴板监听
├── main.py          # 主程序（整合三模块）
├── requirements.txt # 依赖清单
└── README.md
```

## 安装依赖

```bash
pip install -r requirements.txt

# Windows 推荐额外安装（剪贴板读取更稳定）：
pip install pywin32
```

## 运行

```bash
# 完整程序
python main.py 你的题库.xlsx

# 单独测试题库搜索
python searcher.py 你的题库.xlsx

# 单独测试悬浮窗显示效果
python display.py

# 单独测试剪贴板监听
python listener.py
```

## 使用方法

1. 运行 `python main.py 题库.xlsx`
2. 在浏览器考试页面中，选中题目题干，按 Ctrl+C 复制
3. 答案自动显示在屏幕底部字幕条，约 8 秒后自动消失
4. 字幕条鼠标可穿透，不影响浏览器任何操作

## 搜索规则

- **精确匹配优先**：归一化后完全相同
- **包含匹配兜底**：复制内容多/少了几个字也能匹配
- **空格忽略**：题干中的空格（半角/全角）在匹配时全部忽略
- **波浪号归一**：`~` 与 `~~` 视为相同字符处理

## 调整显示参数

编辑 `display.py` 中的 `CONFIG` 字典：

```python
CONFIG = {
    'alpha':          0.88,      # 透明度，0~1
    'auto_hide_sec':  8,         # 自动隐藏秒数
    'position':       'bottom',  # 位置：bottom / top / center
    'margin_bottom':  60,        # 距屏幕底部像素
    'font_answer':    ('微软雅黑', 18, 'bold'),  # 答案字体大小
}
```

## 题库格式要求

xlsx 文件，每个 Sheet 格式如下：

| 序号 | 题目内容 | 标准答案 |
|------|----------|----------|
| 1    | 题干文字 | A        |
| 2    | 题干文字 | Y        |

支持多个 Sheet，自动全部加载。
