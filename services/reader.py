"""
Excel 读取模块
- 打开 Excel
- 识别 Header
- 建立 HeaderMap
- 读取数据
- 处理合并单元格
"""
import pandas as pd
import openpyxl
from services.logger import Logger

logger = Logger()

# 表头关键字列表
HEADER_KEYWORDS = [
    "序号", "编号", "姓名", "学员姓名", "性别", "手机", "手机号",
    "手机号码", "联系电话", "电话", "单位", "工作单位", "部门",
    "签到", "签名", "身份证", "证件号",
]


def is_blank_str(value):
    """判断值是否为空"""
    if value is None:
        return True
    return str(value).strip() == ""


def normalize_name(name):
    """标准化姓名"""
    if name is None:
        return ""
    return " ".join(str(name).strip().split())


class Reader:
    """Excel 读取器"""

    def _fill_merged_cells(self, df, file_path):
        """
        用 openpyxl 读取合并单元格信息，将合并区域内的空单元格填充为左上角的值。
        支持纵向和横向合并，处理整个工作表的所有列。
        """
        wb = openpyxl.load_workbook(file_path)
        ws = wb.active

        for merged_range in ws.merged_cells.ranges:
            min_col = merged_range.min_col - 1  # openpyxl 1-based -> pandas 0-based
            min_row = merged_range.min_row - 1
            max_col = merged_range.max_col - 1
            max_row = merged_range.max_row - 1

            # 读取合并区域左上角的值
            top_left_value = df.iloc[min_row, min_col]

            # 如果左上角为空，跳过
            if pd.isna(top_left_value) or is_blank_str(top_left_value):
                continue

            # 将合并区域内所有单元格填充为左上角的值
            for r in range(min_row, max_row + 1):
                for c in range(min_col, max_col + 1):
                    if r < len(df) and c < len(df.columns):
                        df.iloc[r, c] = top_left_value

        wb.close()
        return df

    def read_excel(self, file_path):
        """
        读取 Excel 文件
        :param file_path: 文件路径
        :return: (DataFrame, header_map, persons)
        """
        logger.info(f"读取 Excel 文件: {file_path}")

        df = pd.read_excel(file_path, engine='openpyxl', header=None)
        # 填充合并单元格，使合并区域内的所有行都能继承左上角的值
        df = self._fill_merged_cells(df, file_path)
        header_row_idx = self._find_header_row(df)

        # 获取表头
        header_series = df.iloc[header_row_idx]
        headers = ["".join(str(h).split()) if pd.notna(h) else "" for h in header_series]

        # 构建 HeaderMap
        header_map = {}
        for i, name in enumerate(headers):
            if name:
                header_map[name] = i

        # 读取数据行
        persons = self._read_data_rows(df, header_row_idx, header_map)

        logger.info(f"成功读取: {file_path}, {len(persons)} 行, {len(headers)} 列")
        return df, header_map, persons

    def _find_header_row(self, df):
        """查找表头行"""
        scan_rows = min(20, len(df))
        best_idx = None
        best_count = 0

        for i in range(scan_rows):
            row = df.iloc[i]
            match_count = 0
            for col in range(len(row)):
                val = str(row.iloc[col]).strip() if pd.notna(row.iloc[col]) else ""
                if not val:
                    continue
                if any(kw in val for kw in HEADER_KEYWORDS):
                    match_count += 1
            if match_count > best_count and match_count >= 2:
                best_count = match_count
                best_idx = i
                if match_count >= 3:
                    break

        if best_idx is not None:
            return best_idx

        # 回退逻辑
        for i in range(min(3, len(df))):
            row = df.iloc[i]
            if any('姓名' in str(row.iloc[j]) or '电话' in str(row.iloc[j]) 
                   for j in range(len(row)) if pd.notna(row.iloc[j])):
                return i
        return 1

    def _read_data_rows(self, df, header_row_idx, header_map):
        """读取数据行"""
        data_start = header_row_idx + 1
        while data_start < len(df) and df.iloc[data_start].isna().all():
            data_start += 1

        data_df = df.iloc[data_start:].reset_index(drop=True)
        data_df = data_df.dropna(how='all')

        persons = []
        for _, row in data_df.iterrows():
            data = {}
            for name, col_idx in header_map.items():
                if col_idx < len(row):
                    val = row.iloc[col_idx] if pd.notna(row.iloc[col_idx]) else ""
                    data[name] = "" if is_blank_str(val) else str(val)
                else:
                    data[name] = ""

            # 校验姓名
            if is_blank_str(data.get("姓名", "")):
                continue

            # 校验手机号
            phone_key = None
            for phone_kw in ["手机", "手机号", "手机号码", "联系电话", "电话"]:
                if phone_kw in header_map:
                    phone_key = phone_kw
                    break
            if phone_key:
                phone_val = data.get(phone_key, "")
                if phone_val and (not phone_val.isdigit() or len(str(phone_val).strip()) != 11):
                    logger.warning(f"手机号格式不正确: {phone_val}")
                    continue

            persons.append(data)

        return persons