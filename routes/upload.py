"""
上传蓝图
- 接收 Excel 文件
- 校验文件类型和大小
- 保存文件并返回路径
- 自动处理 Excel
"""
import os
from flask import Blueprint, request, jsonify, current_app
from services.logger import Logger
from services.excel_service import ExcelService

logger = Logger()

upload_bp = Blueprint('upload', __name__)


@upload_bp.route('/api/upload', methods=['POST'])
def upload():
    """
    上传 Excel 文件并自动处理
    POST /api/upload
    """
    files = request.files.getlist('files')
    if not files:
        files = request.files.getlist('file')
    if not files and 'file' in request.files:
        files = [request.files['file']]

    if not files:
        return jsonify({'error': '没有文件上传'}), 400

    allowed_ext = current_app.config.get('ALLOWED_EXTENSIONS', {'xlsx', 'xls'})
    max_size = current_app.config.get('MAX_UPLOAD_SIZE', 50 * 1024 * 1024)
    upload_folder = current_app.config.get('UPLOAD_FOLDER', 'uploads')
    os.makedirs(upload_folder, exist_ok=True)

    service = ExcelService()
    response_items = []

    for file in files:
        if file.filename == '':
            response_items.append({
                'filename': '',
                'status': 'error',
                'message': '文件名为空'
            })
            continue

        if not any(file.filename.lower().endswith(f'.{ext}') for ext in allowed_ext):
            response_items.append({
                'filename': file.filename,
                'status': 'error',
                'message': '不支持的文件类型'
            })
            continue

        file.seek(0, 2)
        size = file.tell()
        file.seek(0)
        if size > max_size:
            response_items.append({
                'filename': file.filename,
                'status': 'error',
                'message': '文件过大',
                'size': size
            })
            continue

        save_path = os.path.join(upload_folder, file.filename)
        file.save(save_path)
        logger.info(f"文件上传成功: {file.filename} ({size} bytes)")

        try:
            result = service.process(save_path, 'merge')
            response_items.append({
                'filename': file.filename,
                'size': size,
                'path': save_path,
                'status': 'success' if result.get('status') == 'success' else 'warning',
                'process_result': result,
                'message': '文件上传并处理成功' if result.get('status') == 'success' else result.get('message', '文件上传成功，但处理结果异常')
            })

            if result.get('status') == 'success':
                logger.info(f"文件处理成功: {file.filename}, 共 {result.get('total', 0)} 条数据")
            else:
                logger.error(f"文件处理失败: {file.filename}, {result.get('message', '未知错误')}")
        except Exception as e:
            logger.error(f"处理 Excel 失败: {e}")
            response_items.append({
                'filename': file.filename,
                'size': size,
                'path': save_path,
                'status': 'error',
                'message': '文件上传成功，但处理失败',
                'error': str(e)
            })

    success_count = sum(1 for item in response_items if item.get('status') in {'success', 'warning'})
    return jsonify({
        'message': '文件上传并处理完成',
        'results': response_items,
        'success_count': success_count,
        'total_count': len(response_items)
    }), 200