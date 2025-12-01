# -*- coding: utf-8 -*-
import pandas as pd
from py2neo import Graph
import re
from datetime import datetime
import jieba
import jieba.posseg as pseg
import synonyms
from collections import defaultdict
import numpy as np


class EnhancedJobApplicationQA:
    """增强版招聘投递数据问答系统（结合NLP库）"""

    def __init__(self):
        """初始化连接和NLP组件"""
        try:
            self.graph = Graph("bolt://localhost:7687", auth=("neo4j", "Yml135655"))
            print("成功连接到Neo4j数据库")
        except Exception as e:
            print(f"连接失败: {e}")
            raise

        # 初始化NLP组件
        self._init_nlp_resources()

    def _init_nlp_resources(self):
        """初始化NLP资源"""
        # 自定义词典 - 添加领域特定词汇
        self._add_custom_words()

        # 同义词映射
        self.synonym_map = {
            '公司': ['公司', '企业', '单位', '厂商', '雇主'],
            '地点': ['地点', '地方', '位置', '城市', '地区', '位置'],
            '状态': ['状态', '进度', '情况', '阶段'],
            '投递': ['投递', '投了', '申请', '提交', '投放'],
            '查询': ['查询', '查看', '了解', '找找', '看看'],
            '统计': ['统计', '汇总', '分析', '总结', '分布']
        }

        # 意图模式
        self.intent_patterns = {
            'count_intent': ['多少', '几次', '总数', '一共', '总共'],
            'company_intent': ['公司', '企业', '哪些公司', '什么公司'],
            'location_intent': ['地点', '城市', '地方', '位置', '在哪里'],
            'status_intent': ['状态', '进度', '情况', '阶段', '进行到'],
            'time_intent': ['时间', '日期', '月份', '什么时候', '何时'],
            'stats_intent': ['统计', '分析', '汇总', '分布', '情况'],
            'timeline_intent': ['时间线', '时间顺序', '时间轴', '先后顺序']
        }

        # 实体类型映射
        self.entity_types = {
            'company': ['公司', '企业', '单位'],
            'location': ['北京', '上海', '南京', '成都', '武汉', '郑州', '西安', '天津', '嘉兴', '常州', '济源'],
            'status': ['已投递', '简历筛选中', '测评已做', '邮箱投递', '邮箱已投递'],
            'month': ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月']
        }

    def _add_custom_words(self):
        """添加自定义词典"""
        custom_words = [
            '简历筛选中', '测评已做', '邮箱投递', '已投递', '投递时间',
            '中国联通', '中兴通讯', '华为技术', '简历筛选', '状态查询'
        ]
        for word in custom_words:
            jieba.add_word(word, freq=1000, tag='n')

    def text_preprocess(self, text):
        """文本预处理"""
        # 统一小写，去除特殊字符
        text = text.lower().strip()
        text = re.sub(r'[^\w\u4e00-\u9fff]', ' ', text)
        return text

    def synonym_expansion(self, words):
        """同义词扩展"""
        expanded_words = set(words)

        for word in words:
            if word in self.synonym_map:
                expanded_words.update(self.synonym_map[word])
            else:
                # 使用synonyms库获取相似词
                try:
                    similar_words = synonyms.nearby(word)[0][:3]
                    expanded_words.update(similar_words)
                except:
                    pass
        return list(expanded_words)

    def word_segmentation(self, text):
        """中文分词和词性标注"""
        words = pseg.cut(text)
        result = []
        for word, flag in words:
            result.append({'word': word, 'pos': flag, 'length': len(word)})
        return result

    def intent_recognition(self, words):
        """意图识别"""
        intent_scores = defaultdict(int)

        for word_info in words:
            word = word_info['word']
            # 检查每个意图的关键词
            for intent_type, keywords in self.intent_patterns.items():
                if word in keywords:
                    intent_scores[intent_type] += 2  # 主要关键词高分
                elif any(kw in word for kw in keywords):
                    intent_scores[intent_type] += 1  # 包含关键词低分

        # 同义词扩展后再次匹配
        all_words = [w['word'] for w in words]
        expanded_words = self.synonym_expansion(all_words)

        for word in expanded_words:
            for intent_type, keywords in self.intent_patterns.items():
                if word in keywords:
                    intent_scores[intent_type] += 1

        # 返回得分最高的意图
        if intent_scores:
            main_intent = max(intent_scores.items(), key=lambda x: x[1])
            return main_intent[0] if main_intent[1] > 0 else 'general_intent'
        return 'general_intent'

    def entity_extraction(self, words):
        """实体提取"""
        entities = {
            'company': [],
            'location': [],
            'status': [],
            'time': [],
            'month': []
        }

        text = ''.join([w['word'] for w in words])

        # 提取公司名称（长名词优先）
        for word_info in words:
            word = word_info['word']
            if len(word) >= 2 and word_info['pos'] in ['n', 'nr', 'ns', 'nt', 'nz']:
                # 检查是否是已知公司
                if self._is_company_name(word):
                    entities['company'].append(word)

        # 提取地点
        for location in self.entity_types['location']:
            if location in text:
                entities['location'].append(location)

        # 提取状态
        for status in self.entity_types['status']:
            if status in text:
                entities['status'].append(status)

        # 提取月份
        month_match = re.search(r'(\d+)月', text)
        if month_match:
            entities['month'].append(month_match.group(1))

        # 提取时间相关词汇
        time_words = ['今天', '最近', '上周', '上月', '今年', '本月']
        for time_word in time_words:
            if time_word in text:
                entities['time'].append(time_word)

        return entities

    def _is_company_name(self, word):
        """判断是否是公司名称（简化版）"""
        company_indicators = ['公司', '科技', '技术', '通信', '集团', '有限', '股份']
        return any(indicator in word for indicator in company_indicators) or len(word) >= 3

    def semantic_similarity(self, text1, text2):
        """计算文本语义相似度（简化版）"""
        try:
            # 使用synonyms库计算相似度
            return synonyms.compare(text1, text2)
        except:
            # 回退到编辑距离
            return self._edit_distance_similarity(text1, text2)

    def _edit_distance_similarity(self, s1, s2):
        """计算编辑距离相似度"""
        if not s1 or not s2:
            return 0.0

        # 简化的编辑距离计算
        if len(s1) < len(s2):
            s1, s2 = s2, s1

        distances = range(len(s1) + 1)
        for i2, c2 in enumerate(s2):
            distances_ = [i2 + 1]
            for i1, c1 in enumerate(s1):
                if c1 == c2:
                    distances_.append(distances[i1])
                else:
                    distances_.append(1 + min((distances[i1], distances[i1 + 1], distances_[-1])))
            distances = distances_

        edit_dist = distances[-1]
        max_len = max(len(s1), len(s2))
        return 1 - edit_dist / max_len if max_len > 0 else 0

    def parse_question(self, question):
        """增强版问题解析"""
        # 文本预处理
        cleaned_text = self.text_preprocess(question)

        # 分词和词性标注
        words = self.word_segmentation(cleaned_text)

        # 意图识别
        intent = self.intent_recognition(words)

        # 实体提取
        entities = self.entity_extraction(words)

        # 构建查询参数
        parameters = self._build_query_parameters(intent, entities, words)

        return intent, parameters

    def _build_query_parameters(self, intent, entities, words):
        """构建查询参数"""
        parameters = {}

        # 根据意图和实体构建参数
        if entities['company']:
            parameters['company'] = entities['company'][0]

        if entities['location']:
            parameters['location'] = entities['location'][0]

        if entities['status']:
            parameters['status'] = entities['status'][0]

        if entities['month']:
            parameters['month'] = entities['month'][0]

        # 特殊处理：如果包含"最多"、"热门"等词
        word_list = [w['word'] for w in words]
        if any(word in word_list for word in ['最多', '热门', '最多次', '排名']):
            parameters['sort'] = 'desc'
        elif any(word in word_list for word in ['最少', '最近', '最新']):
            parameters['sort'] = 'asc'

        return parameters

    def answer_question(self, question):
        """回答自然语言问题"""
        try:
            # 使用NLP解析问题
            intent, params = self.parse_question(question)

            print(f"识别意图: {intent}")
            print(f"提取参数: {params}")

            # 根据意图路由到不同的处理方法
            intent_handlers = {
                'count_intent': self.get_total_count,
                'company_intent': self.get_companies_by_params,
                'location_intent': self.get_companies_by_location,
                'status_intent': self.get_companies_by_status,
                'time_intent': self.get_companies_by_time,
                'stats_intent': self.get_statistics,
                'timeline_intent': self.get_timeline,
                'general_intent': self.general_query
            }

            handler = intent_handlers.get(intent, self.general_query)
            return handler(params) if params else handler()

        except Exception as e:
            return f"处理问题时出现错误: {e}"

    # 以下方法保持原有功能，但可以进一步优化
    def get_total_count(self, params=None):
        """获取总投递数量"""
        query = """
        MATCH (c:Company)-[r:位于]->(l:Location)
        RETURN count(r) as total_count
        """
        result = self.graph.run(query).data()
        count = result[0]['total_count'] if result else 0
        return f"您一共投递了 {count} 次简历。"

    def get_companies_by_params(self, params=None):
        """根据参数查询公司"""
        params = params or {}

        if 'company' in params:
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

        # 如果没有特定公司，返回所有公司
        return self.get_all_companies()

    def get_all_companies(self):
        """获取所有公司"""
        query = """
        MATCH (c:Company)-[r:位于]->(l:Location)
        RETURN c.name as company, l.name as location, r.投递时间 as time, r.状态 as status
        ORDER BY r.投递时间
        """
        result = self.graph.run(query).data()

        if result:
            response = "所有投递情况：\n"
            companies = set()
            for record in result:
                companies.add(record['company'])

            response += f"共投递了 {len(companies)} 家公司: {', '.join(sorted(companies))}"
            return response
        else:
            return "没有找到投递记录。"

    def get_companies_by_location(self, params=None):
        """根据地点查询公司"""
        params = params or {}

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

    def get_companies_by_status(self, params=None):
        """根据状态查询公司"""
        params = params or {}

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

    def get_companies_by_time(self, params=None):
        """根据时间查询"""
        params = params or {}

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

    def get_statistics(self, params=None):
        """获取统计信息"""
        stats = {}

        # 总投递次数
        total_query = "MATCH ()-[r:位于]->() RETURN count(r) as total"
        stats['total'] = self.graph.run(total_query).data()[0]['total']

        # 公司数量
        company_query = "MATCH (c:Company) RETURN count(c) as company_count"
        stats['company_count'] = self.graph.run(company_query).data()[0]['company_count']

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
        response += f"• 状态分布:\n"

        for record in status_results:
            response += f"  - {record['status']}: {record['count']}次\n"

        return response

    def get_timeline(self, params=None):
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

    def general_query(self, params=None):
        """通用查询方法"""
        return "我理解您的问题，请尝试更具体的问题，比如：\n" \
               "• '我一共投了多少家公司？'\n" \
               "• '在南京投了哪些公司？'\n" \
               "• '9月份投了哪些公司？'\n" \
               "• '状态是已投递的公司有哪些？'"


# 测试改进后的系统
def test_enhanced_qa():
    """测试增强版问答系统"""
    qa = EnhancedJobApplicationQA()

    test_questions = [
        "我一共投了多少份简历？",
        "在南京申请了哪些企业？",
        "九月份提交了哪些工作申请？",
        "现在进度是简历筛选中的有哪些单位？",
        "给我一些统计数据",
        "哪些公司投得最多？",
        "显示一下申请时间顺序",
        "北京地区的分布情况",
        "中国联通的投递记录",
        "八月份的工作申请"
    ]

    print("测试增强版问答系统：")
    for question in test_questions:
        print(f"\n问题: {question}")
        answer = qa.answer_question(question)
        print(f"回答: {answer}")
        print("-" * 50)


if __name__ == "__main__":
    # 安装依赖：pip install jieba synonyms numpy
    test_enhanced_qa()