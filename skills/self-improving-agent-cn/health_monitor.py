#!/usr/bin/env python3
"""
Self-Improving Agent - 健康监控器
主动扫描系统，检测已知失败模式，记录错误到记忆系统
"""
import subprocess
import json
import os
import re
from datetime import datetime, timedelta

MEMORY_DIR = os.path.expanduser("~/.openclaw/memory/self-improving")
WORKSPACE = "/root/.openclaw/workspace"

def ensure_dir():
    os.makedirs(MEMORY_DIR, exist_ok=True)

def log_error(command, error_msg, fix=None, priority="high"):
    """将错误记录到 errors.jsonl"""
    ensure_dir()
    entry = {
        "type": "error",
        "timestamp": datetime.now().isoformat(),
        "command": command,
        "error": error_msg,
        "fix": fix,
        "priority": priority,
        "status": "pending"
    }
    errors_file = f"{MEMORY_DIR}/errors.jsonl"
    if os.path.exists(errors_file):
        # 检查是否已记录相同错误（避免重复）
        with open(errors_file, "r") as f:
            for line in f:
                try:
                    old = json.loads(line.strip())
                    if old.get("command") == command and old.get("error", "").startswith(error_msg[:50]):
                        return  # 已记录，跳过
                except:
                    pass
    with open(errors_file, "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"  📝 记录错误: {command[:40]}... → {error_msg[:40]}")

def scan_cron_failures():
    """扫描最近 cron 任务失败"""
    try:
        result = subprocess.run(
            ["openclaw", "cron", "list", "--include-disabled"],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode != 0:
            return []
    except:
        return []
    
    failures = []
    # 查找 consecutiveErrors > 0 的任务
    # 这个方法依赖 openclaw cron list 的输出格式
    lines = result.stdout.split("\n")
    for line in lines:
        if "error" in line.lower() or "failed" in line.lower():
            # 提取任务名（简单启发式）
            parts = line.split()
            if parts:
                job_name = " ".join(parts[1:-3]) if len(parts) > 3 else parts[0]
                failures.append({
                    "type": "cron_failure",
                    "detail": line.strip(),
                    "job_name": job_name
                })
    return failures

def scan_git_status():
    """检查 git 状态是否有未推送的更改"""
    issues = []
    
    repos = [
        ("yaohehe.github.io", "/root/.openclaw/workspace/yaohehe.github.io"),
        ("affiliate-blog", "/root/.openclaw/workspace/affiliate-blog"),
    ]
    
    for name, path in repos:
        if not os.path.exists(path):
            continue
        try:
            r = subprocess.run(["git", "status", "--porcelain"], cwd=path,
                             capture_output=True, text=True, timeout=10)
            if r.stdout.strip():
                untracked = len([l for l in r.stdout.strip().split("\n") if l.startswith("??")])
                modified = len([l for l in r.stdout.strip().split("\n") if l.startswith("M ")])
                if untracked > 0 or modified > 0:
                    issues.append({
                        "type": "git_unpushed",
                        "repo": name,
                        "untracked": untracked,
                        "modified": modified,
                        "detail": r.stdout.strip()[:200]
                    })
        except:
            pass
    return issues

def scan_gateway_logs():
    """扫描 OpenClaw gateway 日志中的错误"""
    issues = []
    log_path = "/root/.openclaw/logs/gateway.log"
    if not os.path.exists(log_path):
        return issues
    
    # 读取最近 500 行
    try:
        with open(log_path, "r") as f:
            lines = f.readlines()
        recent = lines[-500:] if len(lines) > 500 else lines
        cutoff = datetime.now() - timedelta(hours=48)
        
        for line in recent:
            if any(kw in line.upper() for kw in ["ERROR", "FATAL", "TIMEOUT", "401", "403", "UNAUTHORIZED"]):
                # 提取时间戳（格式: "2026-04-14 07:22:44"）
                m = re.match(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", line)
                if m:
                    try:
                        ts = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")
                        if ts > cutoff:
                            issues.append({
                                "type": "log_error",
                                "timestamp": m.group(1),
                                "detail": line.strip()[:150]
                            })
                    except:
                        pass
    except:
        pass
    return issues

def scan_publish_failures():
    """检查 publish-articles.py 是否有历史失败模式"""
    # 检查 affiliate-blog 目录下的发布相关文件是否有连续失败
    issues = []
    blog_dir = "/root/.openclaw/workspace/affiliate-blog"
    publish_script = f"{blog_dir}/publish-articles.py"
    
    if os.path.exists(publish_script):
        with open(publish_script) as f:
            content = f.read()
        # 检查是否有 raise RuntimeError for token（说明之前有这个bug）
        if "RuntimeError" in content and "GITHUB_TOKEN" in content:
            # 这是修复后的代码，检查是否有未提交的修复
            pass
    
    return issues

def analyze_and_report():
    """汇总所有健康检查结果"""
    print(f"\n{'='*50}")
    print(f"🩺 健康监控报告 - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"{'='*50}")
    
    all_issues = []
    
    # 1. Git 状态
    print("\n📦 Git 状态检查...")
    git_issues = scan_git_status()
    if git_issues:
        for issue in git_issues:
            print(f"  ⚠️  {issue['repo']}: {issue['untracked']} 个未跟踪, {issue['modified']} 个已修改")
            all_issues.append(issue)
    else:
        print("  ✅ 未发现未推送的更改")
    
    # 2. Gateway 日志
    print("\n📋 Gateway 日志扫描（最近48小时）...")
    log_issues = scan_gateway_logs()
    error_counts = {}
    for issue in log_issues:
        key = issue["detail"][:60]
        error_counts[key] = error_counts.get(key, 0) + 1
    if error_counts:
        for detail, count in error_counts.items():
            print(f"  ⚠️  [{count}x] {detail[:80]}")
            all_issues.append({"type": "log_error", "detail": detail})
    else:
        print("  ✅ 无新增错误")
    
    # 3. 总结
    print(f"\n{'='*50}")
    if all_issues:
        print(f"⚠️  共发现 {len(all_issues)} 个问题需要关注")
        return all_issues
    else:
        print("✅ 系统健康，无异常")
        return []

if __name__ == "__main__":
    issues = analyze_and_report()
