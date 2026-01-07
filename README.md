`我是傻x，之前让 claude code 修改完就推仓库，结果没有脱敏，token 暴露了，还好有好心兄弟通知了我`

# 为什么有这个东西
这是个很简单的脚本，就是基于官方示例写的，不想在 agent 工作的时候傻等，所以就 hook 一下，这样可以分心去做别的事情
人在回路还是很有必要的，不要撒手不管
其他都是让 agent 参考 claude 官方 hook 示例仓库以及 bark 文档写的，我只提了个想法
have fun

# Claude Code Hook - 命令通知推送

Claude Code Hook 示例 —— 在每次执行命令时，发送 macOS 本地通知和 Bark 推送到 iOS。

## 功能

当 Claude Code 执行命令时，同时发送：
- **macOS 本地通知**：在 Mac 上显示系统通知
- **Bark 推送**：推送到你的 iOS 设备

## 安装

1. 将此项目目录添加到你的 Claude Code 工作区
2. Hooks 已在项目级别配置好（`.claude/settings.json`）

## 项目结构

```
.claude/
├── settings.json              # Hook 配置（项目级别）
├── settings.local.json        # Hook 配置（本地覆盖，使用绝对路径）
└── hooks/
    └── command_notifier.py    # Hook 脚本（支持 macOS 通知 + Bark 推送）
```

**配置说明**：
- `settings.json`：项目级别配置，使用相对路径，适合团队共享
- `settings.local.json`：本地覆盖配置，使用绝对路径，优先级更高
- 如需自定义，可修改 `settings.local.json` 而不影响项目配置

## 工作原理

1. **PreToolUse Hook**：在每次工具调用前触发，捕获即将执行的命令
   - 捕获 `Bash` 命令执行
   - 捕获 `AskUserQuestion` 事件（Claude 向用户提问时）
2. **PermissionRequest Hook**：在需要权限确认时触发
3. **macOS 通知**：使用 `osascript` 调用 AppleScript 发送系统通知
4. **Bark 推送**：通过 Bark API 使用 POST + JSON 方式推送通知到 iOS 设备
5. **日志记录**：所有事件都记录到 `~/.claude/command-notifier-hook.log`
6. **静默失败**：所有错误都被捕获，不会干扰 Claude Code 正常运行

## Hook 事件

Hook 支持以下事件：

- **PreToolUse**：
  - `Bash` 命令执行前触发
  - `AskUserQuestion` 调用前触发（Claude 向你提问时）
- **PermissionRequest**：需要权限确认时触发（备用）

## 日志文件位置

```
~/.claude/command-notifier-hook.log
```

查看日志：
```bash
tail -f ~/.claude/command-notifier-hook.log
```

## Bark 配置

本项目使用环境变量来存储 Bark Token，确保敏感信息不会泄露到代码仓库。

### 配置步骤

1. 复制环境变量模板：
```bash
cp .env.example .claude/.env
```

2. 编辑 `.claude/.env` 文件，填入你的 Bark Token：
```bash
# 从 Bark App 或 https://bark.day.app 获取你的 token
BARK_PUSH_TOKEN=YOUR_BARK_TOKEN_HERE
```

3. 确保 Hook 脚本能够读取环境变量（脚本会自动加载 `.claude/.env`）

**API 说明**：
- 使用 POST + JSON 格式发送推送
- 自动处理特殊字符和中文编码
- 推送分组默认为 `claude-code`，便于在 iOS 中筛选
- 默认提示音为 `bell`

## 测试

在 Claude Code 中执行任何命令，例如：
```bash
echo "测试通知"
```

你应该会同时收到：
1. macOS 通知：标题 "Claude Code"，内容 "执行中: echo \"测试通知\"..."
2. iOS Bark 推送：相同内容

## 前置要求

- macOS（用于本地通知）
- iOS 设备安装 Bark App（用于接收推送）
- 网络连接（用于 Bark 推送）
