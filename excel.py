"""
Excel 导入 + 数据合并 + JSON 存储（动态版）
根据表头自动识别字段，动态生成 Person 数据类，按姓名去重合并
"""
import os
import json
import pandas as pd
import openpyxl
from pathlib import Path
from typing import Dict, List

DATA_DIR = Path(__file__).parent / "data"


def is_blank_str(value):
    """判断值是否为空字符串或纯空白字符串"""
    if value is None:
        return True
    return str(value).strip() == ""


def is_valid_phone(phone):
    """校验手机号（11位数字）"""
    if phone is None or is_blank_str(phone):
        return True
    return str(phone).strip().isdigit() and len(str(phone).strip()) == 11


# 表头关键字列表（支持包含匹配，后续可扩展）
HEADER_KEYWORDS = [
    "序号", "编号", "姓名", "学员姓名", "性别", "手机", "手机号",
    "手机号码", "联系电话", "电话", "单位", "工作单位", "部门",
    "签到", "签名", "身份证", "证件号",
]


def normalize_name(name):
    """标准化姓名：去除首尾空白，统一空格"""
    if name is None:
        return ""
    return " ".join(str(name).strip().split())


class Person:
    """
    动态 Person 类，根据表头自动决定包含哪些字段
    所有字段都动态存储，不再硬编码字段名
    """
    def __init__(self, data: Dict[str, str]):
        """
        data: 字典，key 为表头列名，value 为对应值
        所有字段都动态存储
        """
        for key, value in data.items():
            setattr(self, key, value if not is_blank_str(value) else "")

    def to_dict(self):
        """转换为字典，保留所有字段"""
        return {k: v for k, v in self.__dict__.items() if not k.startswith('_')}


    def merge(self, other):
        """
        合并另一个 Person 的数据
        遍历其他对象的所有字段，非空白值覆盖当前空白值
        """
        for key, value in other.to_dict().items():
            current = getattr(self, key, None)
            if is_blank_str(current):
                setattr(self, key, value)


def find_header_row(df):
    """
    扫描前 20 行（不足 20 行则全扫），统计每一行匹配多少个表头关键字，
    返回匹配数最多的行索引（如果找到）。若没找到则回退到旧逻辑。
    返回: (header_row_idx, matched_headers_dict) 或 (fallback_idx, {})
    """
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
            # 包含匹配：关键字出现在单元格中即可
            if any(kw in val for kw in HEADER_KEYWORDS):
                match_count += 1
        # 如果一行命中至少 2 个关键字，基本可以确定为表头行
        if match_count > best_count and match_count >= 2:
            best_count = match_count
            best_idx = i
            # 一旦命中 >=3 个，可以提前结束
            if match_count >= 3:
                break

    if best_idx is not None:
        # 回退到旧逻辑：如果没找到（无命中 >=2），用原来的简单规则
        for i in range(min(3, len(df))):
            row = df.iloc[i]
            if any('姓名' in str(row.iloc[j]) or '电话' in str(row.iloc[j]) for j in range(len(row)) if pd.notna(row.iloc[j])):
                return i, {}
        return 1, {}
    # 没有找到，回退
    for i in range(min(3, len(df))):
        row = df.iloc[i]
        if any('姓名' in str(row.iloc[j]) or '电话' in str(row.iloc[j]) for j in range(len(row)) if pd.notna(row.iloc[j])):
            return i, {}
    return 1, {}


def _fill_merged_cells(df, excel_file):
    """
    用 openpyxl 读取合并单元格信息，将合并区域内的空单元格填充为左上角的值。
    支持纵向和横向合并，处理整个工作表的所有列。
    """
    wb = openpyxl.load_workbook(excel_file)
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


