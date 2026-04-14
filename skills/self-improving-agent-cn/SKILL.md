---
name: self-improving-agent-cn
description: "AI自我改进与记忆系统（主动版）- 解决'同类错误反复犯、用户纠正不长记性'的痛点。被动记录升级为主动监控+自愈。"
version: 2.0.0
author: TechPassive
---

# Self-Improving Agent（主动版）

让 AI 从错误中学习，越用越聪明。**主动监控 + 自动修复 + 记忆驱动**。

## 核心升级（v2 相比 v1）

| 能力 | v1（被动） | v2（主动） |
|------|-----------|-----------|
| 错误捕获 | 手动调用 log_error | 主动扫描日志自动捕获 |
| 前置检查 | 从不执行 | **每次执行前必须调用** |
| 系统健康 | 无监控 | heartbeat 时主动扫描 |
| 自愈能力 | 无 | self_repair.py 自动修复 |
| 修复验证 | 不验证 | 下次运行时验证上次修复 |

## 文件结构

```
~/.openclaw/memory/self-improving/
├── errors.jsonl          # 错误记录
├── corrections.jsonl     # 用户纠正
├── best_practices.jsonl  # 最佳实践
├── fixes.jsonl           # 修复尝试记录（v2新增）
└── index.json           # 快速索引

~/.openclaw/workspace/skills/self-improving-agent-cn/
├── check_memory.py       # 执行前检查
├── log_error.py          # 手动记录错误
├── log_correction.py     # 手动记录纠正
├── log_best_practice.py  # 手动记录实践
├── health_monitor.py     # 主动健康扫描（v2新增）
└── self_repair.py        # 自动修复已知模式（v2新增）
```

## 主动监控流程（v2 核心）

### 每次 heartbeat 时自动执行

每次心跳（每30分钟）自动运行 `health_monitor.py`：
- 扫描 cron 任务失败记录
- 检查 git 状态（未推送/未提交）
- 扫描 gateway 日志中的 ERROR/FATAL
- **发现问题立即记录到 errors.jsonl**

### 每天主动自愈检查

每日（9:00 AM）运行 `self_repair.py`：
- 检查已知失败模式是否仍然存在
- 验证上次修复是否生效
- **无法自动修复的问题上报给用户**

## 前置检查（强制）

**每次执行以下操作前，必须调用 check_memory.py**：

1. `git push` / `git pull` — 检查是否有未记录的认证问题
2. `python3 publish-articles.py` — 检查 token 提取是否正常
3. 任何外部 API 调用 — 检查是否有相关错误记忆

调用方式：
```bash
python3 ~/.openclaw/workspace/skills/self-improving-agent-cn/check_memory.py \
  --command "git push origin main"
```

如果发现相关记忆，**必须先处理记忆中的建议，再执行命令**。

## 使用方法

### 1. 执行命令前（必须）

```bash
python3 ~/.openclaw/workspace/skills/self-improving-agent-cn/check_memory.py \
  --command "git push"
```
输出示例：
```
⚠️ 发现相关记忆:
  [错误] 2026-04-14: git push 401 → Token 提取失败 → 已在 publish-articles.py 中修复
```

### 2. 记录错误（自动+手动）

自动：heartbeat 时 `health_monitor.py` 自动扫描并记录
手动：`log_error.py` 在检测到错误时调用

```bash
python3 ~/.openclaw/workspace/skills/self-improving-agent-cn/log_error.py \
  --command "git push origin main" \
  --error "HTTP 401: authentication failed" \
  --fix "publish-articles.py 已添加 git remote URL token 提取兜底" \
  --priority high
```

### 3. 记录用户纠正

当用户说"不对/错了/应该"时，立即调用：

```bash
python3 ~/.openclaw/workspace/skills/self-improving-agent-cn/log_correction.py \
  --topic "GitHub Push" \
  --wrong "Token 提取失败后静默继续" \
  --correct "Token 提取失败时 raise RuntimeError 并 exit(1)" \
  --context "publish-articles.py 第16行"
```

### 4. 运行系统健康检查

```bash
# 健康扫描（被动发现问题）
python3 ~/.openclaw/workspace/skills/self-improving-agent-cn/health_monitor.py

# 自愈检查（主动修复已知模式）
python3 ~/.openclaw/workspace/skills/self-improving-agent-cn/self_repair.py
```

### 5. 查看记忆

```bash
# 检查特定命令的记忆
python3 ~/.openclaw/workspace/skills/self-improving-agent-cn/check_memory.py \
  --command "git push"
```

## 与 HEARTBEAT.md 的集成

在 `HEARTBEAT.md` 的每30分钟检查中，添加：

```bash
# Self-Improving 健康检查
python3 ~/.openclaw/workspace/skills/self-improving-agent-cn/self_repair.py
```

如果发现 `⚠️ 发现 N 个问题`，将问题摘要加入心跳报告。

## 已知失败模式库

| ID | 描述 | 修复方案 | 状态 |
|----|------|---------|------|
| github_push_401 | GitHub API push 401 | publish-articles.py 添加 git remote URL 兜底 | ✅ 已修复 |
| git_push_no_token | remote URL 不含 token | 手动检查并修复 remote URL | ✅ 已验证 |
| isolated_session_token | cron 隔离会话 token 缺失 | 脚本内 git remote 兜底 | ✅ 已修复 |

## 自动触发场景

| 场景 | 触发方式 | 记录位置 |
|------|---------|---------|
| Cron 任务失败 | health_monitor.py 主动扫描 | errors.jsonl |
| Git push 失败 | heartbeat 时检查 git status | errors.jsonl |
| Gateway 日志错误 | health_monitor.py 主动扫描 | errors.jsonl |
| 用户口头纠正 | 关键词检测后手动调用 | corrections.jsonl |
| 发现更好做法 | 手动调用 | best_practices.jsonl |

## 修复验证流程

每次 `self_repair.py` 运行时：
1. 检查 `errors.jsonl` 中所有 `status: pending` 的错误
2. 尝试验证修复是否生效
3. 如果修复成功，更新 `status: fixed`
4. 如果修复失败且 auto_fix=False，上报给用户

---

v2.0.0 - 升级为主动监控+自愈系统
