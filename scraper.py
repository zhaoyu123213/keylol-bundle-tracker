"""Keylol 慈善包板块爬虫"""

import os
import re
import sys
import time
import yaml
import logging
import argparse
import requests
from datetime import datetime, date, timedelta
from pathlib import Path
from bs4 import BeautifulSoup

import html_to_md

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("keylol")

BASE_URL = "https://keylol.com"


def load_config() -> dict:
    config_path = Path(__file__).parent / "config.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def make_session(cfg: dict) -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": cfg["scrape"]["user_agent"],
        "Cookie": cfg["cookie"],
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    return s


def fetch(session: requests.Session, url: str, delay: float = 0.6) -> str:
    time.sleep(delay)
    resp = session.get(url, timeout=15)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or "utf-8"
    return resp.text


# --- 帖子列表解析 ---

def parse_thread_list(html: str) -> list[dict]:
    """从板块列表页解析帖子元信息"""
    soup = BeautifulSoup(html, "html.parser")
    threads = []

    # 只取普通帖子（normalthread_），跳过置顶帖（stickthread_）
    for tbody in soup.select('#threadlisttableid > tbody[id^="normalthread_"]'):
        try:
            title_el = tbody.select_one("a.s.xst")
            if not title_el:
                continue

            title = title_el.get_text(strip=True)
            href = title_el.get("href", "")
            url = href if href.startswith("http") else f"{BASE_URL}/{href.lstrip('/')}"

            # keylol href 格式: t1034609-1-1 或 thread-1034609-1-1
            tid_match = re.search(r"(?:thread-|(?:^|/)t)(\d+)", href) or re.search(r"\bt(\d+)-", href)
            tid = tid_match.group(1) if tid_match else ""

            author_el = tbody.select_one("td.by cite a") or tbody.select_one(".by a")
            author = author_el.get_text(strip=True) if author_el else ""

            # 日期：优先取第一个 td.by 里的 span[title]（发帖时间）
            # keylol 有两个 td.by：第一个是发帖时间，第二个是最后回复时间
            by_cells = tbody.select("td.by")
            date_text = ""
            if by_cells:
                first_by = by_cells[0]
                span = first_by.select_one("em span[title]")
                if span:
                    date_text = span.get("title", "")
                else:
                    em = first_by.select_one("em")
                    if em:
                        date_text = em.get_text(strip=True)

            if not tid:
                log.debug("跳过无 tid 的帖子: %s", title[:30])
                continue

            threads.append({
                "tid": tid,
                "title": title,
                "url": url,
                "author": author,
                "date_text": date_text,
            })
        except Exception as e:
            log.debug("解析帖子失败: %s", e)
            continue

    log.debug("本页解析到 %d 个普通帖子", len(threads))
    return threads


def matches_date(date_text: str, target: date) -> bool:
    """判断日期文本是否匹配目标日期"""
    if not date_text:
        return False

    target_str = f"{target.year}-{target.month}-{target.day}"

    # 从 span title 提取日期：格式 "2026-4-9" 或 "2026-4-9 12:30"
    match = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", date_text)
    if match:
        d = f"{match.group(1)}-{int(match.group(2))}-{int(match.group(3))}"
        return d == target_str

    # "昨天" = 今天的前一天
    today = date.today()
    if "昨天" in date_text and target == today - timedelta(days=1):
        return True
    if "前天" in date_text and target == today - timedelta(days=2):
        return True

    # 相对时间（"3分钟前"、"2小时前"）只在目标是今天时匹配
    if target == today and re.search(r"分钟前|小时前|秒前", date_text):
        return True

    return False


# --- 帖子内容解析 ---

