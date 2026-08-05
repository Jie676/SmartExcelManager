"""
主页蓝图
- 展示系统信息
- 提供上传、导出入口
"""
from flask import Blueprint, render_template

home_bp = Blueprint('home', __name__)


@home_bp.route('/')
def index():
    """主页，默认显示文件导入页面"""
    return render_template('index.html',
                           app_name='Excel 自动整理助手',
                           app_version='2.0.0',
                           initial_page='file-organize')


@home_bp.route('/health')
def health():
    """健康检查"""
    from flask import jsonify
    return jsonify(status='ok', app='Excel 自动整理助手', version='2.0.0')