"""
[한국어 차트·표 HTML -> PNG 렌더러 (render_chart.py)]

AI 이미지 생성이 아닌 실제 Chromium 브라우저(Playwright)로 HTML/CSS/SVG를
고해상도(2x) 렌더링하여 한글 깨짐·수치 오타 없는 #ece0c6 배경 차트/표 PNG를 생성합니다.
"""
import sys
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def render_html_to_png(html_path: Path, output_path: Path, width: int = 860, selector: str = ".card") -> Path:
    html_path = html_path.resolve()
    output_path = output_path.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": 1200}, device_scale_factor=2)
            page.goto(html_path.as_uri(), wait_until="load", timeout=15000)
            page.wait_for_timeout(300)

            target = page.locator(selector).first
            if target.count() > 0 and target.is_visible():
                target.screenshot(path=str(output_path))
            else:
                page.screenshot(path=str(output_path), full_page=True)
        finally:
            browser.close()

    print(f"[+] 한국어 차트/표 PNG 렌더링 완료: {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(description="HTML/SVG 한국어 차트·표를 고해상도 PNG로 렌더링합니다.")
    parser.add_argument("--html", required=True, help="입력 HTML 파일 경로")
    parser.add_argument("--output", required=True, help="출력 PNG 파일 경로")
    parser.add_argument("--width", type=int, default=860, help="뷰포트 너비 (기본값: 860)")
    parser.add_argument("--selector", default=".card", help="캡처할 루트 CSS 셀렉터 (기본값: .card)")
    args = parser.parse_args()

    html_path = Path(args.html)
    if not html_path.exists():
        print(f"Error: HTML 파일을 찾을 수 없습니다: {html_path}")
        sys.exit(1)

    render_html_to_png(html_path, Path(args.output), width=args.width, selector=args.selector)


if __name__ == "__main__":
    main()