def parse_thread_page(html: str) -> list[dict]:
    """解析帖子页面中的所有楼层"""
    soup = BeautifulSoup(html, "html.parser")
    posts = []

    for post_div in soup.select('[id^="post_"]'):
        # 精确定位正文：postmessage_ 是 Discuz 帖子正文的精确容器
        content_el = post_div.select_one('[id^="postmessage_"]') or post_div.select_one(".t_f")
        if not content_el:
            continue

        # 移除无用元素（广告、签名、提示、表情提示等）
        for tag in content_el.select(
            "script, style, .pstatus, .tip, .aimg_tip, "
            ".sign_inner, .bm_c, .locked, "
            "div.modact, div.pattl, div.rusession, "
            "div[id^='aimg_'], .a_pr, .a_pl"
        ):
            tag.decompose()

        # 移除 Discuz 广告/推广图片
        for img in content_el.select("img"):
            src = img.get("src", "") or img.get("file", "")
            # 移除论坛系统图标
            if any(x in src for x in ["/static/", "/template/", "forum.php", "member.php"]):
                img.decompose()
                continue
            # 移除常见广告/推广图片（右侧栏广告）
            if any(x in src.lower() for x in [
                "humblebundle.com/misc", "humble-images", "hb.imgix.net",
                "/ad/", "/ads/", "/banner/", "/promo/",
                "keylol.com/sdo", "keylol.com/static/image/common"
            ]):
                img.decompose()

        # 移除推广链接包裹的图片（如 promo.humblebundle.com 的横幅）
        for a_tag in content_el.select("a[href]"):
            href = a_tag.get("href", "").lower()
            if any(x in href for x in ["promo.humblebundle.com", "utm_campaign", "utm_medium=paid"]):
                # 这是推广链接，如果里面只有图片就整个移除
                children = [c for c in a_tag.children if c.name or (c.string and c.string.strip())]
                if all(getattr(c, 'name', None) == 'img' for c in children if hasattr(c, 'name')):
                    a_tag.decompose()

        author_el = post_div.select_one(".authi a") or post_div.select_one(".pi a")
        author = author_el.get_text(strip=True) if author_el else ""

        date_el = post_div.select_one(".authi em") or post_div.select_one(".pi em")
        date_text = ""
        if date_el:
            date_text = date_el.get("title", "") or date_el.get_text(strip=True)

        content_html = str(content_el)

        posts.append({
            "author": author,
            "date_text": date_text,
            "content_html": content_html,
        })

    return posts


def get_max_page(html: str) -> int:
    """获取帖子总页数"""
    soup = BeautifulSoup(html, "html.parser")
    last_link = soup.select_one(".pg a.last")
    if last_link:
        match = re.search(r"page=(\d+)", last_link.get("href", ""))
        if match:
            return int(match.group(1))

    max_p = 1
    for a in soup.select(".pg a"):
        try:
            num = int(a.get_text(strip=True))
            if num > max_p:
                max_p = num
        except ValueError:
            continue
    return max_p


# --- 单个帖子完整抓取 ---

