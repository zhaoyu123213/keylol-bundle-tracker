"""Keylol 慈善包采集 - Bauhaus 风格 GUI (pywebview)"""

import os
import sys
import json
import threading
import logging
import webview
import yaml
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import scraper

APP_TITLE = "Keylol 慈善包采集"
CONFIG_PATH = Path(__file__).parent / "config.yaml"


def load_cfg():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_cfg(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        yaml.dump(cfg, f, allow_unicode=True, default_flow_style=False)


class Api:
    """暴露给前端 JS 调用的 Python 方法"""

    def __init__(self):
        self.window = None
        self._running = False
        self._logs = []

    def set_window(self, w):
        self.window = w

    # --- 配置 ---
    def get_config(self):
        cfg = load_cfg()
        return json.dumps({
            "cookie": cfg.get("cookie", ""),
            "output_dir": str(Path(cfg.get("output_dir", "data")).resolve()),
        })

    def save_config(self, cookie, output_dir):
        cfg = load_cfg()
        cfg["cookie"] = cookie
        cfg["output_dir"] = output_dir
        save_cfg(cfg)
        return json.dumps({"ok": True})

    # --- Cookie 自动获取 ---
    def auto_get_cookie(self):
        try:
            import browser_cookie3
            # 尝试多个浏览器
            for getter, name in [
                (browser_cookie3.chrome, "Chrome"),
                (browser_cookie3.edge, "Edge"),
                (browser_cookie3.firefox, "Firefox"),
            ]:
                try:
                    cj = getter(domain_name="keylol.com")
                    parts = [f"{c.name}={c.value}" for c in cj if "keylol" in c.domain]
                    if parts:
                        cookie_str = "; ".join(parts)
                        return json.dumps({"ok": True, "cookie": cookie_str, "browser": name})
                except Exception:
                    continue
            return json.dumps({"ok": False, "error": "未在 Chrome/Edge/Firefox 中找到 keylol 的登录 Cookie，请确认已在浏览器中登录 keylol.com"})
        except ImportError:
            return json.dumps({"ok": False, "error": "缺少 browser_cookie3 库，请运行 pip install browser-cookie3"})
        except Exception as e:
            return json.dumps({"ok": False, "error": str(e)})

    # --- 采集 ---
    def start_scrape(self, date_str):
        if self._running:
            return json.dumps({"ok": False, "error": "正在采集中"})
        self._running = True
        self._logs = []
        thread = threading.Thread(target=self._do_scrape, args=(date_str,), daemon=True)
        thread.start()
        return json.dumps({"ok": True})

    def _do_scrape(self, date_str):
        try:
            target = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            self._push_log("error", "日期格式错误")
            self._running = False
            self._fire("scrape-done", {"success": False})
            return

        # 设置日志捕获
        handler = _CallbackHandler(self._push_log)
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s", datefmt="%H:%M:%S"))
        logger = logging.getLogger("keylol")
        logger.handlers.clear()
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

        try:
            scraper.run(target)
            self._fire("scrape-done", {"success": True, "date": date_str})
        except Exception as e:
            self._push_log("error", f"采集失败: {e}")
            self._fire("scrape-done", {"success": False})
        finally:
            self._running = False

    def _push_log(self, level, msg):
        self._logs.append({"level": level, "msg": msg})
        if self.window:
            self.window.evaluate_js(f"window._onLog({json.dumps({'level': level, 'msg': msg})})")

    def _fire(self, event, data):
        if self.window:
            self.window.evaluate_js(f"window._onEvent('{event}', {json.dumps(data)})")

    def poll_logs(self):
        logs = self._logs[:]
        self._logs.clear()
        return json.dumps(logs)

    def is_running(self):
        return json.dumps(self._running)

    # --- 文件操作 ---
    def open_output(self, date_str):
        cfg = load_cfg()
        p = Path(cfg.get("output_dir", "raw/keylol"))
        if p.exists():
            os.startfile(str(p))
            return json.dumps({"ok": True})
        return json.dumps({"ok": False, "error": "目录不存在"})

    def choose_folder(self):
        result = self.window.create_file_dialog(webview.FOLDER_DIALOG)
        if result and len(result) > 0:
            return json.dumps({"ok": True, "path": result[0]})
        return json.dumps({"ok": False})


class _CallbackHandler(logging.Handler):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def emit(self, record):
        level = record.levelname.lower()
        msg = self.format(record)
        self.callback(level, msg)


# --- 启动 ---
def main():
    api = Api()
    html_path = str(Path(__file__).parent / "ui" / "index.html")
    window = webview.create_window(
        APP_TITLE,
        url=html_path,
        js_api=api,
        width=760,
        height=640,
        min_size=(600, 500),
        background_color="#F0F0F0",
    )
    api.set_window(window)
    webview.start(debug=False)


if __name__ == "__main__":
    main()
