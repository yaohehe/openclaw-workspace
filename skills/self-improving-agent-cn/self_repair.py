#!/usr/bin/env python3
"""
Self-Improving Agent - 自动修复器
检测已知失败模式并自动修复
"""
import subprocess
import json
import os
import sys
from datetime import datetime

MEMORY_DIR = os.path.expanduser("~/.openclaw/memory/self-improving")
SKILL_DIR = "/root/.openclaw/workspace/skills/self-improving-agent-cn"

# 已知的失败模式及其修复方案
KNOWN_PATTERNS = [
    {
        "id": "github_push_401",
        "description": "GitHub API push 返回 401 - Token 提取失败",
        "symptom": "requests.put 返回 401 或 push_file 返回 false",
        "check": "检查 publish-articles.py 是否已包含健壮的 token 提取逻辑",
        "fix_script": "fix_token_extraction",
        "auto_fix": True,
    },
    {
        "id": "git_push_no_token",
        "description": "Git push 失败 - remote URL 不包含 token",
        "symptom": "git remote -v 输出不包含 x-access-token",
        "check": "检查 git remote URL 格式",
        "fix_script": "fix_git_remote",
        "auto_fix": True,
    },
    {
        "id": "isolated_session_token_missing",
        "description": "Cron 隔离会话中 GITHUB_TOKEN 环境变量为空",
        "symptom": "os.environ.get('GITHUB_TOKEN') 返回空字符串",
        "check": "publish-articles.py 必须使用 git remote URL 兜底",
        "fix_script": "ensure_token_fallback",
        "auto_fix": True,
    },
]

def log_fix(pattern_id, status, detail=""):
    """记录修复尝试到记忆系统"""
    ensure_dir()
    entry = {
        "type": "fix_attempt",
        "timestamp": datetime.now().isoformat(),
        "pattern_id": pattern_id,
        "status": status,  # "fixed", "failed", "skipped"
        "detail": detail
    }
    fix_log = f"{MEMORY_DIR}/fixes.jsonl"
    with open(fix_log, "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

def ensure_dir():
    os.makedirs(MEMORY_DIR, exist_ok=True)

def check_publish_script_has_token_fallback():
    """检查 publish-articles.py 是否有健壮的 token 提取逻辑"""
    path = "/root/.openclaw/workspace/affiliate-blog/publish-articles.py"
    if not os.path.exists(path):
        return False, "publish-articles.py 不存在"
    with open(path) as f:
        content = f.read()
    
    has_raise = "raise RuntimeError" in content and "GITHUB_TOKEN" in content
    has_fallback = "extract_token_from_git_remote" in content
    has_flush = 'flush=True' in content
    
    if has_raise and has_fallback and has_flush:
        return True, "Token 提取逻辑已完善"
    else:
        missing = []
        if not has_raise: missing.append("raise RuntimeError")
        if not has_fallback: missing.append("extract_token_from_git_remote")
        if not has_flush: missing.append("flush日志")
        return False, f"缺少: {', '.join(missing)}"

def check_git_remote_has_token():
    """检查 git remote URL 是否包含 token"""
    repos = [
        "/root/.openclaw/workspace/yaohehe.github.io",
        "/root/.openclaw/workspace/affiliate-blog",
    ]
    results = {}
    for repo in repos:
        if not os.path.exists(repo):
            continue
        r = subprocess.run(["git", "remote", "-v"], cwd=repo,
                          capture_output=True, text=True, timeout=10)
        if "x-access-token:" in r.stdout:
            results[repo] = ("OK", "包含 token")
        elif "ghp_" in r.stdout or "github.com" in r.stdout:
            results[repo] = ("WARN", "remote URL 不包含 token，可能 push 失败")
        else:
            results[repo] = ("ERROR", "无法读取 remote")
    return results

def run_health_monitor():
    """运行健康监控，返回检测到的问题"""
    sys.path.insert(0, SKILL_DIR)
    try:
        import health_monitor
        # 捕获输出
        import io
        from contextlib import redirect_stdout
        f = io.StringIO()
        redirect_stdout(f)
        # 直接调用分析函数
        issues = health_monitor.scan_git_status() + health_monitor.scan_gateway_logs()
        output = f.getvalue()
        return issues, output
    except Exception as e:
        return [], str(e)

def main():
    print(f"\n{'='*50}")
    print(f"🔧 自我修复检查 - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"{'='*50}")
    
    fixes_applied = []
    
    # 1. 检查 publish-articles.py token 提取逻辑
    print("\n🔍 检查 1: publish-articles.py Token 提取逻辑...")
    ok, detail = check_publish_script_has_token_fallback()
    if ok:
        print(f"  ✅ {detail}")
        log_fix("github_push_401", "skipped", "已修复")
    else:
        print(f"  ⚠️  {detail}")
        print(f"  🔧 需要手动修复: 请更新 publish-articles.py")
        log_fix("github_push_401", "failed", detail)
    
    # 2. 检查 git remote URL
    print("\n🔍 检查 2: Git Remote URL Token 状态...")
    remote_results = check_git_remote_has_token()
    all_ok = True
    for repo, (status, detail) in remote_results.items():
        repo_name = os.path.basename(repo)
        if status == "OK":
            print(f"  ✅ {repo_name}: {detail}")
        else:
            print(f"  ⚠️  {repo_name}: {detail}")
            all_ok = False
    if all_ok:
        log_fix("git_push_no_token", "skipped", "所有 remote URL 正常")
    else:
        log_fix("git_push_no_token", "failed", str(remote_results))
    
    # 3. 运行健康监控
    print("\n🔍 检查 3: 系统健康扫描...")
    issues, monitor_output = run_health_monitor()
    if monitor_output:
        print(monitor_output)
    if issues:
        print(f"  ⚠️  发现 {len(issues)} 个问题")
        for issue in issues[:5]:
            print(f"     - {issue.get('type')}: {str(issue)[:80]}")
    else:
        print("  ✅ 无新增问题")
    
    print(f"\n{'='*50}")
    print(f"📊 修复检查完成")
    print(f"{'='*50}")

if __name__ == "__main__":
    main()
