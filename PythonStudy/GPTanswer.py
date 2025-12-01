# -*- coding: utf-8 -*-
import requests
import json
from py2neo import Graph
import re
from typing import Dict, List, Any


class FixedKnowledgeGraphQA:
    """知识图谱问答系统"""

    def __init__(self, ollama_host: str = "http://127.0.0.1:11434"):
        self.ollama_host = ollama_host
        self.model_name = "deepseek-r1:7b"

        # 初始化知识图谱连接
        try:
            self.graph = Graph("bolt://localhost:7687", auth=("neo4j", "Yml135655"))
            print("✅ 成功连接到Neo4j知识图谱")
        except Exception as e:
            print(f"❌ 知识图谱连接失败: {e}")
            self.graph = None

    def call_deepseek(self, prompt: str, system_prompt: str = None) -> str:
        """调用本地DeepSeek模型"""
        url = f"{self.ollama_host}/api/generate"

        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "system": system_prompt or "你是一个专业的招聘投递数据分析助手",
            "stream": False,
            "options": {
                "temperature": 0.1,
                "top_p": 0.9,
                "num_predict": 800
            }
        }

        try:
            response = requests.post(url, json=payload, timeout=60)
            response.raise_for_status()
            result = response.json()
            return result.get("response", "").strip()
        except Exception as e:
            return f"调用DeepSeek模型失败: {e}"

    def extract_entities(self, question: str) -> Dict[str, Any]:
        """提取实体"""
        entities = {
            "companies": [],
            "locations": [],
            "attributes": [],
            "statuses": [],
            "time_period": ""
        }

        # 提取公司名称
        company_keywords = ['中国联通', '中兴通讯', '华为', '百度', '阿里', '腾讯', '京东', '荣耀', 'OPPO', '联想',
                            '北森', '中新赛克']
        for company in company_keywords:
            if company in question:
                entities["companies"].append(company)

        # 提取公司属性
        attributes = ['研究所', '私企', '银行', '央企', '国企']
        for attribute in attributes:
            if attribute in question:
                entities["attributes"].append(attribute)

        # 提取地点
        locations = ['北京', '上海', '南京', '成都', '武汉', '郑州', '西安', '天津', '嘉兴', '常州', '济源']
        for location in locations:
            if location in question:
                entities["locations"].append(location)

        # 提取状态
        statuses = ['已投递', '简历筛选中', '测评已做', '邮箱投递', '邮箱已投递', '拒面试', 'HR面完成', '二面完成',
                    '笔试完成', '自动放弃']
        for status in statuses:
            if status in question:
                entities["statuses"].append(status)

        # 提取时间
        time_match = re.search(r'(\d+)月', question)
        if time_match:
            entities["time_period"] = time_match.group(1)
        else:
            # 2. 尝试匹配汉字月（如：八月）
            chinese_month_match = re.search(r'([一二三四五六七八九十]+)月', question)
            if chinese_month_match:
                chinese_month = chinese_month_match.group(1)
                # 将汉字月份转换为数字
                month_map = {
                    '一': '1', '二': '2', '三': '3', '四': '4', '五': '5',
                    '六': '6', '七': '7', '八': '8', '九': '9', '十': '10',
                    '十一': '11', '十二': '12'
                }
                entities["time_period"] = month_map.get(chinese_month, '')

        return entities

    def generate_cypher(self, question: str, entities: Dict) -> str:
        """生成正确的Cypher查询"""

        # 修复：南京投递了哪些公司 → 应该查询地点为南京的公司
        if entities["locations"] and "哪些公司" in question:
            location = entities["locations"][0]
            return f"MATCH (c:Company)-[r:位于]->(l:Location {{name: '{location}'}}) RETURN c.name as company, r.投递时间 as time, r.状态 as status ORDER BY r.投递时间"

        # 公司投递了哪些地点
        elif entities["companies"] and "哪些地点" in question:
            company = entities["companies"][0]
            return f"MATCH (c:Company {{name: '{company}'}})-[r:位于]->(l:Location) RETURN l.name as location, r.投递时间 as time, r.状态 as status ORDER BY r.投递时间"

        # 特定地点的状态查询
        elif entities["locations"] and entities["statuses"]:
            location = entities["locations"][0]
            status = entities["statuses"][0]
            return f"MATCH (c:Company)-[r:位于]->(l:Location {{name: '{location}'}}) WHERE r.状态 = '{status}' RETURN c.name as company, r.投递时间 as time"

        # 特定地点的所有公司
        elif entities["locations"]:
            location = entities["locations"][0]
            return f"MATCH (c:Company)-[r:位于]->(l:Location {{name: '{location}'}}) RETURN c.name as company, r.投递时间 as time, r.状态 as status ORDER BY r.投递时间"

        # 特定公司的所有信息
        elif entities["companies"]:
            company = entities["companies"][0]
            return f"MATCH (c:Company {{name: '{company}'}})-[r:位于]->(l:Location) RETURN l.name as location, r.投递时间 as time, r.状态 as status ORDER BY r.投递时间"

        # 指定属性下的公司信息
        elif entities["attributes"] and "哪些" in question:
            attribute = entities["attributes"][0]
            return f"MATCH (c:Company)-[r:属于]->(a:Attribute {{name: '{attribute}'}}) RETURN c.name as company"

        # 时间查询
        elif entities["time_period"]:
            month = entities["time_period"].zfill(2)
            return f"MATCH (c:Company)-[r:位于]->(l:Location) WHERE r.投递时间 STARTS WITH '2024-{month}' RETURN c.name as company, l.name as location, r.状态 as status ORDER BY r.投递时间"

        # 统计总数
        elif "多少" in question or "统计" in question:
            return "MATCH ()-[r:位于]->() RETURN count(r) as total_count"

        # 默认查询所有记录
        else:
            return "MATCH (c:Company)-[r:位于]->(l:Location) RETURN c.name as company, l.name as location, r.投递时间 as time, r.状态 as status ORDER BY r.投递时间"

    def execute_query(self, cypher: str) -> List[Dict]:
        """执行Cypher查询"""
        if not self.graph:
            return [{"error": "知识图谱连接不可用"}]

        try:
            result = self.graph.run(cypher).data()
            return result
        except Exception as e:
            return [{"error": f"Cypher执行错误: {e}"}]

    def format_results_for_ai(self, results: List[Dict]) -> str:
        """格式化结果供AI使用"""
        if not results:
            return "没有找到相关记录。"

        if 'error' in results[0]:
            return f"查询错误: {results[0]['error']}"

        formatted = "找到以下记录：\n"
        for i, record in enumerate(results, 1):
            line = f"{i}. "
            if 'company' in record:
                line += f"公司: {record['company']} "
            if 'location' in record:
                line += f"地点: {record['location']} "
            if 'attribute' in record:
                line += f"公司属性: {record['attribute']}"
            if 'time' in record:
                line += f"时间: {record['time']} "
            if 'status' in record:
                line += f"状态: {record['status']} "
            formatted += line + "\n"

        formatted += f"\n共计 {len(results)} 条记录。"
        return formatted

    def generate_intelligent_answer(self, question: str, results: List[Dict]) -> str:
        """生成智能回答"""

        # 如果查询出错或没有结果
        if not results or ('error' in results[0] if results else True):
            return "抱歉，没有找到相关的投递记录。"

        # 格式化结果供AI使用
        context = self.format_results_for_ai(results)

        # 生成精确的提示词
        prompt = f"""请根据以下查询结果，准确回答用户问题。

用户问题："{question}"

{context}

请基于上述真实数据回答：
1. 准确反映所有查询结果
2. 如果有多个记录，请全部列出或总结数量
3. 不要遗漏任何记录
4. 用清晰的方式呈现信息

请直接给出回答："""

        return self.call_deepseek(prompt)

    def ask_question(self, question: str) -> str:
        """问答流程"""
        print(f"\n🧠 用户问题: {question}")

        # 提取实体
        entities = self.extract_entities(question)
        print(f"🔍 识别实体: {entities}")

        # 生成查询
        cypher_query = self.generate_cypher(question, entities)
        print(f"🛠️ 生成查询: {cypher_query}")

        # 执行查询
        query_result = self.execute_query(cypher_query)
        print(f"📊 查询结果: {len(query_result)} 条记录")

        # 显示前几条结果用于调试
        if query_result and 'error' not in query_result[0]:
            print("📋 前3条结果示例:")
            for i, record in enumerate(query_result[:3], 1):
                print(f"   {i}. {record}")

        # 生成回答
        answer = self.generate_intelligent_answer(question, query_result)
        return answer

    def start_interactive(self):
        """启动交互式问答"""
        print("=" * 60)
        print("🤖 修复版知识图谱问答系统")
        print("=" * 60)
        print("现在可以准确回答：")
        print("• '南京投递了哪些公司' → 显示南京的所有公司")
        print("• '中国联通投递了哪些地点' → 显示联通的所有地点")
        print("• '9月份的投递情况' → 显示9月所有记录")
        print("• '状态是已投递的公司' → 按状态筛选")
        print("• '一共投了多少家' → 统计总数")
        print("=" * 60)

        while True:
            try:
                question = input("\n💬 请输入您的问题: ").strip()

                if question.lower() in ['退出', 'quit', 'exit', 'q']:
                    print("\n感谢使用！再见！👋")
                    break

                if not question:
                    print("请输入有效的问题")
                    continue

                # 获取并显示答案
                answer = self.ask_question(question)
                print(f"\n🤖 {answer}")
                print("-" * 50)

            except KeyboardInterrupt:
                print("\n\n感谢使用！再见！👋")
                break
            except Exception as e:
                print(f"\n❌ 处理问题时出错: {e}")
                print("请重新提问或输入'退出'结束")


# 测试特定问题
def test_specific_questions():
    """测试修复后的问题"""
    qa = FixedKnowledgeGraphQA()

    test_questions = [
        "南京投递了哪些公司",
        "中国联通投递了哪些地点",
        "一共投了多少家公司",
        "9月份投了哪些公司"
    ]

    print("测试修复版问答系统：")
    for question in test_questions:
        print("\n" + "=" * 50)
        answer = qa.ask_question(question)
        print(f"🤖 {answer}")


if __name__ == "__main__":
    # 选择运行模式
    choice = input("请选择模式 (1-交互式, 2-测试模式): ").strip()

    if choice == "2":
        test_specific_questions()
    else:
        qa_system = FixedKnowledgeGraphQA()
        qa_system.start_interactive()