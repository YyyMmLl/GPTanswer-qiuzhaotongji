# backend.py - 后端API服务
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import urllib.parse
import time
import sys
import os

# 添加当前目录到Python路径，以便导入您的问答脚本
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# 导入您的问答系统（假设您的脚本名为 qa_system.py）
try:
    from GPTanswer import FixedKnowledgeGraphQA

    print("✅ 成功导入问答系统")
except ImportError as e:
    print(f"❌ 导入问答系统失败: {e}")


    # 创建一个模拟类用于测试
    class FixedKnowledgeGraphQA:
        def ask_question(self, question):
            return f"这是模拟回答：您的问题是 '{question}'。请确保正确导入您的问答系统。"


class QABackendHandler(BaseHTTPRequestHandler):
    """问答系统后端处理器"""

    def __init__(self, *args, **kwargs):
        self.qa_system = FixedKnowledgeGraphQA()
        super().__init__(*args, **kwargs)

    def _set_cors_headers(self):
        """设置CORS头"""
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def do_OPTIONS(self):
        """处理预检请求"""
        self.send_response(200)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self):
        """处理GET请求"""
        try:
            if self.path == '/':
                # 返回前端页面
                self._serve_html_file('index.html')
            elif self.path == '/api/health':
                # 健康检查
                self._send_json_response({
                    "status": "healthy",
                    "message": "服务运行正常",
                    "timestamp": time.time()
                })
            else:
                # 尝试返回静态文件
                file_path = self.path[1:]  # 去掉开头的/
                if os.path.exists(file_path) and os.path.isfile(file_path):
                    self._serve_static_file(file_path)
                else:
                    self._send_error(404, "页面不存在")

        except Exception as e:
            self._send_error(500, f"服务器错误: {str(e)}")

    def do_POST(self):
        """处理POST请求"""
        try:
            if self.path == '/api/ask':
                self._handle_ask_request()
            else:
                self._send_error(404, "API不存在")
        except Exception as e:
            self._send_error(500, f"处理请求出错: {str(e)}")

    def _handle_ask_request(self):
        """处理问答请求"""
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)

        try:
            data = json.loads(post_data.decode('utf-8'))
            question = data.get('question', '').strip()

            if not question:
                self._send_json_response({
                    "success": False,
                    "error": "问题不能为空"
                })
                return

            # 记录处理开始时间
            start_time = time.time()

            # 调用问答系统
            answer = self.qa_system.ask_question(question)

            processing_time = round(time.time() - start_time, 2)

            # 返回成功响应
            self._send_json_response({
                "success": True,
                "answer": answer,
                "processing_time": processing_time,
                "question": question
            })

        except json.JSONDecodeError:
            self._send_json_response({
                "success": False,
                "error": "无效的JSON数据"
            })
        except Exception as e:
            self._send_json_response({
                "success": False,
                "error": f"处理问题失败: {str(e)}"
            })

    def _serve_html_file(self, filename):
        """返回HTML文件"""
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                content = f.read()

            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(content.encode('utf-8'))

        except FileNotFoundError:
            # 如果文件不存在，返回一个简单的前端页面
            self._serve_fallback_html()

    def _serve_static_file(self, file_path):
        """返回静态文件"""
        content_type = {
            '.html': 'text/html',
            '.css': 'text/css',
            '.js': 'application/javascript',
            '.png': 'image/png',
            '.jpg': 'image/jpeg',
            '.ico': 'image/x-icon'
        }

        ext = os.path.splitext(file_path)[1].lower()
        mime_type = content_type.get(ext, 'application/octet-stream')

        with open(file_path, 'rb') as f:
            content = f.read()

        self.send_response(200)
        self.send_header('Content-type', mime_type)
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _serve_fallback_html(self):
        """返回备用HTML页面"""
        html_content = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>问答系统</title>
            <meta charset="UTF-8">
            <style>
                body { font-family: Arial; margin: 40px; }
                .container { max-width: 600px; margin: 0 auto; }
                input, button { padding: 10px; margin: 5px; }
                #response { margin-top: 20px; padding: 15px; background: #f5f5f5; }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>🤖 问答系统</h1>
                <input type="text" id="question" placeholder="输入您的问题..." style="width: 300px;">
                <button onclick="askQuestion()">提问</button>
                <div id="response"></div>
            </div>
            <script>
                async function askQuestion() {
                    const question = document.getElementById('question').value;
                    if (!question) return;

                    try {
                        const response = await fetch('/api/ask', {
                            method: 'POST',
                            headers: {'Content-Type': 'application/json'},
                            body: JSON.stringify({question: question})
                        });
                        const data = await response.json();

                        if (data.success) {
                            document.getElementById('response').innerHTML = 
                                '<strong>回答:</strong> ' + data.answer;
                        } else {
                            document.getElementById('response').innerHTML = 
                                '<strong>错误:</strong> ' + data.error;
                        }
                    } catch (error) {
                        document.getElementById('response').innerHTML = 
                            '<strong>网络错误:</strong> ' + error.message;
                    }
                }
            </script>
        </body>
        </html>
        """

        self.send_response(200)
        self.send_header('Content-type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(html_content.encode('utf-8'))

    def _send_json_response(self, data):
        """发送JSON响应"""
        response_data = json.dumps(data, ensure_ascii=False)

        self.send_response(200)
        self.send_header('Content-type', 'application/json; charset=utf-8')
        self._set_cors_headers()
        self.end_headers()
        self.wfile.write(response_data.encode('utf-8'))

    def _send_error(self, code, message):
        """发送错误响应"""
        self.send_response(code)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(message.encode('utf-8'))

    def log_message(self, format, *args):
        """自定义日志格式"""
        print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {format % args}")


def start_server(host='localhost', port=8000):
    """启动服务器"""
    server = HTTPServer((host, port), QABackendHandler)

    print("=" * 50)
    print("🚀 问答系统后端服务已启动!")
    print(f"📍 前端地址: http://{host}:{port}")
    print(f"🔧 API地址: http://{host}:{port}/api/ask")
    print("⏹️  按 Ctrl+C 停止服务")
    print("=" * 50)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 服务已停止")
    finally:
        server.shutdown()


if __name__ == '__main__':
    start_server()