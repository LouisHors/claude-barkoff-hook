#!/usr/bin/env python3
"""
Claude Code Command Notifier Hook

当 Claude Code 执行命令时，发送 macOS 本地通知和 Bark 推送到 iOS。
"""
import json
import sys
import subprocess
import urllib.request
import urllib.parse
import os
from datetime import datetime
from pathlib import Path


def load_env_file(env_file: Path) -> dict:
    """加载 .env 文件到环境变量"""
    if not env_file.exists():
        return {}

    env_vars = {}
    with open(env_file, 'r') as f:
        for line in f:
            line = line.strip()
            # 跳过注释和空行
            if not line or line.startswith('#'):
                continue
            # 解析 KEY=VALUE 格式
            if '=' in line:
                key, value = line.split('=', 1)
                env_vars[key.strip()] = value.strip()
                # 如果环境变量尚未设置，则设置它
                if key.strip() not in os.environ:
                    os.environ[key.strip()] = value.strip()

    return env_vars


# 加载项目根目录的 .env 文件
project_root = Path(__file__).parent.parent
load_env_file(project_root / '.env')

# 加载 .claude 目录的 .env 文件（优先级更高）
claude_dir = Path(__file__).parent.parent
load_env_file(claude_dir / '.env')

# Bark 推送配置 - 从环境变量读取，默认使用示例值
# 环境变量: BARK_PUSH_TOKEN
# 格式: https://api.day.app/YOUR_TOKEN/
BARK_TOKEN = os.getenv('BARK_PUSH_TOKEN', 'YOUR_BARK_TOKEN_HERE')
BARK_URL = f"https://api.day.app/{BARK_TOKEN}/"


def log_debug(message: str, data: dict = None) -> None:
    """记录调试日志到文件"""
    log_file = Path.home() / '.claude' / 'command-notifier-hook.log'
    with open(log_file, 'a') as f:
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        f.write(f"\n[{timestamp}] {message}")
        if data:
            f.write(f"\n{json.dumps(data, indent=2, ensure_ascii=False)}")


def send_macos_notification(title: str, message: str) -> bool:
    """使用 osascript 发送 macOS 本地通知"""
    try:
        # 转义消息中的特殊字符
        title_escaped = title.replace('"', '\\"').replace("'", "\\'")
        message_escaped = message.replace('"', '\\"').replace("'", "\\'")
        script = f'display notification "{message_escaped}" with title "{title_escaped}"'
        result = subprocess.run(['osascript', '-e', script], check=False,
                              capture_output=True, text=True)
        if result.returncode != 0:
            log_debug(f"macOS 通知发送失败: {result.stderr}")
            return False
        else:
            log_debug(f"macOS 通知发送成功: {title} - {message[:50]}...")
            return True
    except Exception as e:
        log_debug(f"macOS 通知异常: {e}")
        return False


def send_bark_notification(title: str, message: str) -> bool:
    """发送 Bark 推送到 iOS 设备（使用 POST + JSON 方式）"""
    try:
        # 构造 JSON 请求体
        payload = {
            "title": title,
            "body": message,
            "sound": "bell",
            "group": "claude-code"
        }

        # 将字典编码为 JSON 字节
        payload_json = json.dumps(payload, ensure_ascii=False).encode('utf-8')

        # 构造 Bark API URL（去掉末尾的斜杠）
        bark_api_url = BARK_URL.rstrip('/')

        # 创建 POST 请求
        req = urllib.request.Request(
            bark_api_url,
            data=payload_json,
            method='POST'
        )

        # 设置请求头
        req.add_header('Content-Type', 'application/json; charset=utf-8')
        req.add_header('User-Agent', 'Claude-Code-Hook/1.0')

        # 发送 HTTP POST 请求（设置 5 秒超时）
        with urllib.request.urlopen(req, timeout=5) as response:
            response_body = response.read().decode('utf-8')
            if response.status == 200:
                log_debug(f"Bark 推送发送成功: {title} - {message[:50]}...")
                return True
            else:
                log_debug(f"Bark 推送失败，状态码: {response.status}, 响应: {response_body}")
                return False
    except urllib.error.URLError as e:
        log_debug(f"Bark 推送网络错误: {e}")
        return False
    except Exception as e:
        log_debug(f"Bark 推送异常: {e}")
        return False


def send_notification(title: str, message: str) -> None:
    """同时发送 macOS 通知和 Bark 推送"""
    # 先发送 macOS 通知（本地，快速）
    send_macos_notification(title, message)

    # 再发送 Bark 推送（网络，可能较慢）
    send_bark_notification(title, message)


def main():
    try:
        # 从 stdin 读取 JSON 输入
        input_data = json.load(sys.stdin)

        hook_event = input_data.get('hook_event_name', '')
        tool_name = input_data.get('tool_name', '')
        tool_input = input_data.get('tool_input', {})

        log_debug(f"Hook 触发: {hook_event} - {tool_name}", input_data)

        # 处理 PreToolUse 事件（每次工具调用前触发）
        if hook_event == 'PreToolUse':
            if tool_name == 'Bash':
                command = tool_input.get('command', '')
                log_debug(f"Bash 命令执行: {command}")

                # 发送通知（macOS + Bark）
                send_notification(
                    title='Claude Code',
                    message=f'执行中: {command[:80]}'
                )

            elif tool_name == 'AskUserQuestion':
                # 处理 Claude 向用户提问的情况
                questions = tool_input.get('questions', [])
                log_debug(f"Claude 提问: {questions}")

                if questions:
                    # 提取第一个问题作为通知内容
                    first_question = questions[0]
                    question_text = first_question.get('question', '')[:100]
                    options = first_question.get('options', [])
                    options_text = ', '.join([opt.get('label', '') for opt in options[:3]])

                    send_notification(
                        title='Claude Code 需要你回答',
                        message=f'{question_text} [{options_text}]'
                    )
            else:
                log_debug(f"工具调用: {tool_name}")

        # 处理 PermissionRequest 事件（需要权限确认时触发）
        elif hook_event == 'PermissionRequest':
            if tool_name == 'Bash':
                command = tool_input.get('command', '')
                log_debug(f"Bash 权限请求: {command}")

                # 发送通知（macOS + Bark）
                send_notification(
                    title='Claude Code 权限请求',
                    message=f'需要确认: {command[:100]}'
                )
            else:
                log_debug(f"工具权限请求: {tool_name}")
                send_notification(
                    title='Claude Code 权限请求',
                    message=f'需要确认: {tool_name}'
                )
        else:
            log_debug(f"跳过其他事件: {hook_event}")

        sys.exit(0)

    except json.JSONDecodeError as e:
        # 记录 JSON 解析错误
        log_debug(f"JSON 解析错误: {e}")
        sys.exit(0)
    except Exception as e:
        # 记录其他错误
        log_debug(f"异常: {e}")
        sys.exit(0)


if __name__ == '__main__':
    main()
