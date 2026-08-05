"""
统一日志模块
- 支持控制台、文件、Web 页面
- 颜色区分：系统(白)、成功(绿)、操作(蓝)、警告(黄)、错误(红)
- 同一事件只输出一次，禁止重复刷屏
"""
import os
import logging
from datetime import datetime

# 全局日志消息存储（用于 Web 页面显示）
log_messages = []

# ANSI 颜色码
COLORS = {
    'SYSTEM': '\033[97m',     # 白色
    'SUCCESS': '\033[92m',    # 绿色
    'ACTION': '\033[94m',     # 蓝色
    'WARNING': '\033[93m',    # 黄色
    'ERROR': '\033[91m',      # 红色
    'RESET': '\033[0m',
}

# 日志类型映射
LOG_TYPES = {
    'SYSTEM': logging.INFO,
    'SUCCESS': logging.INFO,
    'ACTION': logging.INFO,
    'WARNING': logging.WARNING,
    'ERROR': logging.ERROR,
}


def setup_logger(log_folder='logs'):
    """初始化日志配置"""
    os.makedirs(log_folder, exist_ok=True)
    log_file = os.path.join(log_folder, 'app.log')

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler(),
        ]
    )
    _log('SYSTEM', f"日志已初始化: {log_file}")


def _log(level: str, message: str):
    """内部日志写入（去重 + 颜色）"""
    if log_messages and log_messages[-1]['message'] == message:
        return  # 去重：连续相同消息跳过
    log_messages.append({
        'level': level,
        'message': message,
        'time': datetime.now().isoformat(),
    })
    color = COLORS.get(level, COLORS['RESET'])
    log_level = LOG_TYPES.get(level, logging.INFO)
    logging.log(log_level, f"{color}{message}{COLORS['RESET']}")


class Logger:
    """统一日志类"""

    @staticmethod
    def system(message):
        """系统信息（白色）"""
        _log('SYSTEM', message)

    @staticmethod
    def success(message):
        """成功信息（绿色）"""
        _log('SUCCESS', message)

    @staticmethod
    def action(message):
        """操作信息（蓝色）"""
        _log('ACTION', message)

    @staticmethod
    def warning(message):
        """警告信息（黄色）"""
        _log('WARNING', message)

    @staticmethod
    def error(message):
        """错误信息（红色）"""
        _log('ERROR', message)

    @staticmethod
    def info(message):
        """兼容旧代码：映射到 SYSTEM"""
        _log('SYSTEM', message)

    @staticmethod
    def debug(message):
        """DEBUG 已禁用"""
        pass

    @staticmethod
    def get_recent_messages(limit=100):
        """获取最近的消息"""
        return log_messages[-limit:]