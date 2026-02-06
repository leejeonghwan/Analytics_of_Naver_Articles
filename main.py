#!/usr/bin/env python3
"""리포트 자동 다운로드 및 요약 도구.

config.yaml에 정의된 웹사이트에서 최신 리포트를 찾아 다운로드하고,
텍스트를 추출하여 요약본을 생성합니다.

사용법:
    python main.py                      # 전체 사이트 처리
    python main.py --site "네이버 경제 뉴스"  # 특정 사이트만 처리
    python main.py --config my_config.yaml  # 다른 설정 파일 사용
    python main.py --list                # 설정된 사이트 목록 확인
"""

import argparse
import logging
import os
import sys
from datetime import datetime

import yaml

from src.downloader import process_site
from src.summarizer import generate_report_summary, save_summaries


def load_config(config_path: str) -> dict:
    """YAML 설정 파일을 로드합니다."""
    if not os.path.exists(config_path):
        print(f"오류: 설정 파일을 찾을 수 없습니다: {config_path}")
        sys.exit(1)
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def setup_logging(verbose: bool = False) -> None:
    """로깅을 설정합니다."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def main():
    parser = argparse.ArgumentParser(
        description="웹사이트에서 최신 리포트를 다운로드하고 요약합니다."
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="설정 파일 경로 (기본값: config.yaml)",
    )
    parser.add_argument(
        "--site",
        help="처리할 특정 사이트 이름 (설정 파일의 name 필드)",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        dest="list_sites",
        help="설정된 사이트 목록을 출력합니다",
    )
    parser.add_argument(
        "--max-sentences",
        type=int,
        help="요약 최대 문장 수 (설정 파일의 값을 덮어씀)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="상세 로그를 출력합니다",
    )
    args = parser.parse_args()

    setup_logging(args.verbose)
    logger = logging.getLogger(__name__)

    config = load_config(args.config)
    sites = config.get("sites", [])

    if args.list_sites:
        print("설정된 사이트 목록:")
        for i, site in enumerate(sites, 1):
            print(f"  {i}. {site['name']} - {site['url']}")
        return

    if not sites:
        print("오류: 설정 파일에 사이트가 정의되지 않았습니다.")
        sys.exit(1)

    # 특정 사이트만 필터링
    if args.site:
        sites = [s for s in sites if args.site in s["name"]]
        if not sites:
            print(f"오류: '{args.site}'에 해당하는 사이트를 찾을 수 없습니다.")
            sys.exit(1)

    download_dir = config.get("download_dir", "./downloads")
    summary_dir = config.get("summary_dir", "./summaries")
    max_sentences = args.max_sentences or config.get("summary_max_sentences", 10)

    all_summaries = []

    for site_config in sites:
        logger.info("사이트 처리 중: %s", site_config["name"])

        # 리포트 다운로드/텍스트 추출
        reports = process_site(site_config, download_dir)

        # 요약 생성
        for report in reports:
            summary = generate_report_summary(report, max_sentences)
            all_summaries.append(summary)
            logger.info("  요약 완료: %s", summary["title"][:50])

    if all_summaries:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(summary_dir, f"summary_{timestamp}.md")
        save_summaries(all_summaries, output_path)
        print(f"\n완료! {len(all_summaries)}개 리포트 요약이 저장되었습니다.")
        print(f"  요약 파일: {output_path}")
        print(f"  다운로드: {download_dir}/")
    else:
        print("\n처리된 리포트가 없습니다. 설정을 확인해주세요.")


if __name__ == "__main__":
    main()
