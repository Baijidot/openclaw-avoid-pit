#!/usr/bin/env python3
"""
OpenClaw Skill 通用安装器
=========================
用法:
  python3 install_skill.py skills/food_avoid_pit          # 安装单个 skill
  python3 install_skill.py --all                           # 批量安装所有 skill
  python3 install_skill.py --list                          # 列出已安装的 skill
  python3 install_skill.py --remove food-avoid-pit         # 卸载

在 OpenClaw 对话中，直接告诉 agent "安装 skills/xxx 这个 skill"，
agent 会调用 install_skill 工具自动完成注册。

设计原则: skill.yaml 是唯一注册信息来源，不需要手动编辑任何配置文件。
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# ── 路径常量 ──
OPENCLAW_CONFIG = os.path.expanduser("~/.openclaw/openclaw.json")
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
GATEWAY_YAML = os.path.join(PROJECT_DIR, "gateway_config.yaml")

# ── 共享工具注册表 ──
# 当 skill 声明 shared_tools 时，自动从 risk_calculator 注册这些函数
SHARED_TOOL_REGISTRY = {
    "calculate_risk_score": {
        "module": "skills.risk_calculator",
        "function": "calculate_risk_score",
        "description": "计算单个商户的风险评分（确定性函数，非LLM推理）",
    },
    "predict_risk_trend": {
        "module": "skills.risk_calculator",
        "function": "predict_risk_trend",
        "description": "预测商户风险趋势（6个月前瞻）",
    },
    "batch_predict_trends": {
        "module": "skills.risk_calculator",
        "function": "batch_predict_trends",
        "description": "批量预测商户风险趋势",
    },
}


# ═══════════════════════════════════════════════════════════════════
def install_skill(skill_dir: str, dry_run: bool = False) -> dict:
    """
    安装一个 skill: 读取 skill.yaml → 更新 openclaw.json → 更新 gateway_config.yaml
    返回变更摘要。
    """
    skill_dir = os.path.abspath(skill_dir)
    manifest_path = os.path.join(skill_dir, "skill.yaml")

    if not os.path.exists(manifest_path):
        return {"error": f"找不到 skill.yaml: {manifest_path}", "success": False}

    manifest = _read_yaml(manifest_path)
    if not manifest:
        return {"error": f"无法解析 skill.yaml: {manifest_path}", "success": False}

    name = manifest.get("name")
    if not name:
        return {"error": "skill.yaml 缺少 name 字段", "success": False}

    changes = []

    # 1. 更新 openclaw.json
    oc_changes = _update_openclaw_json(name, skill_dir, manifest, dry_run)
    changes.extend(oc_changes)

    # 2. 更新 gateway_config.yaml
    gw_changes = _update_gateway_yaml(name, skill_dir, manifest, dry_run)
    changes.extend(gw_changes)

    return {
        "success": True,
        "skill_name": name,
        "skill_dir": skill_dir,
        "changes": changes,
        "dry_run": dry_run,
    }


def remove_skill(skill_name: str, dry_run: bool = False) -> dict:
    """卸载一个 skill"""
    changes = []

    # 从 openclaw.json 移除
    if os.path.exists(OPENCLAW_CONFIG):
        with open(OPENCLAW_CONFIG, "r", encoding="utf-8") as f:
            config = json.load(f)

        entries = config.get("skills", {}).get("entries", {})
        if skill_name in entries:
            del entries[skill_name]
            changes.append(f"openclaw.json: 移除 skills.entries.{skill_name}")
            if not dry_run:
                with open(OPENCLAW_CONFIG, "w", encoding="utf-8") as f:
                    json.dump(config, f, indent=2, ensure_ascii=False)
                    f.write("\n")

    # 从 gateway_config.yaml 移除
    if os.path.exists(GATEWAY_YAML):
        yaml_text = open(GATEWAY_YAML).read()
        new_lines = []
        in_target_skill = False
        in_target_tool = False
        removed_skills = 0
        removed_tools = 0

        for line in yaml_text.split("\n"):
            # 移除 skill 条目
            if f"name: \"{skill_name}\"" in line:
                in_target_skill = True
                removed_skills += 1
                continue
            if in_target_skill and line.strip().startswith("name:"):
                in_target_skill = False
            if in_target_skill:
                continue

            # 移除属于该 skill 的 tool（通过 module 前缀匹配）
            # 简单处理：保留其他行
            new_lines.append(line)

        if removed_skills > 0:
            changes.append(f"gateway_config.yaml: 移除 {skill_name} skill 条目")
        if not dry_run and (removed_skills > 0):
            open(GATEWAY_YAML, "w", encoding="utf-8").write("\n".join(new_lines) + "\n")

    return {"success": True, "skill_name": skill_name, "changes": changes, "dry_run": dry_run}


def list_skills() -> dict:
    """列出已安装的 skill"""
    installed = []

    # 从 openclaw.json 读取
    if os.path.exists(OPENCLAW_CONFIG):
        with open(OPENCLAW_CONFIG, "r", encoding="utf-8") as f:
            config = json.load(f)
        for name, entry in config.get("skills", {}).get("entries", {}).items():
            installed.append({
                "name": name,
                "path": entry.get("path", "?"),
                "enabled": entry.get("enabled", True),
            })

    return {"installed": installed}


def install_all(dry_run: bool = False) -> dict:
    """安装 skills/ 下所有含 skill.yaml 的 skill"""
    skills_root = os.path.join(PROJECT_DIR, "skills")
    results = []
    for entry in sorted(os.listdir(skills_root)):
        skill_dir = os.path.join(skills_root, entry)
        if os.path.isdir(skill_dir) and os.path.exists(os.path.join(skill_dir, "skill.yaml")):
            result = install_skill(skill_dir, dry_run)
            results.append(result)
    return {"results": results, "total": len(results)}


# ═══════════════════════════════════════════════════════════════════
def _read_yaml(path: str) -> dict:
    """读取 YAML 文件（使用简单解析，避免引入 PyYAML 依赖）"""
    try:
        import yaml
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    except (ImportError, UnicodeDecodeError):
        pass

    # 简单 YAML 解析器（支持 skill.yaml 的有限语法）
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    result = {}
    current_section = None
    current_list = None
    current_item = None
    indent_level = 0

    for line in lines:
        # 跳过注释和空行
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        # 顶级 key: value
        if not line.startswith(" ") and ":" in stripped:
            key, _, val = stripped.partition(":")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key == "tools":
                current_section = "tools"
                result["tools"] = []
                continue
            elif key == "shared_tools":
                result["shared_tools"] = [x.strip() for x in val.strip("[]").split(",") if x.strip()]
                continue
            elif key == "subagents":
                result["subagents"] = [x.strip() for x in val.strip("[]").split(",") if x.strip()]
                continue
            elif key == "env":
                current_section = "env"
                result["env"] = {}
                continue
            elif val:
                result[key] = _parse_value(val)
            continue

        # 缩进内容
        if current_section == "tools" and stripped.startswith("- name:"):
            current_item = {"name": stripped.split(":", 1)[1].strip().strip('"')}
            result["tools"].append(current_item)
        elif current_section == "tools" and current_item is not None:
            if ":" in stripped:
                k, _, v = stripped.partition(":")
                current_item[k.strip()] = v.strip().strip('"').strip("'")
        elif current_section == "env" and ":" in stripped:
            k, _, v = stripped.partition(":")
            result["env"][k.strip()] = v.strip().strip('"').strip("'")

    return result


def _parse_value(val: str):
    """解析 YAML 值"""
    if val in ("true", "True"):
        return True
    if val in ("false", "False"):
        return False
    try:
        return int(val)
    except ValueError:
        pass
    try:
        return float(val)
    except ValueError:
        pass
    return val


# ═══════════════════════════════════════════════════════════════════
def _update_openclaw_json(name: str, skill_dir: str, manifest: dict, dry_run: bool) -> list:
    """更新 ~/.openclaw/openclaw.json"""
    changes = []

    config = {}
    if os.path.exists(OPENCLAW_CONFIG):
        with open(OPENCLAW_CONFIG, "r", encoding="utf-8") as f:
            config = json.load(f)

    # 备份
    if not dry_run:
        backup_dir = os.path.join(os.path.dirname(OPENCLAW_CONFIG), "backups")
        os.makedirs(backup_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(backup_dir, f"openclaw_{ts}.json")
        with open(backup_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
            f.write("\n")

    # plugins.allow + "skill"
    plugins = config.setdefault("plugins", {})
    allow = plugins.setdefault("allow", [])
    if "skill" not in allow:
        allow.append("skill")
        changes.append("openclaw.json: + plugins.allow.skill")

    # plugins.entries.skill
    entries = plugins.setdefault("entries", {})
    if "skill" not in entries:
        entries["skill"] = {"enabled": True}
        changes.append("openclaw.json: + plugins.entries.skill")

    # skills.entries.<name>
    skills_cfg = config.setdefault("skills", {}).setdefault("entries", {})
    if name not in skills_cfg:
        skills_cfg[name] = {"path": skill_dir, "enabled": True}
        changes.append(f"openclaw.json: + skills.entries.{name}")
    else:
        skills_cfg[name]["path"] = skill_dir
        changes.append(f"openclaw.json: 更新 skills.entries.{name}")

    # env
    env = config.setdefault("env", {})
    for k, v in manifest.get("env", {}).items():
        if env.get(k) != v:
            env[k] = v
            changes.append(f"openclaw.json: + env.{k}")

    # 确保 PYTHONPATH 和 PROJECT_DIR
    skills_root = os.path.join(PROJECT_DIR, "skills")
    if env.get("PYTHONPATH") != skills_root:
        env["PYTHONPATH"] = skills_root
        changes.append("openclaw.json: + env.PYTHONPATH")
    if env.get("PROJECT_DIR") != PROJECT_DIR:
        env["PROJECT_DIR"] = PROJECT_DIR
        changes.append("openclaw.json: + env.PROJECT_DIR")

    # workspace
    config.setdefault("agents", {}).setdefault("defaults", {})["workspace"] = PROJECT_DIR

    if not dry_run and changes:
        with open(OPENCLAW_CONFIG, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
            f.write("\n")

    return changes


def _update_gateway_yaml(name: str, skill_dir: str, manifest: dict, dry_run: bool) -> list:
    """更新 gateway_config.yaml"""
    changes = []

    if not os.path.exists(GATEWAY_YAML):
        changes.append(f"WARNING: gateway_config.yaml 不存在，跳过 tool 注册")
        return changes

    existing_text = open(GATEWAY_YAML, encoding="utf-8").read()

    # 检查 skill 是否已注册
    if f"name: \"{name}\"" in existing_text:
        changes.append(f"gateway_config.yaml: {name} 已注册，跳过")
    else:
        # 在 skills 段末尾插入新 skill 条目
        skill_entry = f"""    - name: "{name}"
      path: "{os.path.relpath(skill_dir, PROJECT_DIR).replace(os.sep, '/')}"
      enabled: true
      priority: {manifest.get('priority', 99)}"""

        # 找到最后一个 skill 条目后插入
        lines = existing_text.split("\n")
        new_lines = []
        last_skill_idx = -1
        for i, line in enumerate(lines):
            if line.strip().startswith("- name:") and "skills:" in "".join(lines[max(0, i - 5):i]):
                last_skill_idx = i
        for i, line in enumerate(lines):
            new_lines.append(line)
            if i == last_skill_idx or (
                last_skill_idx == -1
                and line.strip().startswith("skills:")
                and not any(l.strip().startswith("- name:") for l in lines[i + 1 : i + 5])
            ):
                new_lines.append(skill_entry)

        existing_text = "\n".join(new_lines)
        changes.append(f"gateway_config.yaml: + skills.{name}")

    # 注册 tools
    tools_added = 0
    tool_names_in_config = _extract_tool_names(existing_text)

    for tool in manifest.get("tools", []):
        tool_name = tool.get("name")
        if not tool_name or tool_name in tool_names_in_config:
            continue

        tool_entry = f"""    - name: "{tool_name}"
      module: "{tool['module']}"
      function: "{tool['function']}"
