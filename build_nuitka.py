"""
Nuitka 打包脚本
- 打包为单文件 exe，无控制台黑框
- 自动包含模板、静态资源、启动器配置
"""
import os
import sys
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# ============================================================
# 配置区
# ============================================================
APP_NAME = "ExcelManager"
ENTRY_POINT = BASE_DIR / "app.py"
ICON_PATH = BASE_DIR / "main.ico"  # 使用仓库根目录下的 main.ico 作为图标
OUTPUT_FILENAME = "ECM.exe"  # 生成 exe 名称

# 需要打包进 exe 的数据目录（相对于 BASE_DIR）
DATA_DIRS = [
    "templates",
    "static",
    "launcher",
]

# 需要额外包含的数据文件（相对于 BASE_DIR）
DATA_FILES = [
    "launcher/launcher_settings.json",
]

# Nuitka 额外参数
NUITKA_ARGS = [
    # 输出目录
    f"--output-dir={BASE_DIR / 'build'}",
    # 单文件模式
    "--onefile",
    # 无控制台窗口（不显示黑框）
    "--windows-console-mode=disable",
    # 启用压缩
    "--lto=yes",
    # 产品信息
    f"--product-name={APP_NAME}",
    "--file-version=1.0.0",
    "--product-version=1.0.0",
    "--file-description=Excel 自动整理助手",
    # 公司名
    "--company-name=TCM",
    # 包含 tkinter 支持（启动器 UI）
    "--enable-plugin=tk-inter",
    # 包含必要模块（Flask + Excel 处理 + 网络请求）
    "--include-package=flask",
    "--include-package=openpyxl",
    "--include-package=pandas",
    "--include-package=werkzeug",
    "--include-package=jinja2",
    "--include-package=markupsafe",
    "--include-package=click",
    "--include-package=itsdangerous",
    "--include-package=certifi",
    "--include-package=urllib3",
    # 包含 Excel 相关模块
    "--include-package=openpyxl.utils",
    "--include-package=openpyxl.workbook",
    "--include-package=pandas.io",
    "--include-package=pandas._libs",
    # 排除不必要的测试模块（避免 numpy/numba 冲突）
    "--nofollow-import-to=pandas.tests",
    "--nofollow-import-to=pandas.util._test_decorators",
    "--nofollow-import-to=numba",
    # 静默模式，减少输出
    "--quiet",
]

if ICON_PATH and ICON_PATH.exists():
    NUITKA_ARGS.append(f"--windows-icon-from-ico={ICON_PATH}")

# 指定输出文件名（放到 build 目录下）
NUITKA_ARGS.append(f"--output-filename={BASE_DIR / 'build' / OUTPUT_FILENAME}")

# ============================================================
# 自动添加数据文件参数
# ============================================================
for d in DATA_DIRS:
    src = BASE_DIR / d
    if src.is_dir():
        NUITKA_ARGS.append(f"--include-data-dir={src}={d}")

for f in DATA_FILES:
    src = BASE_DIR / f
    if src.exists():
        NUITKA_ARGS.append(f"--include-data-file={src}={f}")

# ============================================================
# 执行打包
# ============================================================
def main():
    print("=" * 60)
    print(f"  开始打包: {APP_NAME}")
    print(f"  入口文件: {ENTRY_POINT}")
    print(f"  无控制台模式: 是")
    print("=" * 60)

    cmd = [sys.executable, "-m", "nuitka", str(ENTRY_POINT)] + NUITKA_ARGS

    print(f"\n执行命令:\n{' '.join(cmd)}\n")

    try:
        subprocess.run(cmd, check=True)
        print("\n" + "=" * 60)
        print("  ✅ 打包成功！")
        print(f"  输出目录: {BASE_DIR / 'build'}")
        output_path = BASE_DIR / 'build' / OUTPUT_FILENAME
        # 如果生成的 exe 存在，尝试用 upx 压缩（如果 upx 在 PATH 中）
        try:
            if output_path.exists():
                import shutil
                upx = shutil.which('upx')
                if upx:
                    print('检测到 upx，开始压缩可执行文件（可能需要几秒）...')
                    subprocess.run([upx, '--best', '--lzma', str(output_path)], check=True)
                    print('UPX 压缩完成。')
                else:
                    print('未检测到 upx，跳过可执行文件压缩。可通过安装 upx 来进一步减小体积。')
            else:
                print('警告：未能在预期位置找到输出可执行文件，跳过 UPX 压缩。')
        except subprocess.CalledProcessError:
            print('UPX 压缩失败（UPX 返回非零退出码），已跳过。')
        print("=" * 60)
    except subprocess.CalledProcessError as e:
        print(f"\n❌ 打包失败，错误码: {e.returncode}")
        sys.exit(1)
    except FileNotFoundError:
        print("\n❌ 未找到 Nuitka，请先安装: pip install nuitka")
        sys.exit(1)


if __name__ == "__main__":
    main()