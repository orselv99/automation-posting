작업 디렉터리 {{PROJECT_ROOT}} 에서 오늘의 네이버 블로그 생활 밀접 이슈·테크·콘텐츠 해설(Klartext) 일일 자동 발행 파이프라인을 실행하세요.

1. 히스토리 확인 및 원문 기사 탐색(최근 3개월 이내 · AI 연관 필수): prompts/prompt_spec_ai_tech.md 와 최신 월별 히스토리(history/ai_tech/{yyyy-mm}.json, 필요 시 직전 월 포함)를 읽어 최근 발행한 원문 URL·제목·주제 영역·요약을 확인하세요. 이미 다룬 동일 URL·이슈는 중복 회피하고, 3대 영역(① 생활 밀접 AI·테크 ② AI × 게임·콘텐츠·취미 ③ AI × 사회적 이슈[한국어 기사 허용])이 균형 있게 이어지도록 실행일 기준 최근 3개월 이내 발행된 AI 연관 기사 1건을 선정하세요(발행일 확인 필수, 3개월 초과 글 제외, 영역 ①·②는 영어·일본어·독일어 등 비한국어 원문 탐색). URL 슬러그를 추측하지 말고, 검색 결과가 리다이렉트 URL이면 반드시 BypassSandbox: true로 `curl.exe -sI "<URL>"`을 실행해 `Location:` 헤더의 실제 원문 URL을 확인한 뒤 원문 제목·발행일(YYYY-MM-DD)·작성자/매체·URL을 기록하세요.
2. 한국어 쉬운 해설 원고 작성 및 저장: prompts/prompt_spec_ai_tech.md의 문서 구조([한눈에 보기] -> [배경과 문제] -> [핵심 원리 쉽게 풀기(POINT 1~3)] -> [실전 활용과 의미] -> [원문 출처], 인용구 미사용)에 맞춰 1,500~2,500자 내외로 쉽게 풀어 작성하세요. 히스토리에 자연스럽게 연결할 만한 관련 이전 포스팅이 있다면 본문에 맥락 참조를 1~2문장 녹여주세요. 태그는 고정 태그 없이 실제 검색 유입에 유리한 본문 맞춤 핵심·롱테일 키워드 7~10종으로 구성해 {{PROJECT_ROOT}}\generated\ai_tech\{yyyy-mm}\{dd}\{dd}-{제목}.md 에 저장하세요.
3. 시각화 자료 적극 제작(글로만 구성 금지 · 최소 1~2장 필수):
   - (Case A) 원문에 차트·도표 이미지가 있으면 반드시 BypassSandbox: true로 `curl.exe -sL` 실행해 임시 다운로드 후 `read_file`로 직접 눈으로 확인하고, 본문에 활용할 모든 원문 차트를 원본의 차트 유형·축·모든 계열과 수치 그대로(임의 요약·생략·가공 금지) 한국어 번역한 HTML/CSS/SVG로 재구성하세요.
   - (Case B) 원문에 차트 이미지는 없더라도 본문에 핵심 수치·설문 비율·전후 비교·구조/흐름이 있다면 삽화 1장으로 끝내지 말고, 원문에 명시된 정확한 수치·사실만을 사용해 한국어 데이터 차트·비교표·흐름도를 1~2장 적극 제작하세요(원문에 없는 수치 창작 엄금).
   - 모든 HTML/CSS/SVG 차트는 #ece0c6 배경·맑은 고딕으로 작성하고 하단 우측 정렬로 `출처: {출처}`만 표기(`Klartext 한국어 재구성` 문구 제거)한 뒤, Chrome 실행이 필요하므로 반드시 BypassSandbox: true 옵션으로 아래 명령을 실행해 고해상도 PNG를 생성하고 `read_file`로 레이아웃을 검수하세요.
{{PYTHON_EXE}} -u src/media/render_chart.py --html "<임시HTML경로>" --output "{{PROJECT_ROOT}}\generated\ai_tech\{yyyy-mm}\{dd}\{dd}-{제목}-1.png"
   - (썸네일용 대표 삽화 필수) 모든 포스팅에는 블로그 썸네일로 쓰일 텍스트 없는 AI 개념 삽화 1장을 image-generator 서브에이전트로 생성해 System.Drawing(Add-Type -AssemblyName System.Drawing)으로 .png 저장하고, 본문 중 자연스러운 위치(첫 번째일 필요 없음)에 `[이미지:N:대표]` 마커로 배치하세요(네이버 블로그 '대표' 이미지로 자동 지정됩니다). 나머지 데이터 차트들은 `[이미지:M]` 마커로 배치하세요.
4. 블로그 발행 및 아카이빙: 네트워크 및 Chrome 실행이 필요하므로 반드시 BypassSandbox: true 옵션으로 아래 명령을 실행해 네이버 블로그(sun_o_glitter, Klartext 카테고리) 즉시 발행, Google Drive(__generated__/gemini-hobby-ai-tech/{yyyy-mm}/{yyyy-mm-dd} - {제목}/) 아카이빙, 월별 기록(history/ai_tech/{yyyy-mm}.json) 저장을 완료하세요(AI 생성 삽화를 사용한 경우에만 --normalize-bg 추가).
{{PYTHON_EXE}} -u src/publishers/publish_ai_tech.py --post "{{PROJECT_ROOT}}\generated\ai_tech\{yyyy-mm}\{dd}\{dd}-{제목}.md" --headless
5. 발행 결과(제목, 주제 영역, 원문 발행일 및 URL, 시각화 자료 유형, 태그, 저장 경로, 네이버 블로그 발행 및 Google Drive 아카이빙 성공 여부)를 간결하게 요약 보고하세요.