"""
        # 在 tools 段中最后一个 tool 条目后追加
        last_tool_line = -1
        lines = existing_text.split("\n")
        for i, line in enumerate(lines):
            if line.strip().startswith("- name:") and any(
                "tools:" in l for l in lines[max(0, i - 10):i]
            ):
                last_tool_line = i

        if last_tool_line >= 0:
            lines.insert(last_tool_line + 1, tool_entry.rstrip())
        else:
            # 在 tools: 行后插入
            for i, line in enumerate(lines):
                if line.strip() == "tools:":
                    lines.insert(i + 1, tool_entry.rstrip())
                    break

        existing_text = "\n".join(lines)
        tools_added += 1

    if tools_added > 0:
        changes.append(f"gateway_config.yaml: + {tools_added} 个 tool")

    # 注册共享工具
    shared_added = 0
    for shared_name in manifest.get("shared_tools", []):
        if shared_name in tool_names_in_config:
            continue
        entry = SHARED_TOOL_REGISTRY.get(shared_name)
        if not entry:
            continue

        shared_entry = f"""    - name: "{shared_name}"
      module: "{entry['module']}"
      function: "{entry['function']}"
"""

        lines = existing_text.split("\n")
        last_tool_line = -1
        for i, line in enumerate(lines):
            if line.strip().startswith("- name:") and any(
                "tools:" in l for l in lines[max(0, i - 10):i]
            ):
                last_tool_line = i
        if last_tool_line >= 0:
            lines.insert(last_tool_line + 1, shared_entry.rstrip())
        existing_text = "\n".join(lines)
        shared_added += 1
        tool_names_in_config.add(shared_name)

    if shared_added > 0:
        changes.append(f"gateway_config.yaml: + {shared_added} 个共享 tool")

    if not dry_run and (tools_added > 0 or shared_added > 0 or not changes):
        with open(GATEWAY_YAML, "w") as f:
            f.write(existing_text)

    return changes


def _extract_tool_names(yaml_text: str) -> set:
    """从 YAML 文本中提取已注册的 tool 名称"""
    names = set()
    for line in yaml_text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("- name:") and '"' in stripped:
            name = stripped.split('"')[1] if stripped.count('"') >= 2 else ""
            if name and name not in ("load_memory", "save_memory"):
                names.add(name)
    return names


# ═══════════════════════════════════════════════════════════════════
# install_skill tool functions — 供 OpenClaw agent 调用
# ═══════════════════════════════════════════════════════════════════

def install_skill_tool(skill_path: str) -> dict:
    """
    OpenClaw tool: 安装一个 skill。
    参数: skill_path — skill 目录路径（如 "skills/food_avoid_pit"）
    """
    full_path = skill_path if os.path.isabs(skill_path) else os.path.join(PROJECT_DIR, skill_path)
    return install_skill(full_path)


def install_all_tools() -> dict:
    """OpenClaw tool: 安装 skills/ 下所有 skill"""
    return install_all()


def discover_and_install(base_dir: str) -> dict:
    """
    OpenClaw tool: 扫描目录，自动发现并安装所有 skill。
    这就是"告诉 OpenClaw skills 在哪，它自动安装"的核心工具。

    参数: base_dir — 要扫描的目录路径（如 "/home/tenbox/Desktop/openclaw-avoid-pit/skills"）

    自动发现规则:
    1. 扫描 base_dir 下所有子目录
    2. 找到含 skill.yaml 的 → 直接安装
    3. 找到含 SKILL.md 的（无 skill.yaml）→ 从 SKILL.md 提取元数据后安装
    """
    base = os.path.abspath(base_dir)
    if not os.path.isdir(base):
        return {"error": f"目录不存在: {base_dir}", "success": False}

    discovered = []
    installed = []
    failed = []

    # 扫描所有子目录
    for entry in sorted(os.listdir(base)):
        skill_dir = os.path.join(base, entry)
        if not os.path.isdir(skill_dir):
            continue

        has_yaml = os.path.exists(os.path.join(skill_dir, "skill.yaml"))
        has_md = os.path.exists(os.path.join(skill_dir, "SKILL.md"))

        if has_yaml:
            discovered.append({"dir": skill_dir, "source": "skill.yaml"})
        elif has_md:
            # 没有 skill.yaml 但有 SKILL.md — 从 markdown 提取
            manifest = _extract_from_skill_md(skill_dir)
            if manifest:
                # 写入临时 skill.yaml 供 install_skill 使用
                _write_temp_manifest(skill_dir, manifest)
                discovered.append({"dir": skill_dir, "source": "SKILL.md"})
            else:
                failed.append({"dir": skill_dir, "error": "无法从 SKILL.md 提取元数据"})

    # 安装所有发现的 skill
    for item in discovered:
        result = install_skill(item["dir"])
        if result.get("success"):
            installed.append({
                "name": result["skill_name"],
                "dir": item["dir"],
                "source": item["source"],
                "changes": len(result.get("changes", [])),
            })
        else:
            failed.append({"dir": item["dir"], "error": result.get("error", "未知错误")})

    return {
        "success": True,
        "scanned": base_dir,
        "discovered": len(discovered),
        "installed": installed,
        "failed": failed,
    }


def _extract_from_skill_md(skill_dir: str) -> dict:
    """从 SKILL.md 的 YAML frontmatter 提取 skill 元数据"""
    md_path = os.path.join(skill_dir, "SKILL.md")
    if not os.path.exists(md_path):
        return None

    with open(md_path, "r", encoding="utf-8") as f:
        content = f.read()

    manifest = {"tools": []}

    # 提取 YAML frontmatter (--- ... ---)
    if content.startswith("---"):
        end = content.find("---", 3)
        if end > 0:
            frontmatter = content[3:end]
            try:
                import yaml
                fm = yaml.safe_load(frontmatter)
                if isinstance(fm, dict):
                    for key in ("name", "version", "description", "priority"):
                        if key in fm:
                            manifest[key] = fm[key]
            except Exception:
                # 简单解析 frontmatter
                for line in frontmatter.split("\n"):
                    if ":" in line:
                        k, _, v = line.partition(":")
                        k, v = k.strip(), v.strip().strip('"').strip("'")
                        if k in ("name", "version", "description"):
                            manifest[k] = v
                        elif k == "priority":
                            try:
                                manifest[k] = int(v)
                            except ValueError:
                                pass

    # 从 ## Tool Definitions 代码块提取 tool 列表
    in_tool_section = False
    in_yaml_block = False
    yaml_lines = []

    for line in content.split("\n"):
        if line.strip().startswith("## Tool Definitions"):
            in_tool_section = True
            continue
        if in_tool_section and line.strip().startswith("## ") and "Tool" not in line:
            in_tool_section = False
            break
        if in_tool_section and line.strip() == "```yaml":
            in_yaml_block = True
            continue
        if in_tool_section and in_yaml_block and line.strip() == "```":
            in_yaml_block = False
            continue
        if in_tool_section and in_yaml_block:
            yaml_lines.append(line)

    if yaml_lines:
        try:
            import yaml
            tools_data = yaml.safe_load("\n".join(yaml_lines))
            if isinstance(tools_data, dict) and "tools" in tools_data:
                for t in tools_data["tools"]:
                    if t.get("type") in ("openclaw_native", "native"):
                        continue  # 跳过原生工具
                    manifest["tools"].append({
                        "name": t.get("name"),
                        "module": t.get("module"),
                        "function": t.get("function"),
                        "description": t.get("description", ""),
                    })
        except Exception:
            pass

    # 确保 name 存在
    if "name" not in manifest:
        manifest["name"] = os.path.basename(skill_dir)

    return manifest if manifest.get("tools") or manifest.get("name") else None


def _write_temp_manifest(skill_dir: str, manifest: dict):
    """从 SKILL.md 提取的元数据写入临时 skill.yaml"""
    lines = [f"# Auto-generated from SKILL.md by install_skill\n"]
    for key in ("name", "version", "description", "priority"):
        if key in manifest:
            val = manifest[key]
            if isinstance(val, str):
                lines.append(f'{key}: "{val}"')
            else:
                lines.append(f'{key}: {val}')

    if manifest.get("tools"):
        lines.append("\ntools:")
        for t in manifest["tools"]:
            lines.append(f'  - name: "{t["name"]}"')
            lines.append(f'    module: "{t["module"]}"')
            lines.append(f'    function: "{t["function"]}"')
            if t.get("description"):
                lines.append(f'    description: "{t["description"]}"')

    with open(os.path.join(skill_dir, "skill.yaml"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# ═══════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OpenClaw Skill 通用安装器")
    parser.add_argument("skill", nargs="?", help="skill 目录路径")
    parser.add_argument("--all", action="store_true", help="安装所有 skill")
    parser.add_argument("--discover", metavar="DIR", help="扫描目录，自动发现并安装所有 skill")
    parser.add_argument("--list", action="store_true", help="列出已安装 skill")
    parser.add_argument("--remove", metavar="NAME", help="卸载指定 skill")
    parser.add_argument("--dry-run", action="store_true", help="仅预览变更，不实际写入")
    args = parser.parse_args()

    if args.list:
        result = list_skills()
        if result["installed"]:
            for s in result["installed"]:
                status = "[ON]" if s["enabled"] else "[OFF]"
                print(f"  {status} {s['name']} -> {s['path']}")
        else:
            print("  没有已安装的 skill")
        sys.exit(0)

    if args.remove:
        result = remove_skill(args.remove, dry_run=args.dry_run)
        for c in result["changes"]:
            print(f"  - {c}")
        print(f"\n{'[DRY RUN] ' if args.dry_run else ''}已卸载: {args.remove}")
        sys.exit(0)

    if args.discover:
        result = discover_and_install(args.discover)
        if result.get("error"):
            print(f"错误: {result['error']}")
            sys.exit(1)
        print(f"扫描: {result['scanned']}")
        print(f"发现: {result['discovered']} 个 skill")
        for item in result.get("installed", []):
            print(f"  [OK] {item['name']} ({item['source']}) — {item['changes']} changes")
        for item in result.get("failed", []):
            print(f"  [FAIL] {item['dir']}: {item['error']}")
        print(f"\n{'[DRY RUN] ' if args.dry_run else ''}完成!")
        sys.exit(0)

    if args.all:
        result = install_all(dry_run=args.dry_run)
        for r in result.get("results", []):
            status = "[OK]" if r.get("success") else "[FAIL]"
            print(f"  {status} {r.get('skill_name', '?')}: {len(r.get('changes', []))} changes")
        print(f"\n{'[DRY RUN] ' if args.dry_run else ''}Processed {result['total']} skills")
        sys.exit(0)

    if args.skill:
        result = install_skill(args.skill, dry_run=args.dry_run)
        if result.get("error"):
            print(f"错误: {result['error']}")
            sys.exit(1)
        print(f"安装 skill: {result['skill_name']}")
        for c in result["changes"]:
            print(f"  {c}")
        print(f"\n{'[DRY RUN] ' if args.dry_run else ''}完成!")
        sys.exit(0)

    parser.print_help()
