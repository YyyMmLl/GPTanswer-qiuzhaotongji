# -*- coding: utf-8 -*-
import pandas as pd
from py2neo import Graph
import re
from datetime import datetime


class JobApplicationQA:
    """招聘投递数据问答系统"""

    def __init__(self):
        """初始化连接"""
        try:
            self.graph = Graph("bolt://localhost:7687", auth=("neo4j", "Yml135655"))
            print("成功连接到Neo4j数据库")
        except Exception as e:
            print(f"连接失败: {e}")
            raise

    def parse_question(self, question):
        """解析自然语言问题"""
        question = question.lower().strip()

        # 关键词映射
        patterns = {
            'company_query': r'(.*)投了哪些公司|(.*)投了哪家公司|(.*)投递了哪些',
            'location_query': r'在(.*)投了哪些公司|(.*)有哪些公司|(.*)的投递情况',
            'status_query': r'(.*)状态的公司|(.*)进度|状态是(.*)的公司',
            'time_query': r'(.*)投了哪些|(.*)的投递|(.*)月.*投递',
            'count_query': r'一共投了多少|总共投了|投递总数',
            'stats_query': r'统计|分析|汇总|分布'
        }

        # 提取关键信息
        company_keywords = ['公司', '企业', '单位']
        location_keywords = ['地点', '城市', '位置', '南京', '成都', '北京', '上海', '武汉', '郑州', '西安', '天津',
                             '嘉兴', '常州', '济源']
        status_keywords = ['已投递', '简历筛选中', '测评已做', '邮箱投递', '邮箱已投递']
        time_keywords = ['时间', '日期', '月份', '2024']

        # 识别问题类型
        question_type = None
        parameters = {}

        for q_type, pattern in patterns.items():
            if re.search(pattern, question):
                question_type = q_type
                break

        # 提取具体参数
        if '公司' in question:
            for keyword in company_keywords:
                if keyword in question:
                    # 提取公司名称
                    company_match = re.search(r'[司企位](.*?)(?:的|在|有|投)', question)
                    if company_match:
                        parameters['company'] = company_match.group(1).strip()

        if any(loc in question for loc in location_keywords):
            for location in location_keywords:
                if location in question:
                    parameters['location'] = location
                    break

        if any(status in question for status in status_keywords):
            for status in status_keywords:
                if status in question:
                    parameters['status'] = status
                    break

        # 时间处理
        time_match = re.search(r'(\d+)月', question)
        if time_match:
            parameters['month'] = time_match.group(1)

        return question_type, parameters

    def answer_question(self, question):
        """回答自然语言问题"""
        question_type, params = self.parse_question(question)

        if question_type == 'count_query':
            return self.get_total_count()
        elif question_type == 'company_query':
            return self.get_companies_by_params(params)
        elif question_type == 'location_query':
            return self.get_companies_by_location(params)
        elif question_type == 'status_query':
            return self.get_companies_by_status(params)
        elif question_type == 'time_query':
            return self.get_companies_by_time(params)
        elif question_type == 'stats_query':
            return self.get_statistics()
        else:
            return self.general_query(question)

    def get_total_count(self):
        """获取总投递数量"""
        query = """
        MATCH (c:Company)-[r:位于]->(l:Location)
        RETURN count(r) as total_count
        """
        result = self.graph.run(query).data()
        count = result[0]['total_count'] if result else 0
        return f"您一共投递了 {count} 次简历。"

    def get_companies_by_params(self, params):
        """根据参数查询公司"""
        if 'company' in params:
            # 查询特定公司的投递情况
            query = """
            MATCH (c:Company {name: $company_name})-[:位于]->(l:Location)
            RETURN c.name as company, l.name as location, r.投递时间 as time, r.状态 as status
            ORDER BY r.投递时间
            """
            result = self.graph.run(query, company_name=params['company']).data()

            if result:
                response = f"{params['company']}的投递情况：\n"
                for i, record in enumerate(result, 1):
                    response += f"{i}. 地点: {record['location']}, 时间: {record['time']}, 状态: {record['status']}\n"
                return response
            else:
                return f"没有找到{params['company']}的投递记录。"

        return "请提供更具体的问题。"

    def get_companies_by_location(self, params):
        """根据地点查询公司"""
        if 'location' in params:
            query = """
            MATCH (c:Company)-[r:位于]->(l:Location {name: $location})
            RETURN c.name as company, r.投递时间 as time, r.状态 as status
            ORDER BY r.投递时间
            """
            result = self.graph.run(query, location=params['location']).data()

            if result:
                response = f"在{params['location']}投递的公司：\n"
                for i, record in enumerate(result, 1):
                    response += f"{i}. {record['company']} - 时间: {record['time']}, 状态: {record['status']}\n"
                return response
            else:
                return f"在{params['location']}没有找到投递记录。"

        return "请指定具体的地点。"

    def get_companies_by_status(self, params):
        """根据状态查询公司"""
        if 'status' in params:
            query = """
            MATCH (c:Company)-[r:位于]->(l:Location)
            WHERE r.状态 = $status
            RETURN c.name as company, l.name as location, r.投递时间 as time
            ORDER BY r.投递时间
            """
            result = self.graph.run(query, status=params['status']).data()

            if result:
                response = f"状态为'{params['status']}'的公司：\n"
                for i, record in enumerate(result, 1):
                    response += f"{i}. {record['company']} - 地点: {record['location']}, 时间: {record['time']}\n"
                return response
            else:
                return f"没有找到状态为'{params['status']}'的投递记录。"

        return "请指定具体的状态。"

    def get_companies_by_time(self, params):
        """根据时间查询"""
        if 'month' in params:
            query = """
            MATCH (c:Company)-[r:位于]->(l:Location)
            WHERE r.投递时间 STARTS WITH $month_prefix
            RETURN c.name as company, l.name as location, r.投递时间 as time, r.状态 as status
            ORDER BY r.投递时间
            """
            month_prefix = f"2024-{params['month'].zfill(2)}"
            result = self.graph.run(query, month_prefix=month_prefix).data()

            if result:
                response = f"{params['month']}月的投递情况：\n"
                for i, record in enumerate(result, 1):
                    response += f"{i}. {record['company']} - 地点: {record['location']}, 时间: {record['time']}, 状态: {record['status']}\n"
                return response
            else:
                return f"{params['month']}月没有投递记录。"

        return "请指定具体的时间。"

    def get_statistics(self):
        """获取统计信息"""
        stats = {}

        # 总投递次数
        total_query = "MATCH ()-[r:位于]->() RETURN count(r) as total"
        stats['total'] = self.graph.run(total_query).data()[0]['total']

        # 公司数量
        company_query = "MATCH (c:Company) RETURN count(c) as company_count"
        stats['company_count'] = self.graph.run(company_query).data()[0]['company_count']

        # 地点数量
        location_query = "MATCH (l:Location) RETURN count(l) as location_count"
        stats['location_count'] = self.graph.run(location_query).data()[0]['location_count']

        # 状态分布
        status_query = """
        MATCH ()-[r:位于]->() 
        RETURN r.状态 as status, count(r) as count 
        ORDER BY count DESC
        """
        status_results = self.graph.run(status_query).data()

        response = f"投递统计汇总：\n"
        response += f"• 总投递次数: {stats['total']}\n"
        response += f"• 投递公司数量: {stats['company_count']}\n"
        response += f"• 投递地点数量: {stats['location_count']}\n"
        response += f"• 状态分布:\n"

        for record in status_results:
            response += f"  - {record['status']}: {record['count']}次\n"

        return response

    def general_query(self, question):
        """通用查询方法"""
        # 尝试几种常见的查询模式
        if '热门' in question or '最多' in question:
            return self.get_popular_analysis()
        elif '时间线' in question or '时间顺序' in question:
            return self.get_timeline()
        elif '地点' in question and '分布' in question:
            return self.get_location_distribution()
        else:
            return "我理解您的问题，请尝试更具体的问题，比如：\n" \
                   "• '我一共投了多少家公司？'\n" \
                   "• '在南京投了哪些公司？'\n" \
                   "• '9月份投了哪些公司？'\n" \
                   "• '状态是已投递的公司有哪些？'"

    def get_popular_analysis(self):
        """获取热门分析"""
        # 热门公司
        company_query = """
        MATCH (c:Company)
        RETURN c.name as company, c.application_count as count
        ORDER BY count DESC
        LIMIT 5
        """
        companies = self.graph.run(company_query).data()

        # 热门地点
        location_query = """
        MATCH (l:Location)
        RETURN l.name as location, l.application_count as count
        ORDER BY count DESC
        LIMIT 5
        """
        locations = self.graph.run(location_query).data()

        response = "热门分析：\n"
        response += "投递最多的公司：\n"
        for i, record in enumerate(companies, 1):
            response += f"{i}. {record['company']}: {record['count']}次\n"

        response += "\n投递最多的地点：\n"
        for i, record in enumerate(locations, 1):
            response += f"{i}. {record['location']}: {record['count']}次\n"

        return response

    def get_timeline(self):
        """获取时间线"""
        query = """
        MATCH (c:Company)-[r:位于]->(l:Location)
        RETURN r.投递时间 as date, c.name as company, l.name as location, r.状态 as status
        ORDER BY r.投递时间
        """
        result = self.graph.run(query).data()

        response = "投递时间线：\n"
        current_date = ""
        for record in result:
            if record['date'] != current_date:
                current_date = record['date']
                response += f"\n{current_date}:\n"
            response += f"  • {record['company']} - {record['location']} ({record['status']})\n"

        return response

    def get_location_distribution(self):
        """获取地点分布"""
        query = """
        MATCH (l:Location)
        RETURN l.name as location, l.application_count as count
        ORDER BY count DESC
        """
        result = self.graph.run(query).data()

        response = "地点分布：\n"
        for record in result:
            response += f"• {record['location']}: {record['count']}次投递\n"

        return response


