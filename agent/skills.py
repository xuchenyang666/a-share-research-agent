# -*- coding: utf-8 -*-
"""
加载已部署的企业级 skills（claude-for-financial-services-cn），
把它们的分析框架注入各专家 Agent 的提示词，让智能体按券商标准方法产出。

部署位置：~/.claude/plugins/cache/claude-for-financial-services-china/china-finance/<version>/skills/
"""
import os

# 研报生成会用到的 skills（按重要度排序）
REPORT_SKILLS = [
    "china-initiating-coverage",   # 首次覆盖报告标准结构
    "china-earnings-analysis",     # 业绩点评：驱动因素分解、量价、现金流质量
    "china-comps-analysis",        # 可比公司深度分析
]


def _find_skills_base():
    """定位 skills 目录：项目内自带优先（便于部署），其次已部署插件缓存。"""
    # 1. 项目内自带的 skills（部署用）
    bundled = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "knowledge", "skills")
    if os.path.isdir(bundled):
        return bundled
    # 2. 已部署的插件缓存（兼容版本号变化）
    base = os.path.expanduser(
        "~/.claude/plugins/cache/claude-for-financial-services-china/china-finance")
    if os.path.isdir(base):
        versions = sorted(os.listdir(base), reverse=True)
        for v in versions:
            p = os.path.join(base, v, "skills")
            if os.path.isdir(p):
                return p
    # 3. 兜底：本地 clone 的仓库
    for cand in [
        r"D:\cxdownload\cfs-cn\vertical-plugins\china-finance\skills",
        r"D:\cxdownload\cfs-cn\agent-plugins\china-market-researcher\skills",
    ]:
        if os.path.isdir(cand):
            return cand
    return None


def _strip_frontmatter(text: str) -> str:
    """去掉 SKILL.md 的 YAML frontmatter 和首行标题。"""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                lines = lines[i + 1:]
                break
    while lines and (lines[0].strip() == "" or lines[0].startswith("# ")):
        lines = lines[1:]
    return "\n".join(lines).strip()


def load_skill(name: str) -> str:
    """加载单个 skill 的 SKILL.md 内容（去 frontmatter），找不到返回空串。"""
    base = _find_skills_base()
    if not base:
        return ""
    path = os.path.join(base, name, "SKILL.md")
    if os.path.isfile(path):
        return _strip_frontmatter(open(path, encoding="utf-8").read())
    return ""


def load_skill_methodology():
    """加载全部研报相关 skill 方法论（拼接）。"""
    return "\n\n".join(
        "=== 企业级 Skill：%s ===\n%s" % (n, load_skill(n))
        for n in REPORT_SKILLS
    )
