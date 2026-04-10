# Bundle Hunter

自动采集 [其乐 Keylol](https://keylol.com) 论坛慈善包板块的帖子正文与评论，导出为 Markdown 文件，作为后续 AI 知识库编译的原始数据源。

灵感来自 [Karpathy 的 LLM Knowledge Base 方法](https://x.com/karpathy/status/2039805659525644595) —— 用 LLM 将原始数据增量编译为结构化 wiki。

## 快速开始

### 1. 安装依赖

```bash
git clone https://github.com/zhaoyu123213/keylol-bundle-tracker.git
cd keylol-bundle-tracker
pip install -r requirements.txt
```

### 2. 配置

复制配置模板并填入你的 Cookie：

```bash
cp config.yaml.example config.yaml
```

编辑 `config.yaml`：

```yaml
# 必填：你的 keylol 登录 Cookie
cookie: "dz_2132_auth=xxx; dz_2132_saltkey=xxx; ..."

# 数据输出目录（可自定义）
output_dir: "raw/keylol"

# 采集设置（一般不用改）
scrape:
  forum_fid: 271              # 慈善包板块 ID
  max_list_pages: 10          # 列表最多翻几页
  max_comment_count: 100      # 每帖最多抓几条评论
  request_delay: 0.6          # 请求间隔（秒）
  user_agent: "Mozilla/5.0 ..."
```

### 3. 获取 Cookie

1. 浏览器打开 [keylol.com](https://keylol.com) 并确认已登录
2. 按 F12 打开开发者工具
3. 切到 Network 标签 → 刷新页面
4. 点击列表中第一个请求
5. 右侧找到 Request Headers → Cookie 那一行，右键复制值
6. 粘贴到 `config.yaml` 的 `cookie:` 后面

> Cookie 会过期，如果采集时提示"需要登录"，重新获取一次即可。

### 4. 运行

**GUI 方式：**

```bash
python app.py
```

**命令行方式：**

```bash
# 采集今天
python scraper.py

# 采集指定日期
python scraper.py -d 2026-04-09
```

## 输出结构

```
raw/keylol/
├── 2026-04-09_1034537.md
├── 2026-04-09_1034609.md
├── 2026-04-10_1034712.md
└── ...
```

每个 MD 文件包含：
- YAML front-matter（标题、作者、日期、URL、帖子 ID）
- 帖子正文（Markdown 格式）
- 评论区（最多 100 条）

## 定时采集（可选）

以管理员身份运行 `setup_task.bat`，创建每天 10:00 和 20:00 的 Windows 定时任务。

## 项目规划

```
raw/              ← 爬虫产出（当前阶段）
├── keylol/       ← 其乐论坛数据
├── steamdb/      ← 后续：SteamDB 数据
└── ...           ← 更多数据源

wiki/             ← AI 编译产出（下一阶段）
├── bundles/      ← 每个慈善包条目
├── games/        ← 游戏条目（跨包汇总）
└── insights/     ← AI 分析洞察

prompts/          ← AI 编译指令
```

## License

MIT
