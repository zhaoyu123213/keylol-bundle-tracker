# Bundle Hunter

自动采集 [其乐 Keylol](https://keylol.com) 论坛慈善包板块的帖子正文与评论，导出为 Markdown 文件，作为后续 AI 知识库编译的原始数据源。

灵感来自 [Karpathy 的 LLM Knowledge Base 方法](https://x.com/karpathy/status/2039805659525644595) —— 用 LLM 将原始数据增量编译为结构化 wiki。

## 快速开始

### GUI 方式

```bash
pip install -r requirements.txt
python app.py
```

粘贴 Cookie → 选日期 → 点击采集

### 命令行方式

```bash
# 采集今天
python scraper.py

# 采集指定日期
python scraper.py -d 2026-04-09
```

## 获取 Cookie

1. 浏览器打开 keylol.com 并确认已登录
2. F12 → Network → 刷新页面
3. 点击第一个请求 → Request Headers → Cookie 整行复制
4. 粘贴到 GUI 或 `config.yaml` 中

## 输出结构

```
raw/keylol/
├── 2026-04-09_1034537.md    # {日期}_{帖子ID}.md
├── 2026-04-09_1034609.md
├── 2026-04-10_1034712.md
└── ...
```

每个 MD 文件包含 YAML front-matter（标题、作者、日期、URL）+ 正文 + 评论。

## 定时采集

以管理员身份运行 `setup_task.bat`，创建每天 10:00 和 20:00 的 Windows 定时任务。也可以改成自己需要的时间