def scrape_thread(session: requests.Session, thread: dict, cfg: dict) -> dict:
    """抓取单个帖子的正文 + 评论"""
    delay_s = cfg["scrape"]["request_delay"]
    max_comments = cfg["scrape"]["max_comment_count"]

    # 使用标准 URL 格式（短链可能返回精简页面，回复不在里面）
    std_url = f"{BASE_URL}/forum.php?mod=viewthread&tid={thread['tid']}&page=1"
    first_html = fetch(session, std_url, delay_s)
    max_page = get_max_page(first_html)
    all_posts = parse_thread_page(first_html)

    log.info("  第1页: %d 个楼层, 共 %d 页", len(all_posts), max_page)

    # 计算需要翻几页（Discuz 默认每页约15楼）
    pages_needed = min(max_page, (max_comments // 15) + 2)

    for p in range(2, pages_needed + 1):
        if len(all_posts) >= max_comments + 1:
            break
        page_url = f"{BASE_URL}/forum.php?mod=viewthread&tid={thread['tid']}&page={p}"
        try:
            html = fetch(session, page_url, delay_s)
            posts = parse_thread_page(html)
            all_posts.extend(posts)
        except Exception as e:
            log.warning("帖子 %s 第%d页加载失败: %s", thread["tid"], p, e)

    main_post = all_posts[0] if all_posts else None
    comments = all_posts[1: max_comments + 1]

    return {
        "thread": thread,
        "main_post": main_post,
        "comments": comments,
    }


# --- 生成 Markdown ---

def thread_to_markdown(data: dict) -> str:
    """将帖子数据转为 Markdown 文件内容"""
    t = data["thread"]
    main = data["main_post"]
    comments = data["comments"]

    lines = [
        f"---",
        f"title: \"{t['title']}\"",
        f"author: \"{t['author']}\"",
        f"date: \"{t['date_text']}\"",
        f"url: \"{t['url']}\"",
        f"tid: \"{t['tid']}\"",
        f"scraped_at: \"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\"",
        f"---",
        f"",
        f"# {t['title']}",
        f"",
    ]

    # 正文
    if main:
        md_content = html_to_md.convert(main["content_html"])
        lines.append(md_content)
    else:
        lines.append("*正文为空*")

    # 评论
    if comments:
        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append(f"## 评论 ({len(comments)} 条)")
        lines.append("")

        for i, c in enumerate(comments, 1):
            author = c["author"] or "匿名"
            date_text = c["date_text"] or ""
            md_comment = html_to_md.convert(c["content_html"])

            lines.append(f"### #{i} {author}　{date_text}")
            lines.append("")
            lines.append(md_comment)
            lines.append("")

    return "\n".join(lines)


# --- 主流程 ---

def run(target_date: date = None):
    cfg = load_config()

    if not cfg.get("cookie"):
        log.error("请先在 config.yaml 中填写 cookie")
        return

    if target_date is None:
        target_date = date.today()

    session = make_session(cfg)
    fid = cfg["scrape"]["forum_fid"]
    delay_s = cfg["scrape"]["request_delay"]
    max_list_pages = cfg["scrape"]["max_list_pages"]

    date_str = target_date.strftime("%Y-%m-%d")
    output_dir = Path(cfg["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    log.info("开始采集 %s 的慈善包信息", date_str)

    # 第一步：爬取帖子列表
    today_threads = []
    for page in range(1, max_list_pages + 1):
        log.info("列表第 %d 页...", page)
        url = f"{BASE_URL}/forum.php?mod=forumdisplay&fid={fid}&page={page}"
        try:
            html = fetch(session, url, delay_s)
        except Exception as e:
            log.error("列表第%d页加载失败: %s", page, e)
            break

        threads = parse_thread_list(html)
        if not threads:
            log.info("第 %d 页无帖子，停止翻页", page)
            break

        log.info("  解析到 %d 个帖子", len(threads))
        today_count = 0
        for t in threads:
            if matches_date(t["date_text"], target_date):
                today_threads.append(t)
                today_count += 1
            else:
                log.debug("  跳过: %s (日期: %s)", t["title"][:30], t["date_text"])

        if today_count == 0:
            log.info("第 %d 页无今日帖子，停止翻页", page)
            break

    # 去重
    seen = set()
    unique = []
    for t in today_threads:
        if t["tid"] not in seen:
            seen.add(t["tid"])
            unique.append(t)

    log.info("今日共 %d 个帖子", len(unique))

    if not unique:
        log.info("今天没有新帖子")
        return

    # 第二步：逐个抓取正文+评论
    all_data = []
    for i, t in enumerate(unique):
        log.info("[%d/%d] %s", i + 1, len(unique), t["title"])
        try:
            data = scrape_thread(session, t, cfg)
            all_data.append(data)

            # 写入单个帖子 MD
            md = thread_to_markdown(data)
            md_path = output_dir / f"{date_str}_{t['tid']}.md"
            md_path.write_text(md, encoding="utf-8")
            log.info("  → 已保存 %s", md_path)
        except Exception as e:
            log.error("  → 抓取失败: %s", e)

    log.info("采集完成")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Keylol 慈善包采集")
    parser.add_argument(
        "-d", "--date",
        help="指定采集日期，格式 YYYY-MM-DD（默认今天）",
        default=None,
    )
    args = parser.parse_args()

    target = None
    if args.date:
        try:
            target = datetime.strptime(args.date, "%Y-%m-%d").date()
        except ValueError:
            log.error("日期格式错误，请使用 YYYY-MM-DD，例如 2026-04-09")
            sys.exit(1)

    run(target)
