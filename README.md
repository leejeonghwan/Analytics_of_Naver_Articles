# Analytics of Naver Articles

웹사이트에서 최신 리포트를 자동으로 찾아 다운로드하고 내용을 요약하는 도구입니다.

## 기능

- **리포트 탐색**: CSS 선택자 기반으로 목록 페이지에서 최신 리포트 링크를 자동 탐색
- **파일 다운로드**: PDF, HWP 등 첨부파일 자동 다운로드
- **본문 추출**: 기사/리포트 본문 텍스트 자동 추출
- **자동 요약**: TF 기반 추출적 요약(extractive summarization)으로 핵심 내용 정리
- **설정 기반**: `config.yaml`로 대상 사이트를 자유롭게 추가/변경 가능

## 설치

```bash
pip install -r requirements.txt
```

## 사용법

```bash
# 전체 사이트 처리
python main.py

# 특정 사이트만 처리
python main.py --site "네이버 경제 뉴스"

# 설정된 사이트 목록 확인
python main.py --list

# 다른 설정 파일 사용
python main.py --config my_config.yaml

# 요약 문장 수 지정
python main.py --max-sentences 5

# 상세 로그 출력
python main.py -v
```

## 설정

`config.yaml`에서 대상 사이트와 옵션을 정의합니다.

```yaml
sites:
  - name: "사이트 이름"
    url: "목록 페이지 URL"
    link_selector: "리포트 링크 CSS 선택자"
    base_url: "기본 URL (상대경로 변환용)"
    download_attachments: true
    attachment_selector: "첨부파일 CSS 선택자"
    content_selector: "본문 CSS 선택자"
    max_reports: 5
    allowed_extensions:
      - ".pdf"
```

## 프로젝트 구조

```
.
├── main.py              # 메인 실행 스크립트
├── config.yaml          # 사이트 설정 파일
├── requirements.txt     # Python 의존성
├── src/
│   ├── downloader.py    # 웹 스크래핑 및 다운로드 모듈
│   └── summarizer.py    # 텍스트 추출 및 요약 모듈
├── downloads/           # 다운로드된 파일 저장 디렉토리
└── summaries/           # 요약 결과 저장 디렉토리
```

## 라이선스

MIT License
