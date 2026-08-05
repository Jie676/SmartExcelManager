"""
Excel 数据处理服务
- 删除行
- 删除列
- 按列排序
- 按列筛选
"""
import json
from pathlib import Path
from services.logger import Logger

logger = Logger()


class DataProcessor:
    """数据处理服务"""

    def __init__(self):
        self.data_dir = Path(__file__).parent.parent / 'data'
        self.merged_path = self.data_dir / 'merged_output.json'

    def load_data(self):
        """加载合并后的数据"""
        if not self.merged_path.exists():
            return None
        with open(self.merged_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def save_data(self, data):
        """保存合并后的数据"""
        with open(self.merged_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def delete_rows(self, headers, persons, row_indices):
        """
        删除指定行（0-based index）
        :param row_indices: 要删除的行索引列表
        :return: (headers, persons) 处理后的数据
        """
        indices = sorted(row_indices, reverse=True)
        new_persons = [p for i, p in enumerate(persons) if i not in indices]
        logger.info(f"删除了 {len(row_indices)} 行，剩余 {len(new_persons)} 行")
        return headers, new_persons

    def delete_columns(self, headers, persons, columns):
        """
        删除指定列（列名，精确匹配）
        :param columns: 要删除的列名列表
        :return: (headers, persons) 处理后的数据
        """
        # 过滤表头，删除指定列
        new_headers = [h for h in headers if h not in columns]
        # 过滤人员数据，删除对应列
        new_persons = []
        for person in persons:
            new_person = {}
            for h in new_headers:
                # 查找原始列名（可能是缩写或别名）
                original_key = None
                for k in person:
                    if h in k or k in h:
                        original_key = k
                        break
                if original_key:
                    new_person[h] = person.get(original_key, '')
            new_persons.append(new_person)
        logger.info(f"删除了 {len(columns)} 列，剩余 {len(new_headers)} 列")
        return new_headers, new_persons

    def sort_by_column(self, headers, persons, sort_column, ascending=True):
        """
        按指定列排序（支持升序/降序）
        :param sort_column: 排序列名（精确匹配）
        :param ascending: True 为升序，False 为降序
        :return: (headers, persons) 排序后的数据
        """
        # 找到原始列名（可能是别名）
        original_key = None
        for h in headers:
            if h == sort_column:
                original_key = h
                break
        if not original_key:
            # 尝试模糊匹配
            for k in headers:
                if sort_column in k or k in sort_column:
                    original_key = k
                    break

        if not original_key:
            logger.warning(f"未找到列 '{sort_column}'，无法排序")
            return headers, persons

        # 排序
        new_persons = sorted(persons, key=lambda p: str(p.get(original_key, '')), reverse=not ascending)
        logger.info(f"按 '{sort_column}' 排序，共 {len(new_persons)} 行")
        return headers, new_persons

    def filter_by_column(self, headers, persons, filter_column, filter_value, filter_type='contains'):
        """
        按列筛选
        :param filter_column: 筛选列名
        :param filter_value: 筛选值
        :param filter_type: 'contains'（模糊匹配）| 'exact'（精确匹配）| 'start_with'
        :return: (headers, persons) 筛选后的数据
        """
        # 找到原始列名
        original_key = None
        for h in headers:
            if h == filter_column:
                original_key = h
                break
        if not original_key:
            # 模糊匹配
            for k in headers:
                if filter_column in k or k in filter_column:
                    original_key = k
                    break

        if not original_key:
            logger.warning(f"未找到列 '{filter_column}'，无法筛选")
            return headers, persons

        # 筛选
        new_persons = []
        for p in persons:
            val = str(p.get(original_key, ''))
            if filter_type == 'contains' and filter_value in val:
                new_persons.append(p)
            elif filter_type == 'exact' and val == filter_value:
                new_persons.append(p)
            elif filter_type == 'start_with' and val.startswith(filter_value):
                new_persons.append(p)
            elif filter_type == 'end_with' and val.endswith(filter_value):
                new_persons.append(p)

        logger.info(f"筛选 '{filter_column}' {filter_type} '{filter_value}'，剩余 {len(new_persons)} 行")
        return headers, new_persons

    def edit(self, action, **kwargs):
        """
        统一编辑入口
        action: delete_rows / delete_columns / sort / filter / add_row / add_column / edit_cell
        """
        data = self.load_data()
        if not data:
            return {'status': 'error', 'message': '没有数据，请先上传文件'}

        headers = data.get('headers', [])
        persons = data.get('persons', [])

        if action == 'delete_rows':
            row_indices = kwargs.get('row_indices', [])
            headers, persons = self.delete_rows(headers, persons, row_indices)
        elif action == 'delete_columns':
            columns = kwargs.get('columns', [])
            headers, persons = self.delete_columns(headers, persons, columns)
        elif action == 'sort':
            sort_column = kwargs.get('sort_column', '')
            ascending = kwargs.get('ascending', True)
            headers, persons = self.sort_by_column(headers, persons, sort_column, ascending)
        elif action == 'filter':
            filter_column = kwargs.get('filter_column', '')
            filter_value = kwargs.get('filter_value', '')
            filter_type = kwargs.get('filter_type', 'contains')
            headers, persons = self.filter_by_column(headers, persons, filter_column, filter_value, filter_type)
        elif action == 'add_row':
            new_person = {h: '' for h in headers}
            new_person['_is_blank'] = True  # 标记为新添加的行
            persons.append(new_person)
            logger.info("新增空白行")
        elif action == 'add_column':
            col_name = kwargs.get('column_name', '')
            if not col_name:
                col_name = f"列{len(headers)+1}"
            headers.append(col_name)
            for person in persons:
                person[col_name] = ''
            logger.info(f"新增空白列 '{col_name}'")
        elif action == 'edit_cell':
            row_index = kwargs.get('row_index', 0)
            col_name = kwargs.get('col_name', '')
            value = kwargs.get('value', '')
            # 找到原始列名
            original_key = None
            for h in headers:
                if h == col_name:
                    original_key = h
                    break
            if original_key and row_index < len(persons):
                # 保留原始键
                old_key = None
                for k in persons[row_index]:
                    if k in col_name or col_name in k:
                        old_key = k
                        break
                if old_key:
                    persons[row_index][old_key] = value
                else:
                    # 使用列名作为键
                    persons[row_index][col_name] = value
                logger.info(f"修改单元格 [{row_index}] [{col_name}] = {value}")
        elif action == 'rename_column':
            old_name = kwargs.get('old_name', '')
            new_name = kwargs.get('new_name', '')
            if not old_name or not new_name:
                return {'status': 'error', 'message': '列名不能为空'}
            headers = [h if h != old_name else new_name for h in headers]
            # 同时更新数据字典
            for person in persons:
                if old_name in person:
                    person[new_name] = person[old_name]
                    del person[old_name]
            logger.info(f"修改列名: {old_name} -> {new_name}")
        else:
            return {'status': 'error', 'message': f'未知操作: {action}'}

        # 保存
        output_data = {
            'total': len(persons),
            'headers': headers,
            'persons': persons
        }
        self.save_data(output_data)

        return {
            'status': 'success',
            'message': f'操作完成',
            'total': len(persons),
            'headers': headers
        }
