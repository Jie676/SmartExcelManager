"""
Excel 业务服务
- 接收上传文件
- 调用 Reader 读取
- 调用 Merge 合并
- 返回结果
"""
import os
import json
import re
from pathlib import Path
from services.reader import Reader
from services.merge import Merge
from services.logger import Logger
from config import Config

logger = Logger()


class ExcelService:
    """Excel 业务服务"""

    def __init__(self):
        self.reader = Reader()
        self.merge = Merge()
        self.data_dir = Path(__file__).parent.parent / 'data'

    def sanitize_value(self, value):
        """Remove invalid XML characters before writing to Excel."""
        if value is None:
            return ""
        if isinstance(value, str):
            invalid_xml_chars = re.compile(r'[\x00-\x08\x0B\x0C\x0E-\x1F\uFFFE\uFFFF]')
            return invalid_xml_chars.sub('', value)
        return value

    def resolve_paper_size(self, paper_size, sheet):
        if not paper_size:
            return sheet.PAPERSIZE_A4
        size = str(paper_size).upper()
        if size == 'A3':
            return sheet.PAPERSIZE_A3
        if size == 'A4':
            return sheet.PAPERSIZE_A4
        if size == 'A5':
            return sheet.PAPERSIZE_A5
        return sheet.PAPERSIZE_A4

    def resolve_margin_mm(self, margin_name):
        presets = {
            'narrow': 10,
            'default': 18,
            'wide': 25,
        }
        try:
            return float(presets.get(str(margin_name), presets['default']))
        except (TypeError, ValueError):
            return float(presets['default'])

    def mm_to_inches(self, value):
        return round(float(value) / 25.4, 4)

    def px_to_points(self, value):
        return max(round(float(value) * 0.75, 2), 1)

    def px_to_excel_width(self, value):
        width = max(float(value), 0) / 7.0
        return round(width if width > 0 else 1.0, 2)

    def process(self, file_path, process_type='merge'):
        """
        处理 Excel 文件（累积合并模式）
        每次处理都读取已有的合并数据，与新数据合并，保证多文件处理时数据不丢失
        :param file_path: 文件路径
        :param process_type: 处理类型 (merge)
        :return: 处理结果
        """
        logger.info(f"开始处理文件: {file_path}, 类型: {process_type}")

        try:
            # 读取当前文件
            df, header_map, persons = self.reader.read_excel(file_path)

            if process_type == 'merge':
                # 读取已合并的数据（如果有）
                merged_path = self.data_dir / 'merged_output.json'
                existing_persons = []
                existing_headers = []
                if merged_path.exists():
                    try:
                        with open(merged_path, 'r', encoding='utf-8') as f:
                            existing_data = json.load(f)
                        existing_persons = existing_data.get('persons', [])
                        existing_headers = existing_data.get('headers', [])
                        logger.info(f"加载已有数据: {len(existing_persons)} 人")
                    except Exception as e:
                        logger.warning(f"加载已有数据失败: {e}")

                # 合并所有数据（已有数据 + 新数据）
                all_persons = existing_persons + persons
                merged_persons = self.merge.merge_data(all_persons)

                # 保存 JSON
                output = {
                    'total': len(merged_persons),
                    'headers': list(merged_persons[0].keys()) if merged_persons else [],
                    'persons': merged_persons
                }
                output_path = self.data_dir / 'merged_output.json'
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(output, f, ensure_ascii=False, indent=2)

                # 同时生成 Excel 签到表
                excel_path = self.export_excel_from_data(merged_persons, list(merged_persons[0].keys()) if merged_persons else [])

                logger.info(f"合并完成，已保存到: {output_path}, 共 {len(merged_persons)} 人")

                return {
                    'status': 'success',
                    'total': len(merged_persons),
                    'output_path': str(output_path),
                    'excel_path': str(excel_path),
                    'person_count': len(merged_persons),
                    'new_count': len(persons),
                    'existing_count': len(existing_persons)
                }

            else:
                # 未知类型
                return {
                    'status': 'error',
                    'message': f'未知的处理类型: {process_type}'
                }

        except Exception as e:
            logger.error(f"处理失败: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }

    def export(self, output_name=None):
        """
        导出文件（导出合并后的签到表）
        :param output_name: 输出文件名
        :return: 导出结果
        """
        try:
            merged_path = self.data_dir / 'merged_output.json'
            if not merged_path.exists():
                return {
                    'status': 'error',
                    'message': '没有找到合并后的数据文件，请先处理 Excel'
                }

            # 读取合并数据，生成 Excel
            with open(merged_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            headers = data.get('headers', [])
            persons = data.get('persons', [])
            if not persons:
                return {
                    'status': 'error',
                    'message': '没有可导出的数据'
                }

            output_path = self.export_excel_from_data(persons, headers)
            return {
                'status': 'success',
                'output_path': str(output_path),
                'filename': os.path.basename(str(output_path)) if output_path else None
            }

        except Exception as e:
            logger.error(f"导出失败: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }

    def export_excel_from_data(self, merged_persons, headers):
        """
        从合并后的数据生成 Excel 签到表
        :param merged_persons: 合并后的人员列表（Person 对象或字典）
        :param headers: 表头列表
        :return: Excel 文件路径
        """
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Border, PatternFill, Font, Side
        from openpyxl.utils import get_column_letter
        from openpyxl.worksheet.page import PageMargins

        wb = Workbook()
        ws = wb.active
        ws.title = '签到表'

        # 表头样式
        header_font = Font(bold=True)
        header_fill = PatternFill(start_color="DCE6F1", end_color="DCE6F1", fill_type="solid")
        thin_border = Border(
            left=Side(style='thin'), right=Side(style='thin'),
            top=Side(style='thin'), bottom=Side(style='thin')
        )
        header_align = Alignment(horizontal='center', vertical='center', wrap_text=True)
        cell_align = Alignment(horizontal='center', vertical='center', wrap_text=True)

        # 设置打印属性：A3 横版，宽度自适应
        ws.page_setup.orientation = 'landscape'
        ws.page_setup.paperSize = self.resolve_paper_size('A3', ws)
        ws.page_setup.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.print_options.gridLines = True
        ws.print_options.gridLinesSet = True
        ws.page_setup.margin_top = 1.0
        ws.page_setup.margin_bottom = 1.0
        ws.page_setup.margin_left = 0.7
        ws.page_setup.margin_right = 0.7
        ws.sheet_view.showGridLines = True

        # 写入表头
        for i, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=i, value=self.sanitize_value(header))
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            cell.border = thin_border

        # 写入数据行
        for row_idx, person in enumerate(merged_persons, 2):
            if hasattr(person, 'to_dict'):
                person_data = person.to_dict()
            elif isinstance(person, dict):
                person_data = person
            else:
                person_data = person if isinstance(person, dict) else {}
            
            for i, header in enumerate(headers, 1):
                cell = ws.cell(row=row_idx, column=i, value=self.sanitize_value(person_data.get(header, '')))
                cell.alignment = cell_align
                cell.border = thin_border

        # 自动调整列宽，使用可配置公式：base + 字符数量 * multiplier
        base = Config.EXCEL_COL_WIDTH_BASE
        multiplier = Config.EXCEL_COL_WIDTH_MULTIPLIER
        min_width = Config.EXCEL_COL_WIDTH_MIN
        max_width = Config.EXCEL_COL_WIDTH_MAX
        for col in ws.columns:
            longest_text = ''
            column_letter = get_column_letter(col[0].column)
            for cell in col:
                try:
                    text = str(cell.value or '')
                    if len(text) > len(longest_text):
                        longest_text = text
                except Exception:
                    continue
            width_px = base + len(longest_text) * multiplier
            width_px = max(min_width, min(width_px, max_width))
            ws.column_dimensions[column_letter].width = self.px_to_excel_width(width_px)

        # 保存文件
        output_dir = self.data_dir.parent / 'outputs'
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / '全部数据.xlsx'
        wb.save(str(output_path))

        return output_path

    def export_print_ready(self, layout, output_name=None):
        """
        导出打印就绪的 Excel 文件
        :param layout: 打印设计器布局参数
        :param output_name: 输出文件名
        :return: 导出结果
        """
        try:
            if not isinstance(layout, dict):
                return {
                    'status': 'error',
                    'message': '缺少打印布局参数'
                }

            headers = layout.get('selectedHeaders') or layout.get('sourceHeaders') or []
            rows = layout.get('selectedRows') or []
            if not headers:
                return {
                    'status': 'error',
                    'message': '没有可导出的字段'
                }
            if not rows:
                return {
                    'status': 'error',
                    'message': '没有可导出的数据'
                }

            from openpyxl import Workbook
            from openpyxl.styles import Alignment, Border, PatternFill, Font, Side
            from openpyxl.utils import get_column_letter
            from openpyxl.worksheet.page import PageMargins
            from openpyxl.worksheet.pagebreak import Break

            paper_size = str(layout.get('paperSize') or 'A4').upper()
            orientation = layout.get('orientation') or 'landscape'
            margin_mm = float(layout.get('marginMm') or 18)
            scale_mode = layout.get('scaleMode') or 'fit-width'
            scale_percent = int(round(float(layout.get('scalePercent') or 100)))
            text_align = layout.get('textAlign') or 'center'
            column_configs = layout.get('columnConfigs') or []
            page_breaks = layout.get('pageBreaks') or []
            row_height_px = float(layout.get('rowHeight') or 30)
            header_height_px = float(layout.get('tableHeaderHeight') or 36)
            font_family = str(layout.get('fontFamily') or 'Microsoft YaHei')
            font_size = float(layout.get('fontSize') or 12)

            column_width_map = {}
            for column in column_configs:
                if not isinstance(column, dict):
                    continue
                header = column.get('header')
                width = column.get('width')
                if header is None or width is None:
                    continue
                column_width_map[str(header)] = float(width)

            def px_to_points(value):
                return max(round(float(value) * 0.75, 2), 1)

            def px_to_excel_width(value):
                return round(max(float(value), 0) / 7.0, 2)

            def mm_to_inches(value):
                return round(float(value) / 25.4, 4)

            def resolve_text_align(value):
                mapping = {
                    'left': 'left',
                    'center': 'center',
                    'right': 'right',
                }
                return mapping.get(str(value), 'center')

            def resolve_paper_size(value):
                return {
                    'A3': wb.active.PAPERSIZE_A3,
                    'A4': wb.active.PAPERSIZE_A4,
                }.get(value, wb.active.PAPERSIZE_A4)

            wb = Workbook()
            ws = wb.active
            ws.title = '打印布局'
            # 根据打印设计器配置决定是否在 Excel 中显示网格线（showGridLines 可为 True/False）
            show_grid = bool(layout.get('showGridLines', True))
            ws.sheet_view.showGridLines = show_grid
            # Print gridlines: set print options to include gridlines when printing
            ws.print_options.gridLines = bool(show_grid)
            ws.print_options.gridLinesSet = bool(show_grid)

            header_font = Font(name=font_family, bold=True, size=font_size)
            body_font = Font(name=font_family, size=font_size)
            header_fill = PatternFill(start_color='DCE6F1', end_color='DCE6F1', fill_type='solid')
            thin_border = Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )
            header_alignment = Alignment(horizontal=resolve_text_align(text_align), vertical='center', wrap_text=False, shrink_to_fit=True)
            body_alignment = Alignment(horizontal=resolve_text_align(text_align), vertical='center', wrap_text=False, shrink_to_fit=True)

            ws.page_setup.orientation = orientation if orientation in {'portrait', 'landscape'} else 'landscape'
            ws.page_setup.paperSize = resolve_paper_size(paper_size)
            ws.page_margins = PageMargins(
                top=mm_to_inches(margin_mm),
                bottom=mm_to_inches(margin_mm),
                left=mm_to_inches(margin_mm),
                right=mm_to_inches(margin_mm),
                header=mm_to_inches(max(margin_mm / 2, 3)),
                footer=mm_to_inches(max(margin_mm / 2, 3)),
            )
            ws.page_setup.horizontalCentered = True
            ws.page_setup.verticalCentered = True

            if scale_mode == 'fit-width':
                ws.page_setup.fitToWidth = 1
                ws.page_setup.fitToHeight = 0
            else:
                ws.page_setup.scale = max(10, min(scale_percent, 400))

            header_row = 1
            data_start_row = 2
            # 是否每页都显示表头（Print Titles）
            show_header_each_page = bool(layout.get('showTableHeaderOnEachPage', True))
            if show_header_each_page:
                ws.print_title_rows = '1:1'
            else:
                ws.print_title_rows = None

            for column_index, header in enumerate(headers, 1):
                cell = ws.cell(row=header_row, column=column_index, value=self.sanitize_value(header))
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment
                cell.border = thin_border

                width_px = column_width_map.get(str(header))
                if width_px is None:
                    longest = ''
                    for r in rows:
                        try:
                            value = r.get(header, '') if isinstance(r, dict) else getattr(r, header, '')
                            text = str(value or '')
                            if len(text) > len(longest):
                                longest = text
                        except Exception:
                            continue
                    width_px = Config.EXCEL_COL_WIDTH_BASE + len(longest) * Config.EXCEL_COL_WIDTH_MULTIPLIER
                    width_px = max(Config.EXCEL_COL_WIDTH_MIN, min(width_px, Config.EXCEL_COL_WIDTH_MAX))
                ws.column_dimensions[get_column_letter(column_index)].width = px_to_excel_width(width_px)

            data_row_height_pt = px_to_points(row_height_px)
            header_row_height_pt = px_to_points(header_height_px)
            ws.row_dimensions[header_row].height = header_row_height_pt

            for row_index, row in enumerate(rows, data_start_row):
                row_data = row.to_dict() if hasattr(row, 'to_dict') else row if isinstance(row, dict) else {}
                ws.row_dimensions[row_index].height = data_row_height_pt

                for column_index, header in enumerate(headers, 1):
                    cell = ws.cell(row=row_index, column=column_index, value=self.sanitize_value(row_data.get(header, '')))
                    cell.font = body_font
                    cell.alignment = body_alignment
                    cell.border = thin_border

            if rows:
                ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"
                ws.print_area = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"

            for break_row in page_breaks:
                try:
                    break_value = int(break_row)
                except (TypeError, ValueError):
                    continue
                if break_value <= 0 or break_value >= len(rows):
                    continue
                ws.row_breaks.append(Break(id=break_value + 1))

            output_dir = self.data_dir.parent / 'outputs'
            output_dir.mkdir(parents=True, exist_ok=True)
            filename = str(output_name or '打印布局.xlsx').strip() or '打印布局.xlsx'
            if not filename.lower().endswith('.xlsx'):
                filename += '.xlsx'
            output_path = output_dir / Path(filename).name
            wb.save(str(output_path))

            return {
                'status': 'success',
                'output_path': str(output_path),
                'filename': output_path.name,
            }
        except Exception as e:
            logger.error(f"打印布局导出失败: {e}")
            return {
                'status': 'error',
                'message': str(e)
            }

    def get_stats(self):
        """获取统计数据（包含完整数据）"""
        merged_path = self.data_dir / 'merged_output.json'
        if not merged_path.exists():
            return {'status': 'no_data', 'message': '没有数据'}

        try:
            with open(merged_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            return {
                'status': 'success',
                'total': 0,
                'headers': [],
                'persons': [],
                'person_count': 0,
                'data_corrupted': True,
                'error': f'数据文件损坏，请重新上传文件: {str(e)}'
            }

        return {
            'status': 'success',
            'total': data.get('total', 0),
            'headers': data.get('headers', []),
            'persons': data.get('persons', []),
            'person_count': len(data.get('persons', []))
        }

    def clear_all_data(self):
        """
        删除所有导入的 Excel 文件和合并数据
        :return: 删除结果
        """
        import glob

        merged_path = self.data_dir / 'merged_output.json'
        uploads_dir = Path(self.data_dir.parent).parent / 'uploads'
        deleted_files = []

        # 删除合并数据 JSON
        if merged_path.exists():
            merged_path.unlink()
            deleted_files.append(str(merged_path))
            logger.info(f"已删除合并数据文件: {merged_path}")

        # 删除上传文件夹中的所有 Excel 文件
        if uploads_dir.exists():
            excel_files = glob.glob(str(uploads_dir / '*.xlsx')) + glob.glob(str(uploads_dir / '*.xls'))
            for f in excel_files:
                Path(f).unlink()
                deleted_files.append(f)
                logger.info(f"已删除上传文件: {f}")

        return {
            'status': 'success',
            'message': f'已清除 {len(deleted_files)} 个数据文件',
            'deleted_files': deleted_files
        }

    def get_merged_data(self):
        """
        获取当前合并后的数据（供打印页使用）
        :return: dict, {'headers': [], 'rows': [], 'total_rows': int}
        """
        merged_path = self.data_dir / 'merged_output.json'
        if not merged_path.exists():
            return {'headers': [], 'rows': [], 'total_rows': 0}
        try:
            # 尝试 UTF-8 读取，失败则自动用 GBK 编码读取（兼容 GBK 编码的合并文件）
            with open(merged_path, 'r', encoding='utf-8', errors='ignore') as f:
                data = json.load(f)
            return {
                'headers': data.get('headers', []),
                'rows': data.get('persons', []),
                'total_rows': len(data.get('persons', []))
            }
        except Exception:
            pass
        try:
            with open(merged_path, 'r', encoding='gbk', errors='ignore') as f:
                data = json.load(f)
            return {
                'headers': data.get('headers', []),
                'rows': data.get('persons', []),
                'total_rows': len(data.get('persons', []))
            }
        except Exception as e:
            return {'headers': [], 'rows': [], 'total_rows': 0, 'error': str(e)}