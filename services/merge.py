"""
数据合并模块
- 数据合并
- 按姓名去重
- 字段补全
"""
from services.logger import Logger

logger = Logger()


def normalize_name(name):
    """标准化姓名"""
    if name is None:
        return ""
    return " ".join(str(name).strip().split())


class Merge:
    """数据合并器"""

    def merge_data(self, all_persons):
        """
        合并人员列表，按姓名去重
        :param all_persons: 所有人员数据列表（字典列表）
        :return: 合并后的人员数据
        """
        logger.info(f"开始合并 {len(all_persons)} 条记录")

        merged = []
        for person in all_persons:
            name = person.get('姓名', '')
            norm_name = normalize_name(name)
            existing = None

            for m in merged:
                if normalize_name(m.get('姓名', '')) == norm_name:
                    existing = m
                    break

            if existing:
                # 合并字段
                for key, value in person.items():
                    if not value:
                        continue
                    if not existing.get(key):
                        existing[key] = value
            else:
                merged.append(dict(person))

        logger.info(f"合并完成: {len(merged)} 条记录")
        return merged

    def get_stats(self, file_stats, merged_persons):
        """
        获取统计信息
        """
        stats = {
            'total_persons': len(merged_persons),
            'file_count': len(file_stats),
            'files': []
        }

        for s in file_stats:
            stats['files'].append({
                'name': s['name'],
                'cols': s['cols'],
                'rows': s['rows']
            })

        # 交叉统计
        if len(file_stats) > 1:
            common_headers = file_stats[0]['headers']
            for s in file_stats[1:]:
                common_headers &= s['headers']
            stats['common_headers'] = len(common_headers)

        return stats