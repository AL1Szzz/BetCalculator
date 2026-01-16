@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ==========================================
echo   🏆 博弈大师 - EXE 自动打包工具

echo ==========================================
echo.

REM 简化处理：直接使用系统路径中的 python 命令
echo [INFO] 🐍 使用系统默认 Python 环境
python --version
if errorlevel 1 (
    echo [ERROR] ❌ Python 未找到，请确保已安装 Python 3 并添加到系统 PATH
    pause
    exit /b 1
)

echo [INFO] � 检查项目依赖库...
python -m pip install -U pip

REM 检查并安装所有必要的库
set "requirements_file=requirements.txt"
if exist "%requirements_file%" (
    echo [INFO] 🔧 使用 requirements.txt 安装依赖...
    python -m pip install -r %requirements_file%
) else (
    echo [INFO] 📝 正在创建 requirements.txt 文件...
    python -m pip freeze > %requirements_file%
    echo [INFO] ✅ 依赖库清单已保存到 %requirements_file%
)

REM 确保关键库已安装
python -m pip install -U pyinstaller pyinstaller-hooks-contrib ttkbootstrap pandas numpy matplotlib openpyxl cryptography

REM 检查 PyInstaller 是否成功安装
python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] ❌ PyInstaller 安装失败
    pause
    exit /b 1
)
echo [SUCCESS] ✅ 所有依赖库安装完成

echo.
echo [INFO] 🔐 正在生成随机登录凭证...
echo.

REM Generate 10-digit random UID
set "uid="
for /l %%i in (1,1,10) do (
    set /a "digit=!random! %% 10"
    set "uid=!uid!!digit!"
)

REM Generate 8-character random password (uppercase, lowercase, digits)
set "chars=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
set "password="
for /l %%i in (1,1,8) do (
    call :get_random_char
    set "password=!password!!char!"
)

echo [RESULT] 📋
echo UID:   %uid%
echo 密码: %password%
echo.

REM Backup original main.py file
if exist "main.py.bak" (
    del "main.py.bak"
)
copy "main.py" "main.py.bak" >nul
echo [INFO] 💾 原始 main.py 已备份到 main.py.bak

REM Modify UID and password in main.py file
echo [INFO] 🔄 更新认证信息到 main.py...

REM Create a temporary Python script to update authentication info
set "temp_script=update_auth_temp.py"
echo import re > %temp_script%
echo import sys >> %temp_script%
echo. >> %temp_script%
echo # Get parameters >> %temp_script%
echo uid = sys.argv[1] >> %temp_script%
echo password = sys.argv[2] >> %temp_script%
echo stored_password = password[::-1] >> %temp_script%
echo. >> %temp_script%
echo # Read original file >> %temp_script%
echo with open('main.py', 'r', encoding='utf-8') as f: >> %temp_script%
echo     content = f.read() >> %temp_script%
echo. >> %temp_script%
echo # Update authentication constants
echo content = re.sub(r'FIXED_UID\s*=\s*"\d+"', f'FIXED_UID = "{uid}"', content) >> %temp_script%
echo content = re.sub(r'FIXED_PASSWORD_RAW\s*=\s*"[^"]+"', f'FIXED_PASSWORD_RAW = "{password}"', content) >> %temp_script%
echo # FIXED_PASSWORD_STORED 是动态计算的，不需要直接替换 >> %temp_script%
echo. >> %temp_script%
echo # Write back to file >> %temp_script%
echo with open('main.py', 'w', encoding='utf-8') as f: >> %temp_script%
echo     f.write(content) >> %temp_script%
echo. >> %temp_script%
echo print("Authentication information updated successfully!") >> %temp_script%

REM Execute the temporary script
python %temp_script% %uid% %password%

REM Delete the temporary script
del %temp_script%

if errorlevel 1 (
    echo [ERROR] ❌ 更新 main.py 失败
    echo [INFO] 🔄 恢复原始文件...
    copy "main.py.bak" "main.py" >nul
    pause
    exit /b 1
)

echo [SUCCESS] ✅ 认证信息更新成功

echo.
echo [INFO] 📦 开始使用 PyInstaller 打包...
echo.

REM 清理旧的构建文件
if exist "build\" rmdir /s /q build
if exist "dist\" rmdir /s /q dist
if exist "__pycache__\" rmdir /s /q __pycache__
echo [INFO] 🗑️  已清理旧构建文件

REM 直接使用 PyInstaller 命令行参数打包
python -m PyInstaller --clean --noconfirm ^
    --name="BetCalculator" ^
    --windowed ^
    --icon="app.ico" ^
    --add-data="config;config" ^
    --add-data="core;core" ^
    --add-data="ui;ui" ^
    --add-data="utils;utils" ^
    --hidden-import="ttkbootstrap" ^
    --hidden-import="pandas" ^
    --hidden-import="numpy" ^
    --hidden-import="matplotlib" ^
    main.py

if errorlevel 1 (
    echo [ERROR] ❌ 打包失败
    echo [INFO] 🔄 恢复原始 main.py...
    copy "main.py.bak" "main.py" >nul
    pause
    exit /b 1
)

REM 恢复原始 main.py 文件
echo [INFO] 🔄 恢复原始 main.py...
copy "main.py.bak" "main.py" >nul


echo.
echo [SUCCESS] 🎉 EXE 打包成功完成！
echo.
echo ==========================================
echo   📋 打包总结
echo ==========================================
echo.
echo 可执行文件: dist\BetCalculator.exe

echo.
echo 🔐 登录凭证信息:
echo   UID:   %uid%
echo   密码: %password%
echo.
echo ⚠️  重要提示:
echo   1. 请妥善保存上述 UID 和密码
echo   2. 忘记密码将无法登录程序
echo   3. 原始文件已恢复，main.py.bak 为备份

echo ==========================================

REM Ask to open output directory
set /p "open_dir=是否打开输出目录查看结果？(y/n): "
if /i "!open_dir!"=="y" (
    if exist "dist\" (
        echo [INFO] 📂 正在打开输出目录...
        explorer "dist\"
    ) else (
        echo [WARNING] ⚠️  输出目录不存在
    )
)

echo.
echo ==========================================
echo   ⚠️ 请务必保存以下登录信息

echo ==========================================
echo.
echo 👤 账号: %uid%
echo 🔑 密码: %password%
echo.
echo ==========================================

echo.
echo 🎯 脚本执行完成，按任意键退出...
pause >nul
exit /b 0

:get_random_char
set /a "index=!random! %% 62"
set "char=!chars:~%index%,1!"
exit /b
