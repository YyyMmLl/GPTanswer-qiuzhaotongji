# -*- coding: utf-8 -*-
import pandas as pd
from py2neo import Graph, Node, Relationship, NodeMatcher
from datetime import datetime
import os


class JobApplicationFromExcel:
    """直接从Excel文件读取数据并构建网络"""

    def __init__(self, excel_file_path):
        """建立连接并指定Excel文件路径"""
        self.excel_file_path = excel_file_path

        try:
            self.graph = Graph("bolt://localhost:7687", auth=("neo4j", "Yml135655"))
            self.matcher = NodeMatcher(self.graph)
            print("成功连接到Neo4j数据库")

            # 清空现有数据
            self.graph.delete_all()
            print("已清空数据库")

        except Exception as e:
            print(f"连接失败: {e}")
            raise

    def read_excel_file(self):
        """直接读取Excel文件"""
        try:
            # 检查文件是否存在
            if not os.path.exists(self.excel_file_path):
                print(f"错误：文件 {self.excel_file_path} 不存在")
                return None

            # 读取Excel文件
            df = pd.read_excel(self.excel_file_path)
            print(f"成功读取Excel文件: {self.excel_file_path}")
            print(f"数据形状: {df.shape}")

            # 显示列名
            print("Excel列名:", df.columns.tolist())

            # 显示前几行数据
            print("\n数据预览:")
            print(df.head())

            return df

        except Exception as e:
            print(f"读取Excel文件失败: {e}")
            return None

    def auto_detect_columns(self, df):
        """自动检测列名映射"""
        column_mapping = {}

        # 常见的列名映射
        common_mappings = {
            '序号': ['序号', '编号', 'ID', 'id'],
            '公司': ['公司', '公司名称', '企业', '单位'],
            '公司属性': ['公司属性', '公司性质', '企业属性', '单位性质'],
            '地点': ['地点', '位置', '城市', '工作地点'],
            '投递时间': ['投递时间', '时间', '日期', '投递日期'],
            '当前状态': ['当前状态', '状态', '进度', '投递状态']
        }

        actual_columns = df.columns.tolist()
        print(f"检测到的列名: {actual_columns}")

        for standard_name, possible_names in common_mappings.items():
            for possible_name in possible_names:
                if possible_name in actual_columns:
                    column_mapping[standard_name] = possible_name
                    break

        # 如果自动检测失败，使用前5列作为默认映射
        if len(column_mapping) < 4 and len(actual_columns) >= 5:
            column_mapping = {
                '序号': actual_columns[0],
                '公司': actual_columns[1],
                '公司属性': actual_columns[2],
                '地点': actual_columns[3],
                '投递时间': actual_columns[4],
                '当前状态': actual_columns[5]
            }

        print(f"列名映射: {column_mapping}")
        return column_mapping

    def parse_locations(self, location_str):
        """解析地点字符串"""
        if pd.isna(location_str) or not location_str:
            return []

        location_str = str(location_str)
        locations = []

        for separator in ['、', ',', '，', '/', ';', '；']:
            if separator in location_str:
                locations = [loc.strip() for loc in location_str.split(separator) if loc.strip()]
                break

        if not locations:
            locations = [location_str.strip()]

        return [loc for loc in locations if loc]

    def format_date(self, date_str):
        """格式化日期"""
        if pd.isna(date_str) or not date_str:
            return ""

        try:
            # 处理不同的日期格式
            if isinstance(date_str, datetime):
                return date_str.strftime('%Y-%m-%d')
            elif isinstance(date_str, str):
                # 处理 "2024.08.08" 格式
                if '.' in date_str:
                    date_str = date_str.replace('.', '-')
                    date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                    return date_obj.strftime('%Y-%m-%d')
                # 处理其他格式
                else:
                    # 尝试解析常见日期格式
                    for fmt in ['%Y-%m-%d', '%Y/%m/%d', '%Y年%m月%d日']:
                        try:
                            date_obj = datetime.strptime(date_str, fmt)
                            return date_obj.strftime('%Y-%m-%d')
                        except:
                            continue
                    return str(date_str)
            else:
                return str(date_str)
        except Exception as e:
            print(f"日期格式化失败 '{date_str}': {e}")
            return str(date_str)

    def build_network_from_data(self, df, column_mapping):
        """根据DataFrame构建网络"""
        applications_created = 0

        for index, row in df.iterrows():
            try:
                # 使用映射的列名获取数据
                序号 = row[column_mapping['序号']] if '序号' in column_mapping else index + 1
                公司 = row[column_mapping['公司']] if '公司' in column_mapping else ""
                公司属性 = row[column_mapping['公司属性']] if '公司属性' in column_mapping else ""
                地点 = row[column_mapping['地点']] if '地点' in column_mapping else ""
                投递时间 = row[column_mapping['投递时间']] if '投递时间' in column_mapping else ""
                当前状态 = row[column_mapping['当前状态']] if '当前状态' in column_mapping else "未知状态"

                # 跳过空数据
                if pd.isna(公司) or not 公司 or 公司 == "公司":
                    continue

                公司 = str(公司).strip()
                公司属性 = str(公司属性).strip() if not pd.isna(公司属性) else "未知属性"
                投递时间格式化 = self.format_date(投递时间)
                状态 = str(当前状态).strip() if not pd.isna(当前状态) else "未知状态"

                print(f"处理: {公司} - {公司属性} - {地点} - {投递时间格式化}")

                # 1. 创建公司节点
                company_query = """
                MERGE (c:Company {name: $company_name})
                SET c.application_count = coalesce(c.application_count, 0) + 1
                """
                self.graph.run(company_query, company_name=公司)

                # 2. 处理公司属性节点
                if 公司属性 and 公司属性 != "未知属性":
                    attribute_query = """
                    MERGE (a:Attribute {name: $attribute_name})
                    SET a.count = coalesce(a.count, 0) + 1
                    """
                    self.graph.run(attribute_query, attribute_name=公司属性)

                    # 创建公司-属于->公司属性关系
                    attribute_relation_query = """
                    MATCH (c:Company {name: $company_name})
                    MATCH (a:Attribute {name: $attribute_name})
                    MERGE (c)-[r:属于]->(a)
                    """
                    self.graph.run(attribute_relation_query,
                                   company_name=公司,
                                   attribute_name=公司属性)

                # 3. 处理地点
                locations = self.parse_locations(地点)
                for location in locations:
                    # 创建地点节点
                    location_query = """
                    MERGE (l:Location {name: $location_name})
                    SET l.application_count = coalesce(l.application_count, 0) + 1
                    """
                    self.graph.run(location_query, location_name=location)

                    # 创建公司-位于->地点关系
                    location_relation_query = """
                    MATCH (c:Company {name: $company_name})
                    MATCH (l:Location {name: $location_name})
                    MERGE (c)-[r:位于]->(l)
                    SET r.投递时间 = $apply_date,
                        r.状态 = $status,
                        r.序号 = $application_id
                    """
                    self.graph.run(location_relation_query,
                                   company_name=公司,
                                   location_name=location,
                                   apply_date=投递时间格式化,
                                   status=状态,
                                   application_id=str(序号))

                # 4. 创建时间节点（可选）
                if 投递时间格式化:
                    time_query = """
                    MERGE (t:Time {date: $apply_date})
                    SET t.application_count = coalesce(t.application_count, 0) + 1
                    """
                    self.graph.run(time_query, apply_date=投递时间格式化)

                applications_created += 1

            except Exception as e:
                print(f"❌ 处理第{index + 1}行出错: {e}")
                continue

        return applications_created

    def analyze_results(self):
        """分析结果"""
        print("\n" + "=" * 60)
        print("📊 数据分析结果")
        print("=" * 60)

        try:
            # 修正基本统计查询 - 确保所有UNION子查询有相同的列名
            basic_stats = """
            MATCH (c:Company) RETURN count(c) as 数量, '公司' as 类型
            UNION ALL
            MATCH (a:Attribute) RETURN count(a) as 数量, '公司属性' as 类型
            UNION ALL
            MATCH (l:Location) RETURN count(l) as 数量, '地点' as 类型
            UNION ALL  
            MATCH ()-[r:位于]->() RETURN count(r) as 数量, '位置关系' as 类型
            """
            result = self.graph.run(basic_stats).data()
            print(f"\n📊 基本统计:")
            for record in result:
                print(f"  • {record['类型']}: {record['数量']}")

        except Exception as e:
            print(f"基本统计失败: {e}")

        try:
            # 热门公司
            popular_companies = """
            MATCH (c:Company)
            RETURN c.name as 名称, c.application_count as 数量
            ORDER BY 数量 DESC
            LIMIT 10
            """
            result = self.graph.run(popular_companies).data()
            print(f"\n🏆 热门公司:")
            for i, record in enumerate(result, 1):
                print(f"  {i}. {record['名称']}: {record['数量']}次")

        except Exception as e:
            print(f"热门公司分析失败: {e}")

        try:
            # 公司属性分布
            attribute_distribution = """
            MATCH (a:Attribute)
            RETURN a.name as 属性, a.count as 数量
            ORDER BY 数量 DESC
            """
            result = self.graph.run(attribute_distribution).data()
            print(f"\n🏢 公司属性分布:")
            for i, record in enumerate(result, 1):
                print(f"  {i}. {record['属性']}: {record['数量']}家公司")

        except Exception as e:
            print(f"公司属性分析失败: {e}")

        try:
            # 热门地点
            popular_locations = """
            MATCH (l:Location)
            RETURN l.name as 地点, l.application_count as 数量
            ORDER BY 数量 DESC
            LIMIT 10
            """
            result = self.graph.run(popular_locations).data()
            print(f"\n📍 热门地点:")
            for i, record in enumerate(result, 1):
                print(f"  {i}. {record['地点']}: {record['数量']}次")

        except Exception as e:
            print(f"热门地点分析失败: {e}")

    def export_cypher_queries(self):
        """导出有用的Cypher查询"""
        print("\n" + "=" * 60)
        print("🔍 实用查询示例")
        print("=" * 60)

        queries = {
            "查看所有公司": "MATCH (c:Company) RETURN c.name as 公司名称 ORDER BY c.name",
            "查看所有公司属性": "MATCH (a:Attribute) RETURN a.name as 属性名称 ORDER BY a.name",
            "查看所有地点": "MATCH (l:Location) RETURN l.name as 地点名称 ORDER BY l.name",
            "查看公司及其属性": """
            MATCH (c:Company)-[:属于]->(a:Attribute) 
            RETURN c.name as 公司, a.name as 公司属性
            ORDER BY a.name, c.name
            """,
            "查看公司地点关系": """
            MATCH (c:Company)-[r:位于]->(l:Location) 
            RETURN c.name as 公司, l.name as 地点, r.投递时间 as 时间, r.状态 as 状态
            ORDER BY r.投递时间
            """,
            "按属性查看公司分布": """
            MATCH (a:Attribute)<-[:属于]-(c:Company)
            RETURN a.name as 公司属性, count(c) as 公司数量, collect(c.name) as 公司列表
            ORDER BY 公司数量 DESC
            """,
            "查看地点投递统计": """
            MATCH (l:Location)<-[:位于]-(c:Company)
            RETURN l.name as 地点, count(c) as 投递次数, collect(DISTINCT c.name) as 公司列表
            ORDER BY 投递次数 DESC
            """
        }

        for name, query in queries.items():
            print(f"\n{name}:")
            print(f"  {query}")

    def show_sample_data(self):
        """显示样本数据关系"""
        print("\n" + "=" * 60)
        print("📋 样本数据展示")
        print("=" * 60)

        try:
            # 显示前5个公司的完整关系
            sample_query = """
            MATCH (c:Company)-[:属于]->(a:Attribute)
            MATCH (c)-[r:位于]->(l:Location)
            RETURN c.name as 公司, a.name as 属性, l.name as 地点, r.投递时间 as 时间, r.状态 as 状态
            ORDER BY r.投递时间
            LIMIT 10
            """
            result = self.graph.run(sample_query).data()

            print("样本关系数据:")
            for i, record in enumerate(result, 1):
                print(
                    f"  {i}. {record['公司']} ({record['属性']}) -> {record['地点']} | {record['时间']} | {record['状态']}")

        except Exception as e:
            print(f"样本数据展示失败: {e}")


