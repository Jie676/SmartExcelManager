"""
全局配置文件
所有配置集中管理，不在代码中写死
"""
import os

class Config:
    """默认配置"""
    # 服务配置
    HOST = os.environ.get('FLASK_HOST', '0.0.0.0')
    PORT = int(os.environ.get('FLASK_PORT', '5000'))
    DEBUG = os.environ.get('FLASK_DEBUG', '0') == '1'

    # 文件夹配置
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = os.path.join(BASE_DIR, 'data')
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    OUTPUT_FOLDER = os.path.join(BASE_DIR, 'outputs')
    LOG_FOLDER = os.path.join(BASE_DIR, 'logs')

    # 文件上传配置
    MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS = {'xlsx', 'xls'}

    # 页面高度阈值配置
    WORKSPACE_MAX_HEIGHT = 700       # 工作区最大高度（px），超过后不再撑开
    LOG_MAX_HEIGHT = 200             # 运行日志最大高度（px）
    DATA_CARD_MAX_HEIGHT = 50      # Excel 展示区最大高度（px）
    UPLOAD_AREA_MAX_HEIGHT = 350     # 上传区域最大高度（px）

    # 其他配置
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    JSON_AS_ASCII = False

    # Excel 打印导出列宽算法参数（单位：像素相关）
    EXCEL_COL_WIDTH_BASE = float(os.environ.get('EXCEL_COL_WIDTH_BASE', 3.0))
    EXCEL_COL_WIDTH_MULTIPLIER = float(os.environ.get('EXCEL_COL_WIDTH_MULTIPLIER', 1.3))
    EXCEL_COL_WIDTH_MIN = float(os.environ.get('EXCEL_COL_WIDTH_MIN', 40))
    EXCEL_COL_WIDTH_MAX = float(os.environ.get('EXCEL_COL_WIDTH_MAX', 360))

    # 统一默认端口（任务三）
    DEFAULT_PORT = int(os.environ.get('DEFAULT_PORT', '5002'))
    FLASK_HOST = os.environ.get('FLASK_HOST', '127.0.0.1')
    FLASK_PORT = int(os.environ.get('FLASK_PORT', str(DEFAULT_PORT)))
