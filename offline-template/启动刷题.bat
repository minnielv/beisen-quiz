@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  北森测评刷题 - 离线版
echo  --------------------------------
echo  正在启动本地服务...
echo.

where python >nul 2>nul
if %errorlevel%==0 (
  start "" http://127.0.0.1:8787/
  python -m http.server 8787
  goto :eof
)

where py >nul 2>nul
if %errorlevel%==0 (
  start "" http://127.0.0.1:8787/
  py -m http.server 8787
  goto :eof
)

where node >nul 2>nul
if %errorlevel%==0 (
  start "" http://127.0.0.1:8787/
  npx --yes serve -l 8787 .
  goto :eof
)

echo 未检测到 Python 或 Node.js。
echo 请安装 Python 后双击本文件，或把整个文件夹拷到手机用「简易 HTTP 服务器」打开。
pause
