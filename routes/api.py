"""
通用 API 蓝图
- /api/log - 获取日志
- /api/process - 处理 Excel 文件
- /api/stats - 统计信息
- /api/apply/edit - 数据处理（删除行/列、排序、筛选）
"""
from flask import Blueprint, request, jsonify
from services.excel_service import ExcelService
from services.logger import Logger
from services.data_processor import DataProcessor

logger = Logger()

api_bp = Blueprint('api', __name__)


@api_bp.route('/api/health')
def health():
    """健康检查"""
    return jsonify({'status': 'ok'}), 200


@api_bp.route('/api/log')
def get_log():
    """
    获取日志
    GET /api/log?lines=100
    """
    lines = int(request.args.get('lines', 100))
    return jsonify({
        'messages': Logger.get_recent_messages(lines)
    }), 200


@api_bp.route('/api/process', methods=['POST'])
def process():
    """
    处理 Excel 文件
    POST /api/process
    {
        "upload_path": "...",
        "process_type": "merge"
    }
    """
    data = request.json
    if not data or 'upload_path' not in data:
        return jsonify({'error': '缺少上传路径'}), 400

    process_type = data.get('process_type', 'merge')
    result = ExcelService().process(data['upload_path'], process_type)

    return jsonify({
        'message': '处理完成',
        'result': result
    }), 200


@api_bp.route('/api/stats')
def stats():
    """获取统计数据"""
    from services.excel_service import ExcelService
    service = ExcelService()
    try:
        result = service.get_stats()
    except Exception as e:
        return jsonify({
            'total_files': 0,
            'total_rows': 0,
            'total_columns': 0,
            'error': f'读取数据失败：{str(e)}'
        }), 200
    return jsonify(result), 200


@api_bp.route('/api/clear', methods=['POST'])
def clear_data():
    """
    删除所有导入的 Excel 文件和合并数据
    POST /api/clear
    """
    from services.excel_service import ExcelService
    service = ExcelService()
    result = service.clear_all_data()
    return jsonify(result), 200


@api_bp.route('/api/apply/edit', methods=['POST'])
def apply_edit():
    """
    数据处理：删除行/列、排序、筛选
    POST /api/apply/edit
    {
        "action": "delete_rows|delete_columns|sort|filter",
        "data": { ... 根据 action 不同，传入不同参数 }
    }
    参数示例：
    - delete_rows: { "row_indices": [0,2,5] }
    - delete_columns: { "columns": ["电话", "邮箱"] }
    - sort: { "sort_column": "姓名", "ascending": true }
    - filter: { "filter_column": "姓名", "filter_value": "张三", "filter_type": "contains" }
    """
    try:
        data = request.json
        if not data or 'action' not in data:
            return jsonify({'error': '缺少操作类型'}), 400

        action = data['action']
        processor = DataProcessor()

        result = processor.edit(
            action=action,
            row_indices=data.get('row_indices', []),
            columns=data.get('columns', []),
            sort_column=data.get('sort_column', ''),
            ascending=data.get('ascending', True),
            filter_column=data.get('filter_column', ''),
            filter_value=data.get('filter_value', ''),
            filter_type=data.get('filter_type', 'contains')
        )

        return jsonify(result), 200
    except Exception as e:
        logger.error(f"数据处理异常: {e}")
        return jsonify({
            'status': 'error',
            'error': f'服务器处理异常: {str(e)}'
        }), 500