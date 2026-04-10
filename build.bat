@echo off
chcp 65001 >nul
echo 正在打包为 exe...
pip install pyinstaller -q
pyinstaller --onefile --windowed --name "Keylol慈善包采集" --icon=NONE app.py --add-data "config.yaml;." --hidden-import html_to_md --hidden-import scraper
echo.
echo 打包完成！exe 在 dist 目录下
pause
