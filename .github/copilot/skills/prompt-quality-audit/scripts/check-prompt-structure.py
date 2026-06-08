#!/usr/bin/env python3
"""
check-prompt-structure.py — Verifica estructura obligatoria de prompts en bpm-ai-service
Uso: python .github/copilot/skills/prompt-quality-audit/scripts/check-prompt-structure.py
"""

import sys
from pathlib import Path

PROMPTS_DIR = Path(__file__).parent.parent.parent.parent.parent / "app" / "prompts"
REQUIRED_SECTIONS = ["## Role", "## Context", "## Task", "## Output Format", "## Constraints"]
SECURITY_KEYWORDS = ["solo lectura", "read-only", "ÚNICAMENTE", "JSON válido"]

def check_prompt(prompt_path: Path) -> list[str]:
    issues = []
    content = prompt_path.read_text(encoding="utf-8")
    
    for section in REQUIRED_SECTIONS:
        if section not in content:
            issues.append(f"  ❌ MISSING section: '{section}'")
    
    if "json" in prompt_path.name.lower() or "mongo" in prompt_path.name.lower():
        if not any(kw in content for kw in SECURITY_KEYWORDS):
            issues.append("  ⚠️  TEXT-TO-MONGO: missing read-only restriction instruction")
    
    if len(content) < 200:
        issues.append("  ⚠️  Prompt is very short (<200 chars). May lack sufficient context.")
    
    return issues

def main():
    if not PROMPTS_DIR.exists():
        print(f"❌ Prompts directory not found: {PROMPTS_DIR}")
        sys.exit(1)
    
    prompt_files = list(PROMPTS_DIR.glob("*.md"))
    
    if not prompt_files:
        print("⚠️  No prompt files found in app/prompts/")
        sys.exit(0)
    
    total_issues = 0
    
    print("===== FlowGov AI Service — Prompt Quality Audit =====\n")
    
    for prompt_file in prompt_files:
        print(f"📝 Checking: {prompt_file.name}")
        issues = check_prompt(prompt_file)
        
        if issues:
            for issue in issues:
                print(issue)
            total_issues += len(issues)
        else:
            print("  ✅ All required sections present. No issues found.")
        
        print()
    
    print("===== Audit Summary =====")
    if total_issues == 0:
        print("✅ All prompts pass quality checks.")
    else:
        print(f"❌ Found {total_issues} issue(s) across {len(prompt_files)} prompts.")
    
    sys.exit(total_issues)

if __name__ == "__main__":
    main()
