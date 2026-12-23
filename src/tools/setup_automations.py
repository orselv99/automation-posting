"""
[PC 온보딩 / Antigravity 스케줄 자동화 일괄 설치·동기화 도구 (setup_automations.py)]

새 PC에서 git clone/pull 후 이 스크립트를 실행하면, 현재 PC의 프로젝트 경로(PROJECT_ROOT)와
Python 실행 파일(sys.executable)에 맞춰 3종의 일일 자동화 설정(sidecar.json)을
~/.gemini/config/sidecars/ 아래에 자동으로 생성·갱신합니다.

사용법:
  python src/tools/setup_automations.py --dry-run   # 생성 내용 미리보기
  python src/tools/setup_automations.py             # 실제 설치/갱신
"""
import argparse
import json
import sys
from pathlib import Path

if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

_ROOT = str(Path(__file__).resolve().parents[2])
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from src.core.config_loader import PROJECT_ROOT

AUTOMATIONS = [
    {
        "id": "daily-naver-blog-novel",
        "display_name": "Daily Naver Blog Fantasy Scene",
        "cron": "CRON_TZ=Asia/Seoul 0 9 * * *",
        "description": (
            "Every day at 9:00 AM (Asia/Seoul), writes an original ~2,000-character "
            "fantasy short story with a #ece0c6 pen-and-ink etching illustration and "
            "publishes it to the Naver Blog Quatsch category with Google Drive archiving."
        ),
        "prompt_file": "prompts/daily_naver_blog_fantasy_scene.md",
        "scripts": ["src/publishers/publish_scene.py"],
        "extra_grants": ["command(Add-Type)", "unsandboxed(Add-Type)"],
    },
    {
        "id": "daily-naver-blog-recipe",
        "display_name": "Daily Naver Blog Fantasy Recipe",
        "cron": "CRON_TZ=Asia/Seoul 15 9 * * *",
        "description": (
            "Every day at 9:15 AM (Asia/Seoul), creates a comedic fantasy recipe with "
            "4 vintage watercolor-and-ink illustrations on #ece0c6 parchment and "
            "publishes it to the Naver Blog Rezept category with Google Drive archiving."
        ),
        "prompt_file": "prompts/daily_naver_blog_fantasy_recipe.md",
        "scripts": ["src/publishers/publish_recipe.py"],
        "extra_grants": ["command(Add-Type)", "unsandboxed(Add-Type)"],
    },
    {
        "id": "daily-naver-blog-ai-tech",
        "display_name": "Daily Naver Blog AI Tech",
        "cron": "CRON_TZ=Asia/Seoul 30 9 * * *",
        "description": (
            "Every day at 9:30 AM (Asia/Seoul), finds a recent (within 3 months) "
            "article on everyday AI/tech, gaming/culture/hobbies (non-Korean), or "
            "social issues (Korean allowed), writes an easy Korean explanation with "
            "locally rendered Korean HTML/SVG charts when needed, and publishes it to "
            "the Naver Blog Klartext category with Google Drive archiving."
        ),
        "prompt_file": "prompts/daily_naver_blog_ai_tech.md",
        "scripts": ["src/publishers/publish_ai_tech.py", "src/media/render_chart.py"],
        "extra_grants": [
            "command(Add-Type)",
            "unsandboxed(Add-Type)",
            "command(curl.exe -sI)",
            "unsandboxed(curl.exe -sI)",
            "command(curl.exe -sL)",
            "unsandboxed(curl.exe -sL)",
        ],
    },
]


def build_sidecar_config(spec: dict, project_root: Path, python_exe: str) -> dict:
    prompt_path = project_root / spec["prompt_file"]
    prompt_text = (
        prompt_path.read_text(encoding="utf-8")
        .strip()
        .replace("{{PROJECT_ROOT}}", str(project_root))
        .replace("{{PYTHON_EXE}}", python_exe)
    )

    access_grants = []
    for script in spec["scripts"]:
        cmd = f"{python_exe} -u {script}"
        access_grants.append(f"command({cmd})")
        access_grants.append(f"unsandboxed({cmd})")
    access_grants.extend(spec["extra_grants"])

    return {
        "builtin": "schedule",
        "restart_policy": "always",
        "args": [spec["cron"], "agentapi", "new-conversation", "--", prompt_text],
        "description": spec["description"],
        "display_name": spec["display_name"],
        "agent_permissions": {
            "workspace_uris": [project_root.as_uri()],
            "access_grants": access_grants,
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Antigravity 일일 블로그 자동화 설정 설치/동기화")
    parser.add_argument("--python", default=sys.executable, help="자동화에서 사용할 Python 실행 파일 경로")
    parser.add_argument(
        "--sidecars-dir",
        default=str(Path.home() / ".gemini" / "config" / "sidecars"),
        help="Antigravity sidecars 디렉터리 경로",
    )
    parser.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 생성 결과만 출력")
    args = parser.parse_args()

    sidecars_dir = Path(args.sidecars_dir)
    print(f"[*] PROJECT_ROOT : {PROJECT_ROOT}")
    print(f"[*] PYTHON_EXE   : {args.python}")
    print(f"[*] SIDECARS_DIR : {sidecars_dir}")

    for spec in AUTOMATIONS:
        cfg = build_sidecar_config(spec, PROJECT_ROOT, args.python)
        target = sidecars_dir / spec["id"] / "sidecar.json"
        if args.dry_run:
            print(f"\n[DRY-RUN] {target}")
            print(f"  display_name : {cfg['display_name']}")
            print(f"  cron         : {cfg['args'][0]}")
            print(f"  grants       : {cfg['agent_permissions']['access_grants']}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"[+] 저장 완료: {target} ({cfg['display_name']})")


if __name__ == "__main__":
    main()
