"""
Flask 程序入口
- 创建 App
- 加载配置
- 注册 Blueprint
- 初始化公共组件
- 启动服务
"""
import os
import sys
from pathlib import Path
from flask import Flask
from config import Config

BASE_DIR = Path(__file__).resolve().parent

try:
    from launcher.launcher import LauncherApp
except ImportError:
    LauncherApp = None


def create_app():
    """创建 Flask 应用"""
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / 'templates'),
        static_folder=str(BASE_DIR / 'static')
    )

    # 加载配置
    app.config.from_object(Config)

    # 创建必要目录
    os.makedirs(app.config.get('UPLOAD_FOLDER'), exist_ok=True)
    os.makedirs(app.config.get('OUTPUT_FOLDER'), exist_ok=True)
    os.makedirs(app.config.get('LOG_FOLDER'), exist_ok=True)

    # 注册蓝图
    from routes.home import home_bp
    from routes.upload import upload_bp
    from routes.export import export_bp
    from routes.api import api_bp

    app.register_blueprint(home_bp)
    app.register_blueprint(upload_bp)
    app.register_blueprint(export_bp)
    app.register_blueprint(api_bp)

    # 初始化日志
    from services.logger import setup_logger
    setup_logger(app.config.get('LOG_FOLDER'))

    return app


def main():
    """启动服务"""
    use_service = '--service' in sys.argv or os.environ.get('FLASK_SERVICE') == '1'
    if not use_service and LauncherApp is not None:
        launcher = LauncherApp()
        launcher.start()
        return

    app = create_app()
    host = app.config.get('FLASK_HOST', '127.0.0.1')
    port = app.config.get('FLASK_PORT', 5002)
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    app.run(host=host, port=port, debug=debug, use_reloader=False)


if __name__ == '__main__':
    main()




