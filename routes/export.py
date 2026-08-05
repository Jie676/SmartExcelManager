"""
导出蓝图
- 导出签到表
- 文件下载
"""
import os
from pathlib import Path
from flask import Blueprint, request, jsonify, send_file
from services.excel_service import ExcelService
from services.logger import Logger

logger = Logger()

export_bp = Blueprint('export', __name__)


@export_bp.route('/api/export', methods=['POST'])
def export_excel():
    """
    导出 Excel 文件
    POST /api/export
    {
        "output_name": "output.xlsx"  (可选)
    }
    """
    data = request.json

    if not data:
        return jsonify({'error': '没有请求数据'}), 400

    output_name = data.get('output_name', None)

    excel_service = ExcelService()
    result = excel_service.export(output_name)

    if result.get('status') == 'success':
        output_path = result.get('output_path')
        filename = result.get('filename') or os.path.basename(output_path) if output_path else None
        return jsonify({
            'message': '导出成功',
            'output_path': output_path,
            'filename': filename
        }), 200
    else:
        return jsonify({
            'error': result.get('message', '导出失败')
        }), 500


@export_bp.route('/api/export/print-ready', methods=['POST'])
def export_print_ready():
    """
    导出打印就绪的 Excel 文件
    POST /api/export/print-ready
    {
        "output_name": "打印布局.xlsx" (可选),
        "layout": { ... 打印设计器布局 }
    }
    """
    data = request.json or {}
    layout = data.get('layout')
    output_name = data.get('output_name', None)

    if not layout:
        return jsonify({'error': '缺少打印布局参数'}), 400

    excel_service = ExcelService()
    result = excel_service.export_print_ready(layout, output_name)

    if result.get('status') == 'success':
        output_path = result.get('output_path')
        filename = result.get('filename') or os.path.basename(output_path) if output_path else None
        return jsonify({
            'message': '导出成功',
            'output_path': output_path,
            'filename': filename
        }), 200

    return jsonify({
        'error': result.get('message', '导出失败')
    }), 500


@export_bp.route('/api/download')
def download():
    """
    下载文件
    GET /api/download?path=全部数据.xlsx
    """
    # 使用 __file__ 获取项目根目录，避免 cwd 问题
    project_root = Path(__file__).resolve().parent.parent
    output_dir = (project_root / 'outputs').resolve()
    data_dir = (project_root / 'data').resolve()

    raw_path = request.args.get('path', '').strip()
    if not raw_path:
        return jsonify({'error': '缺少文件路径'}), 400

    requested_path = Path(raw_path)
    if requested_path.is_absolute():
        file_path = requested_path
    else:
        # 先检查 outputs 目录（导出文件），再检查 data 目录（合并数据）
        candidates = [output_dir / requested_path.name, data_dir / requested_path.name]
        file_path = None
        for candidate in candidates:
            if candidate.resolve().exists():
                file_path = candidate
                break
        if file_path is None:
            # 相对路径按项目根目录解析
            file_path = project_root / requested_path

    file_path = file_path.resolve()

    # 安全检查：只允许从 data 和 outputs 目录下载
    file_parent = file_path.parent.resolve()
    if file_parent != output_dir and file_parent != data_dir:
        return jsonify({'error': '非法文件路径'}), 400

    if not file_path.exists():
        return jsonify({'error': '文件不存在'}), 404

    return send_file(
        str(file_path),
        as_attachment=True,
        download_name=file_path.name
    )