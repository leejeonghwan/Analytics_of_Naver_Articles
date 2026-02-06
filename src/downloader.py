"""리포트 다운로드 모듈.

웹사이트에서 최신 리포트 링크를 탐색하고 파일을 다운로드합니다.
"""

import logging
import os
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
}


def fetch_page(url: str, timeout: int = 30) -> BeautifulSoup | None:
    """URL에서 HTML을 가져와 BeautifulSoup 객체로 반환합니다."""
    try:
        resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding
        return BeautifulSoup(resp.text, "lxml")
    except requests.RequestException as e:
        logger.error("페이지 로드 실패 [%s]: %s", url, e)
        return None


def find_report_links(
    soup: BeautifulSoup,
    link_selector: str,
    base_url: str,
    max_reports: int = 5,
) -> list[dict]:
    """목록 페이지에서 리포트 링크를 추출합니다.

    Returns:
        [{"title": "...", "url": "..."}, ...]
    """
    links = []
    elements = soup.select(link_selector)
    for el in elements[:max_reports]:
        href = el.get("href", "")
        if not href:
            continue
        title = el.get_text(strip=True) or "제목 없음"
        full_url = urljoin(base_url, href) if not href.startswith("http") else href
        links.append({"title": title, "url": full_url})
    return links


def find_attachments(
    detail_url: str,
    attachment_selector: str,
    base_url: str,
    allowed_extensions: list[str],
) -> list[dict]:
    """상세 페이지에서 첨부파일 링크를 추출합니다.

    Returns:
        [{"filename": "...", "url": "..."}, ...]
    """
    soup = fetch_page(detail_url)
    if soup is None:
        return []

    attachments = []
    for el in soup.select(attachment_selector):
        href = el.get("href", "")
        if not href:
            continue
        full_url = urljoin(base_url, href) if not href.startswith("http") else href
        filename = el.get_text(strip=True) or _filename_from_url(full_url)
        if allowed_extensions and not any(
            filename.lower().endswith(ext) for ext in allowed_extensions
        ):
            continue
        attachments.append({"filename": _sanitize_filename(filename), "url": full_url})
    return attachments


def extract_article_content(detail_url: str, content_selector: str) -> str:
    """상세 페이지에서 기사/리포트 본문 텍스트를 추출합니다."""
    soup = fetch_page(detail_url)
    if soup is None:
        return ""
    content_el = soup.select_one(content_selector)
    if content_el is None:
        logger.warning("본문 영역을 찾을 수 없습니다: %s", detail_url)
        return ""
    return content_el.get_text("\n", strip=True)


def download_file(url: str, dest_dir: str, filename: str | None = None) -> str | None:
    """파일을 다운로드하여 dest_dir에 저장합니다.

    Returns:
        저장된 파일 경로 또는 실패 시 None.
    """
    os.makedirs(dest_dir, exist_ok=True)
    if filename is None:
        filename = _filename_from_url(url)
    filepath = os.path.join(dest_dir, _sanitize_filename(filename))

    try:
        resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=60, stream=True)
        resp.raise_for_status()
        with open(filepath, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
        logger.info("다운로드 완료: %s", filepath)
        return filepath
    except requests.RequestException as e:
        logger.error("다운로드 실패 [%s]: %s", url, e)
        return None


def process_site(site_config: dict, download_dir: str) -> list[dict]:
    """하나의 사이트 설정을 처리하여 리포트를 다운로드합니다.

    Returns:
        처리된 리포트 정보 리스트:
        [{"title": str, "url": str, "files": [str], "content": str}, ...]
    """
    name = site_config["name"]
    logger.info("=== [%s] 처리 시작 ===", name)

    soup = fetch_page(site_config["url"])
    if soup is None:
        return []

    base_url = site_config.get("base_url", "")
    reports = find_report_links(
        soup,
        site_config["link_selector"],
        base_url,
        site_config.get("max_reports", 5),
    )
    logger.info("[%s] %d개의 리포트 링크 발견", name, len(reports))

    site_dir = os.path.join(download_dir, _sanitize_filename(name))
    results = []

    for report in reports:
        result = {
            "title": report["title"],
            "url": report["url"],
            "files": [],
            "content": "",
        }

        # 첨부파일 다운로드
        if site_config.get("download_attachments"):
            selector = site_config.get("attachment_selector", "")
            allowed_ext = site_config.get("allowed_extensions", [])
            if selector:
                attachments = find_attachments(
                    report["url"], selector, base_url, allowed_ext
                )
                for att in attachments:
                    filepath = download_file(att["url"], site_dir, att["filename"])
                    if filepath:
                        result["files"].append(filepath)

        # 본문 텍스트 추출
        content_selector = site_config.get("content_selector", "")
        if content_selector:
            result["content"] = extract_article_content(
                report["url"], content_selector
            )

        results.append(result)
        time.sleep(1)  # 요청 간 딜레이

    logger.info("[%s] 처리 완료: %d개 리포트", name, len(results))
    return results


def _filename_from_url(url: str) -> str:
    """URL에서 파일명을 추출합니다."""
    parsed = urlparse(url)
    filename = os.path.basename(parsed.path)
    if not filename:
        filename = "download"
    return filename


def _sanitize_filename(name: str) -> str:
    """파일명에서 사용 불가능한 문자를 제거합니다."""
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    name = name.strip(". ")
    return name[:200] if name else "unnamed"