# 交互式问答系统
def interactive_qa():
    """交互式问答系统"""
    qa_system = JobApplicationQA()

    print("=" * 60)
    print("🤖 招聘投递数据问答系统")
    print("=" * 60)
    print("我可以回答以下类型的问题：")
    print("• 统计查询：'一共投了多少家？'")
    print("• 公司查询：'投了哪些公司？'")
    print("• 地点查询：'在南京投了哪些公司？'")
    print("• 时间查询：'9月份投了哪些？'")
    print("• 状态查询：'状态是已投递的有哪些？'")
    print("• 分析查询：'给我一些统计信息'")
    print("输入'退出'或'quit'结束对话")
    print("=" * 60)

    while True:
        try:
            question = input("\n💬 请输入您的问题: ").strip()

            if question.lower() in ['退出', 'quit', 'exit', 'q']:
                print("再见！👋")
                break

            if not question:
                continue

            # 获取答案
            answer = qa_system.answer_question(question)
            print(f"\n🤖 {answer}")

        except KeyboardInterrupt:
            print("\n\n再见！👋")
            break
        except Exception as e:
            print(f"出错了: {e}")


# 批量测试问题
def test_qa_system():
    """测试问答系统"""
    qa = JobApplicationQA()

    test_questions = [
        "我一共投了多少家公司？",
        "在南京投了哪些公司？",
        "9月份投了哪些公司？",
        "状态是已投递的公司有哪些？",
        "给我一些统计信息",
        "投递最多的公司是哪些？",
        "显示投递时间线",
        "地点分布情况",
        "中国联通投了哪些地方？",
        "8月份投了哪些？"
    ]

    print("测试问答系统：")
    for question in test_questions:
        print(f"\n问题: {question}")
        answer = qa.answer_question(question)
        print(f"回答: {answer}")
        print("-" * 50)


if __name__ == "__main__":
    # 选择运行模式
    print("请选择运行模式：")
    print("1. 交互式问答")
    print("2. 测试模式")

    choice = input("请输入选择 (1 或 2): ").strip()

    if choice == "1":
        interactive_qa()
    else:
        test_qa_system()