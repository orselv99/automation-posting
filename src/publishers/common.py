"""
[발행기 공용 유틸리티 (common.py)]

publish_scene.py, publish_recipe.py, publish_ai_tech.py가 공유하는
인코딩 설정, 마크다운/인용구/소제목 정제, 번호 이미지 탐색, 3회 재시도 발행 파이프라인을 제공합니다.
"""
import re
import sys
import time
import traceback
from pathlib import Path
from typing import Callable, Optional

from src.naver.naver_publisher import publish_to_naver_blog
from src.core.email_notifier import send_failure_email

SECTION_HEADING_PREFIX = "✦ "
SECTION_HEADING_STYLE = {
    "font_size": 19,
    "bold": True,
    "font_color": "#5c4033",
}
SUBHEADING_STYLE = {
    "font_size": 16,
    "bold": True,
    "font_color": "#7a4f2b",
}


def configure_utf8_stdout() -> None:
    if sys.stdout.encoding != "utf-8":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass


def extract_quote_block(text: str):
    """[인용구]...[/인용구] 또는 고전 경구 블록을 추출합니다. 없으면 (None, text)를 반환합니다."""
    tag_match = re.search(r"\[인용구(?::([가-힣a-zA-Z_&]+))?\](.*?)\[/인용구\]", text, flags=re.DOTALL)
    if tag_match:
        quote_style = tag_match.group(1).strip() if tag_match.group(1) else None
        raw_quote = tag_match.group(2).strip()
        cleaned_text = text.replace(tag_match.group(0), "").strip(" \t\r\n")
        lines = [l.strip() for l in raw_quote.split("\n") if l.strip()]
        if len(lines) >= 2:
            quote_text = lines[0].strip('"').strip("“").strip("”")
            quote_source = lines[1]
        elif len(lines) == 1:
            quote_text = lines[0]
            quote_source = ""
        else:
            return None, cleaned_text
        return {"text": quote_text, "source": quote_source, "style": quote_style}, cleaned_text

    paragraphs = [p.strip(" \t\r\n") for p in text.strip(" \t\r\n").split("\n\n") if p.strip(" \t\r\n")]
    if paragraphs:
        first_p = paragraphs[0]
        if "—" in first_p or "『" in first_p:
            lines = [l.strip() for l in first_p.split("\n") if l.strip()]
            if len(lines) >= 2 and any(sym in lines[-1] for sym in ["—", "『", "중", "장"]):
                quote_text = "\n".join(lines[:-1]).strip('"').strip("“").strip("”")
                quote_source = lines[-1]
                cleaned_text = "\n\n".join(paragraphs[1:]).strip(" \t\r\n")
                return {"text": quote_text, "source": quote_source, "style": None}, cleaned_text

    return None, text


def clean_markdown_for_naver(text: str) -> str:
    """네이버 스마트에디터 ONE용으로 마크다운 문법 기호를 제거합니다."""
    lines = []
    for line in text.split("\n"):
        stripped = line.strip(" \t\r\n")
        if re.match(r"^[-*_]{3,}\s*$", stripped):
            continue
        stripped = re.sub(r"^>\s*", "", stripped)
        stripped = re.sub(r"^#{1,6}\s*", "", stripped)
        stripped = re.sub(r"\*\*(.*?)\*\*", r"\1", stripped)
        stripped = re.sub(r"\*(.*?)\*", r"\1", stripped)
        stripped = re.sub(r"__(.*?)__", r"\1", stripped)
        stripped = re.sub(r"`(.*?)`", r"\1", stripped)
        lines.append(stripped)
    return "\n".join(lines).strip(" \t\r\n")


def discover_numbered_images(
    post_path: Path,
    explicit_images: Optional[list[str]] = None,
    exts: tuple[str, ...] = (".png", ".jpg", ".jpeg", ".webp"),
) -> dict[int, Path]:
    """포스팅과 매핑되는 번호 이미지({stem}-{n}.ext 또는 {stem}_{n}.ext)를 탐지합니다."""
    mapping: dict[int, Path] = {}
    if explicit_images:
        for idx, p_str in enumerate(explicit_images, start=1):
            p = Path(p_str)
            if p.exists():
                mapping[idx] = p.resolve()
        return mapping

    parent = post_path.parent
    stem = post_path.stem
    for idx in range(1, 20):
        for sep in ("-", "_"):
            for ext in exts:
                cand = parent / f"{stem}{sep}{idx}{ext}"
                if cand.exists():
                    mapping[idx] = cand.resolve()
                    break
            if idx in mapping:
                break
    return mapping