def main():
    """主函数"""

    # 指定Excel文件路径 - 请修改为您的实际文件路径
    excel_file = "test.xlsx"  # 或者使用完整路径如 "C:/path/to/your/test.xlsx"

    # 如果文件不在当前目录，可以取消下面的注释并指定完整路径
    # excel_file = "E:/你的路径/test.xlsx"

    try:
        print(f"开始处理Excel文件: {excel_file}")

        # 创建网络分析器
        network = JobApplicationFromExcel(excel_file)

        # 读取Excel文件
        df = network.read_excel_file()
        if df is None:
            print("无法读取Excel文件，程序退出")
            return

        # 自动检测列名映射
        column_mapping = network.auto_detect_columns(df)

        # 构建网络
        count = network.build_network_from_data(df, column_mapping)
        print(f"\n✅ 成功处理 {count} 条投递记录")

        # 分析结果
        network.analyze_results()

        # 显示样本数据
        network.show_sample_data()

        # 导出查询示例
        network.export_cypher_queries()

        print("\n" + "=" * 60)
        print("🎉 数据处理完成！")
        print("=" * 60)
        print(f"\n📁 文件: {excel_file}")
        print("✅ 数据已成功导入Neo4j数据库")

    except Exception as e:
        print(f"❌ 程序执行失败: {e}")
        print("\n💡 可能的解决方案:")
        print("1. 检查Excel文件路径是否正确")
        print("2. 确保Neo4j数据库正在运行")
        print("3. 检查数据库连接信息")
        print("4. 确认Excel文件格式正确")


if __name__ == "__main__":
    main()