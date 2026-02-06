"""텍스트 추출 및 요약 모듈.

PDF에서 텍스트를 추출하고, 본문 텍스트를 요약합니다.
외부 API 없이 순수 Python만으로 추출적(extractive) 요약을 수행합니다.
"""

import logging
import os
import re
from collections import Counter
from pathlib import Path

logger = logging.getLogger(__name__)


def extract_text_from_pdf(filepath: str) -> str:
    """PDF 파일에서 텍스트를 추출합니다."""
    try:
        from PyPDF2 import PdfReader
    except ImportError:
        logger.error("PyPDF2가 설치되지 않았습니다: pip install PyPDF2")
        return ""

    try:
        reader = PdfReader(filepath)
        pages_text = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                pages_text.append(text)
        return "\n".join(pages_text)
    except Exception as e:
        logger.error("PDF 텍스트 추출 실패 [%s]: %s", filepath, e)
        return ""


def extract_text_from_file(filepath: str) -> str:
    """파일 확장자에 따라 텍스트를 추출합니다."""
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".pdf":
        return extract_text_from_pdf(filepath)
    if ext in (".txt", ".csv", ".md"):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return f.read()
        except UnicodeDecodeError:
            with open(filepath, "r", encoding="euc-kr", errors="replace") as f:
                return f.read()
    logger.warning("지원하지 않는 파일 형식: %s (텍스트 추출 건너뜀)", ext)
    return ""


def summarize_text(text: str, max_sentences: int = 10) -> str:
    """텍스트를 추출적 요약(extractive summarization)합니다.

    TF 기반으로 문장의 중요도를 계산하여 상위 문장을 선택합니다.
    외부 API 없이 동작합니다.
    """
    if not text or not text.strip():
        return ""

    # 문장 분리
    sentences = _split_sentences(text)
    if len(sentences) <= max_sentences:
        return "\n".join(sentences)

    # 단어 빈도 계산 (불용어 제거)
    words = _tokenize(text)
    word_freq = Counter(words)

    # 상위 빈도 단어로 정규화
    if not word_freq:
        return "\n".join(sentences[:max_sentences])
    max_freq = max(word_freq.values())
    for word in word_freq:
        word_freq[word] /= max_freq

    # 문장별 점수 계산
    sentence_scores = []
    for i, sent in enumerate(sentences):
        sent_words = _tokenize(sent)
        if not sent_words:
            sentence_scores.append((i, 0.0))
            continue
        score = sum(word_freq.get(w, 0) for w in sent_words) / len(sent_words)
        # 앞쪽 문장에 가산점 (위치 가중치)
        position_weight = 1.0 + (0.5 * (1 - i / len(sentences)))
        score *= position_weight
        sentence_scores.append((i, score))

    # 상위 문장 선택 (원래 순서 유지)
    top_indices = sorted(
        sorted(sentence_scores, key=lambda x: x[1], reverse=True)[:max_sentences],
        key=lambda x: x[0],
    )
    return "\n".join(sentences[i] for i, _ in top_indices)


def generate_report_summary(report: dict, max_sentences: int = 10) -> dict:
    """하나의 리포트에 대한 요약을 생성합니다.

    Args:
        report: {"title": str, "url": str, "files": [str], "content": str}
        max_sentences: 요약 최대 문장 수

    Returns:
        {"title": str, "url": str, "summary": str, "source": str}
    """
    # 본문 텍스트가 있으면 우선 사용
    if report.get("content"):
        summary = summarize_text(report["content"], max_sentences)
        return {
            "title": report["title"],
            "url": report["url"],
            "summary": summary,
            "source": "본문 텍스트",
        }

    # 첨부파일에서 텍스트 추출 후 요약
    for filepath in report.get("files", []):
        text = extract_text_from_file(filepath)
        if text.strip():
            summary = summarize_text(text, max_sentences)
            return {
                "title": report["title"],
                "url": report["url"],
                "summary": summary,
                "source": os.path.basename(filepath),
            }

    return {
        "title": report["title"],
        "url": report["url"],
        "summary": "(요약할 텍스트를 추출하지 못했습니다)",
        "source": "없음",
    }


def save_summaries(summaries: list[dict], output_path: str) -> str:
    """요약 결과를 마크다운 파일로 저장합니다.

    Returns:
        저장된 파일 경로.
    """
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    lines = ["# 리포트 요약\n"]

    for i, s in enumerate(summaries, 1):
        lines.append(f"## {i}. {s['title']}\n")
        lines.append(f"- **URL**: {s['url']}")
        lines.append(f"- **출처**: {s['source']}\n")
        lines.append("### 요약\n")
        lines.append(s["summary"])
        lines.append("\n---\n")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    logger.info("요약 저장 완료: %s", output_path)
    return output_path


def _split_sentences(text: str) -> list[str]:
    """텍스트를 문장 단위로 분리합니다 (한국어/영어 대응)."""
    # 줄바꿈 기준 먼저 분리 후, 마침표/물음표/느낌표로 재분리
    raw_lines = text.split("\n")
    sentences = []
    for line in raw_lines:
        line = line.strip()
        if not line:
            continue
        # 한국어 문장 종결 패턴: 다/요/음/임/함 + 마침표
        parts = re.split(r"(?<=[.!?。])\s+", line)
        for part in parts:
            part = part.strip()
            if len(part) > 10:  # 너무 짧은 조각은 무시
                sentences.append(part)
    return sentences


def _tokenize(text: str) -> list[str]:
    """간단한 토크나이저: 한글/영문 단어를 추출합니다."""
    # 한글 2글자 이상 또는 영문 3글자 이상 단어 추출
    words = re.findall(r"[가-힣]{2,}|[a-zA-Z]{3,}", text.lower())
    # 간단한 한국어 불용어
    stopwords = {
        "있는", "하는", "되는", "것은", "하고", "있다", "것이", "되어",
        "하여", "있는", "대한", "것을", "위한", "통해", "따라", "이를",
        "the", "and", "for", "that", "this", "with", "from", "are",
    }
    return [w for w in words if w not in stopwords]