def format_section_headings(
    text: str,
    heading_pattern: re.Pattern,
    subheading_pattern: re.Pattern,
    prefix: str = SECTION_HEADING_PREFIX,
    post_process: Optional[Callable[[str], str]] = None,
) -> tuple[str, list[str], list[str]]:
    """대괄호 섹션 머리글을 '✦ ...'로 변환하고 하위 소제목 목록을 추출합니다."""
    headings: list[str] = []

    def repl(m):
        label = re.sub(r"\s+", " ", m.group(1).strip())
        formatted = f"{prefix}{label}"
        if formatted not in headings:
            headings.append(formatted)
        return f"\n{formatted}\n"

    formatted_text = heading_pattern.sub(repl, text)
    formatted_text = re.sub(r"\n{3,}", "\n\n", formatted_text)
    if post_process:
        formatted_text = post_process(formatted_text)

    subheadings: list[str] = []
    for sm in subheading_pattern.finditer(formatted_text):
        st = sm.group(1).strip()
        if st not in subheadings:
            subheadings.append(st)

    return formatted_text.strip(" \t\r\n"), headings, subheadings


def run_publish_with_retry(
    *,
    label: str,
    publish_kwargs: dict,
    archive_kwargs: dict,
    history_record: dict,
    history_subdir: str,
    failure_schedule_title: str,
    max_retries: int = 3,
) -> None:
    """네이버 블로그 발행(최대 3회 재시도) → Google Drive 아카이빙 → 월별 히스토리 기록 → 실패 알림."""
    last_error = ""
    last_tb = ""

    for attempt in range(1, max_retries + 1):
        print(f"\n{'='*60}")
        print(f"[*] [시도 {attempt}/{max_retries}] 네이버 블로그 {label} 발행 시작...")
        print(f"{'='*60}")
        try:
            result = publish_to_naver_blog(**publish_kwargs)
            if result.get("status") == "success":
                print(f"\n[+] [성공] {attempt}번째 시도에서 {label} 발행이 완료되었습니다!")

                try:
                    from src.core.gdrive_archiver import archive_to_google_drive
                    archive_res = archive_to_google_drive(**archive_kwargs)
                    if isinstance(archive_res, dict) and archive_res.get("web_link"):
                        history_record["gdrive_url"] = archive_res["web_link"]
                except Exception as gerr:
                    print(f"[-] Google Drive 아카이빙 알림 (발행은 정상 완료됨): {gerr}")

                try:
                    from src.core.history_manager import save_post_to_monthly_history
                    log_no = result.get("log_no") or publish_kwargs.get("update_log_no")
                    if log_no:
                        history_record["logNo"] = str(log_no)
                    save_post_to_monthly_history(history_record, subdir=history_subdir)
                    print(f"[+] 월별 히스토리(history/{history_subdir}/{{yyyy-mm}}.json)에 기록 완료!")
                except Exception as herr:
                    print(f"[-] 히스토리 기록 알림: {herr}")
                return
            else:
                last_error = result.get("error", "알 수 없는 발행 오류")
                print(f"[!] [실패] {attempt}번째 시도 실패: {last_error}")
        except Exception as e:
            last_error = str(e)
            last_tb = traceback.format_exc()
            print(f"[!] [예외 발생] {attempt}번째 시도 오류: {last_error}")

        if attempt < max_retries:
            wait_time = 10 * attempt
            print(f"[*] {wait_time}초 대기 후 재시도합니다...")
            time.sleep(wait_time)

    print("\n" + "!" * 70)
    print(f"[!] {max_retries}회 재시도 후에도 {label} 발행이 최종 실패하였습니다.")
    print("!" * 70 + "\n")
    send_failure_email(
        schedule_title=failure_schedule_title,
        error_message=f"{label} 블로그 포스팅 {max_retries}회 연속 실패. 최종 오류: {last_error}",
        error_traceback=last_tb,
    )
    sys.exit(2)