def import_excel_file(excel_file):
    """导入单个 Excel 文件，返回表头和人员列表（使用 HeaderMap）"""
    df = pd.read_excel(excel_file, engine='openpyxl', header=None)
    # 填充合并单元格，使合并区域内的所有行都能继承左上角的值
    df = _fill_merged_cells(df, excel_file)
    header_row_idx, _ = find_header_row(df)

    # 获取表头行全部列（含空列，保持对齐）
    header_series = df.iloc[header_row_idx]
    headers = ["".join(str(h).split()) if pd.notna(h) else "" for h in header_series]

    # 构建 HeaderMap: 表头关键字 -> 列索引
    header_map = {}
    for i, name in enumerate(headers):
        if name:
            header_map[name] = i

    # 数据行从 Header 下一行开始
    data_start = header_row_idx + 1
    # 如果下一行就是空行，则向下找第一非空行作为数据起点
    while data_start < len(df) and df.iloc[data_start].isna().all():
        data_start += 1

    data_df = df.iloc[data_start:].reset_index(drop=True)
    data_df = data_df.dropna(how='all')

    persons = []
    for _, row in data_df.iterrows():
        data = {}
        # 根据 header_map 取值，而不是固定索引
        for name, col_idx in header_map.items():
            if col_idx < len(row):
                val = row.iloc[col_idx] if pd.notna(row.iloc[col_idx]) else ""
                if is_blank_str(val):
                    data[name] = ""
                else:
                    data[name] = str(val)
            else:
                data[name] = ""

        # 校验：姓名不能为空
        name_val = data.get("姓名", "")
        if is_blank_str(name_val):
            continue  # 跳过无姓名的数据行

        # 校验：手机号（如果存在）需要符合 11 位数字格式
        phone_key = None
        for phone_kw in ["手机", "手机号", "手机号码", "联系电话", "电话"]:
            if phone_kw in header_map:
                phone_key = phone_kw
                break
        if phone_key:
            phone_val = data.get(phone_key, "")
            if not is_valid_phone(phone_val):
                print(f"警告: 手机号格式不正确 ({phone_val})，已跳过此数据行")
                continue

        persons.append(Person(data))

    return headers, persons


def merge_persons(persons):
    """合并人员列表，按标准化姓名去重"""
    merged = []
    for person in persons:
        name = person.to_dict().get('姓名', '')
        norm_name = normalize_name(name)
        existing = None
        for m in merged:
            norm_existing = normalize_name(m.to_dict().get('姓名', ''))
            if norm_name == norm_existing:
                existing = m
                break
        if existing:
            for key, value in person.to_dict().items():
                current = getattr(existing, key, None)
                if is_blank_str(current):
                    setattr(existing, key, value)
        else:
            merged.append(person)
    return merged


# 主流程
excel_files = list(DATA_DIR.glob("*.xlsx"))
if not excel_files:
    print("未找到 Excel 文件")
    exit(1)

print(f"找到 {len(excel_files)} 个 Excel 文件:")
for f in excel_files:
    print(f"  - {f.name}")

# 合并所有文件
all_persons = []
file_stats = []  # 记录每个文件的列数、行数、表头集合、姓名集合
for excel_file in excel_files:
    print(f"\n处理文件: {excel_file.name}")
    headers, persons = import_excel_file(excel_file)
    col_count = len([h for h in headers if h])
    row_count = len(persons)
    header_set = set(h for h in headers if h)
    name_set = {normalize_name(p.to_dict().get("姓名", "")) for p in persons}
    file_stats.append({
        "name": excel_file.name,
        "cols": col_count,
        "rows": row_count,
        "headers": header_set,
        "names": name_set,
    })
    print(f"  表头: {headers}")
    print(f"  数据行数: {row_count}")
    all_persons.extend(persons)

# 合并去重
final_persons = merge_persons(all_persons)

# ---- 交叉统计 ----
print(f"\n{'='*50}")
print("📊 合并统计报告")
print(f"{'='*50}")

# 每个文件的列数和行数
for s in file_stats:
    print(f"  文件: {s['name']} → {s['cols']} 列 × {s['rows']} 行")

# 交叉列数（所有文件都有的列）
if file_stats:
    common_headers = file_stats[0]["headers"]
    for s in file_stats[1:]:
        common_headers &= s["headers"]
    all_headers = set()
    for s in file_stats:
        all_headers |= s["headers"]
    print(f"\n  交叉列数: {len(common_headers)} 列 → 合并之后 {len(all_headers)} 列")

# 交叉行数（所有文件都出现的人数）
if len(file_stats) > 1:
    common_names = file_stats[0]["names"]
    for s in file_stats[1:]:
        common_names &= s["names"]
    print(f"  交叉行数: {len(common_names)} 行 → 合并之后 {len(final_persons)} 行")
else:
    print(f"  合并之后 {len(final_persons)} 行")

print(f"{'='*50}")

# 保存 JSON
output = {
    "total": len(final_persons),
    "headers": list(final_persons[0].to_dict().keys()) if final_persons else [],
    "persons": [p.to_dict() for p in final_persons]
}
output_path = DATA_DIR / "merged_output.json"
with open(output_path, 'w', encoding='utf-8') as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

print(f"\n已保存到: {output_path}")
print("\n人员列表:")
for p in final_persons:
    d = p.to_dict()
    # 动态打印所有非姓名字段
    fields = [k for k in d if k != '姓名' and d.get(k, '')]
    print(f"  {d['姓名']} | {fields}")
