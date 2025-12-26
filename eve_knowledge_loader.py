# -*- coding: utf-8 -*-
"""
이브온라인 지식 베이스 로더
- JSON 파일에서 지식 로드
- 키워드 매칭으로 관련 정보 추출
- 프롬프트에 주입할 컨텍스트 생성
"""

import json
import os
import re
from typing import Optional

# config.py에서 경로 로드 (없으면 기본값)
try:
    from config import KNOWLEDGE_BASE_PATH
except ImportError:
    KNOWLEDGE_BASE_PATH = os.getenv("KNOWLEDGE_BASE_PATH", "eve_knowledge")

# 디시인사이드 데이터 파일
DCINSIDE_DATA_FILE = os.path.join(KNOWLEDGE_BASE_PATH, "dcinside_titles.json")

# 카테고리별 키워드 매핑
CATEGORY_KEYWORDS = {
    "ships": [
        # 함급
        "프리깃", "디스트로이어", "크루저", "배틀크루저", "배틀쉽", "캐피탈",
        "frigate", "destroyer", "cruiser", "battlecruiser", "battleship",
        # 팩션
        "아마르", "칼다리", "갈란테", "민마타", "트리글라비안",
        "amarr", "caldari", "gallente", "minmatar",
        # 일반
        "함선", "배", "쉽", "ship", "hull", "독트린",
        # 특정 함선 (자주 언급되는)
        "이슈", "엑제", "페록스", "바거", "프로퍼시", "비질",
        "이슈타", "기라", "길라", "벡서", "오멘", "토멘터",
        "하빈저", "하피", "커맨드쉽", "마라우더", "드레드", "캐리어", "타이탄"
    ],
    "modules": [
        # 피팅 관련
        "피팅", "핏", "fit", "모듈", "장비",
        # 무기
        "레이저", "하이브리드", "프로젝타일", "미사일", "드론", "터렛",
        # 방어
        "쉴드", "아머", "탱킹", "탱크", "리페어", "버퍼", "액티브",
        "익스텐더", "부스터", "하드너", "플레이트",
        # 추진
        "애버", "mwd", "mjd", "프롭", "애프터버너",
        # 전자전
        "스크램", "포인트", "웹", "뉴트", "ecm", "댐프", "이워"
    ],
    "terms": [
        # 약어들
        "뜻", "의미", "약자", "약어", "머야", "뭐야", "무슨",
        "cfi", "tfi", "sfi", "vni", "ehp", "dps", "isk", "sp",
        # 지역
        "널섹", "로우섹", "하이섹", "웜홀", "null", "low", "high", "wh",
        # 일반 용어
        "플릿", "콥", "얼라", "소버", "버블", "갱킹", "블랍"
    ],
    "mechanics": [
        # 시스템
        "메카닉", "시스템", "규칙", "방법", "어떻게",
        # PVP
        "pvp", "피킥", "태클", "킬", "솔로", "플릿전", "교전",
        # PVE
        "pve", "랫팅", "미션", "어비셜", "인커전", "탐사",
        # 경제
        "마켓", "거래", "산업", "제조", "채광", "마이닝"
    ],
    "corps": [
        "니수와", "nisuwa", "콥", "얼라", "길드",
        "군스웜", "판호", "호드", "테스트", "한국"
    ]
}


class EveKnowledgeLoader:
    """이브온라인 지식 베이스 로더"""

    def __init__(self, base_path: str = KNOWLEDGE_BASE_PATH):
        self.base_path = base_path
        self.knowledge = {}
        self.dcinside_data = {}
        self.load_all()

    def load_all(self):
        """모든 지식 파일 로드"""
        files = ["ships", "modules", "terms", "mechanics", "corps"]
        for name in files:
            filepath = os.path.join(self.base_path, f"{name}.json")
            if os.path.exists(filepath):
                try:
                    with open(filepath, "r", encoding="utf-8") as f:
                        self.knowledge[name] = json.load(f)
                    print(f"[지식 로드] {name}.json 로드 완료")
                except Exception as e:
                    print(f"[지식 로드 실패] {name}.json: {e}")
                    self.knowledge[name] = {}

        # 디시인사이드 데이터 로드
        if os.path.exists(DCINSIDE_DATA_FILE):
            try:
                with open(DCINSIDE_DATA_FILE, "r", encoding="utf-8") as f:
                    self.dcinside_data = json.load(f)
                total = self.dcinside_data.get("_meta", {}).get("total_posts", 0)
                print(f"[지식 로드] 디시인사이드 데이터 로드 완료 ({total}개 글)")
            except Exception as e:
                print(f"[지식 로드 실패] 디시인사이드 데이터: {e}")

    def detect_categories(self, message: str) -> list:
        """메시지에서 관련 카테고리 감지"""
        message_lower = message.lower()
        detected = []

        for category, keywords in CATEGORY_KEYWORDS.items():
            for keyword in keywords:
                if keyword.lower() in message_lower:
                    if category not in detected:
                        detected.append(category)
                    break

        return detected

    def get_context(self, message: str, max_tokens: int = 2000) -> Optional[str]:
        """
        메시지에 관련된 이브온라인 지식 컨텍스트 생성
        
        Args:
            message: 사용자 메시지
            max_tokens: 최대 컨텍스트 길이 (대략적인 글자 수)
        
        Returns:
            프롬프트에 주입할 컨텍스트 문자열 (관련 없으면 None)
        """
        categories = self.detect_categories(message)

        if not categories:
            return None

        context_parts = ["[이브온라인 관련 정보]"]

        for category in categories:
            if category not in self.knowledge:
                continue

            data = self.knowledge[category]

            if category == "ships":
                context_parts.append(self._format_ships_context(data, message))
            elif category == "modules":
                context_parts.append(self._format_modules_context(data, message))
            elif category == "terms":
                context_parts.append(self._format_terms_context(data, message))
            elif category == "mechanics":
                context_parts.append(self._format_mechanics_context(data, message))
            elif category == "corps":
                context_parts.append(self._format_corps_context(data, message))

        # 디시인사이드 커뮤니티 트렌드 추가
        dc_context = self._get_dcinside_context(message)
        if dc_context:
            context_parts.append(dc_context)

        context = "\n".join(context_parts)

        # 길이 제한
        if len(context) > max_tokens:
            context = context[:max_tokens] + "..."

        return context

    def _get_dcinside_context(self, message: str) -> Optional[str]:
        """디시인사이드 데이터에서 관련 컨텍스트 추출"""
        if not self.dcinside_data:
            return None

        keywords = self.dcinside_data.get("keywords", {})
        message_lower = message.lower()

        matched_keywords = []
        sample_titles = []

        for keyword, data in keywords.items():
            if keyword.lower() in message_lower:
                matched_keywords.append(f"{keyword}({data['count']}회)")
                # 샘플 제목 추가 (최대 2개)
                for title in data.get("sample_titles", [])[:2]:
                    if title not in sample_titles:
                        sample_titles.append(title)

        if not matched_keywords:
            return None

        parts = ["## 커뮤니티 트렌드 (디시 이브갤)"]
        parts.append(f"관련 키워드: {', '.join(matched_keywords[:5])}")

        if sample_titles:
            parts.append("관련 글 예시:")
            for title in sample_titles[:3]:
                parts.append(f"  - {title}")

        return "\n".join(parts)

    def _format_ships_context(self, data: dict, message: str) -> str:
        """함선 관련 컨텍스트 포맷"""
        parts = ["## 함선 정보"]

        # 카테고리 정보
        if "categories" in data:
            for key, info in data["categories"].items():
                if key in message.lower() or info.get("name_kr", "").lower() in message.lower():
                    parts.append(f"- {info['name_kr']}: {info['description']}")

        # 팩션 정보
        if "factions" in data:
            for key, info in data["factions"].items():
                if key in message.lower() or info.get("name", "").lower() in message.lower():
                    parts.append(f"- {info['name']}: {info.get('traits', info.get('description', ''))}")

        if len(parts) == 1:
            # 특정 매칭 없으면 일반 정보
            parts.append("(함선 관련 질문 - 함급/팩션 참고)")

        return "\n".join(parts)

    def _format_modules_context(self, data: dict, message: str) -> str:
        """모듈 관련 컨텍스트 포맷"""
        parts = ["## 모듈/피팅 정보"]

        # 피팅 용어
        if "fitting_terms" in data:
            for term, desc in data["fitting_terms"].items():
                if term.lower() in message.lower():
                    parts.append(f"- {term}: {desc}")

        # 카테고리별 정보
        if "categories" in data:
            for cat_key, cat_info in data["categories"].items():
                cat_name = cat_info.get("name_kr", cat_key)
                if cat_key in message.lower() or cat_name in message.lower():
                    parts.append(f"- {cat_name} 관련 모듈")
                    if "types" in cat_info:
                        for type_key, type_info in cat_info["types"].items():
                            if isinstance(type_info, str):
                                parts.append(f"  - {type_info}")
                            elif isinstance(type_info, dict):
                                parts.append(f"  - {type_info.get('description', '')}")

        if len(parts) == 1:
            parts.append("(모듈/피팅 관련 질문)")

        return "\n".join(parts)

    def _format_terms_context(self, data: dict, message: str) -> str:
        """용어 관련 컨텍스트 포맷"""
        parts = ["## 이브온라인 용어"]

        message_lower = message.lower()

        # 약어 매칭
        if "abbreviations" in data:
            for abbr, meaning in data["abbreviations"].items():
                if abbr.lower() in message_lower:
                    parts.append(f"- {abbr}: {meaning}")

        # 슬랭 매칭
        if "slang" in data:
            for term, meaning in data["slang"].items():
                if term in message:
                    parts.append(f"- {term}: {meaning}")

        # 전투 용어
        if "combat_terms" in data:
            for term, meaning in data["combat_terms"].items():
                if term in message:
                    parts.append(f"- {term}: {meaning}")

        if len(parts) == 1:
            parts.append("(용어 관련 질문 - 약어/슬랭 사전 참고)")

        return "\n".join(parts)

    def _format_mechanics_context(self, data: dict, message: str) -> str:
        """메카닉 관련 컨텍스트 포맷"""
        parts = ["## 게임 메카닉"]

        message_lower = message.lower()

        # 보안 지역
        if "security_status" in data:
            for region, info in data["security_status"].items():
                if region in message_lower or info.get("range", "") in message:
                    parts.append(f"- {region}: {info['description']}")

        # PVP/PVE
        if "pvp" in message_lower and "pvp_basics" in data:
            parts.append("- PVP 기본: 태클 → 웹 → 데미지")
        if "pve" in message_lower and "pve_content" in data:
            for content, desc in data["pve_content"].items():
                parts.append(f"- {content}: {desc}")

        if len(parts) == 1:
            parts.append("(메카닉 관련 질문)")

        return "\n".join(parts)

    def _format_corps_context(self, data: dict, message: str) -> str:
        """콥 관련 컨텍스트 포맷"""
        parts = ["## 콥/얼라이언스"]

        # 니수와 카르텔
        if "nisuwa_cartel" in data:
            nc = data["nisuwa_cartel"]
            parts.append(f"- {nc['name']}: {nc['description']}")
            parts.append(f"  활동: {', '.join(nc['activities'])}")

        if len(parts) == 1:
            parts.append("(콥/커뮤니티 관련)")

        return "\n".join(parts)

    def is_eve_related(self, message: str) -> bool:
        """메시지가 이브온라인 관련인지 판단"""
        return len(self.detect_categories(message)) > 0


# 싱글톤 인스턴스
_loader_instance = None


def get_eve_knowledge_loader() -> EveKnowledgeLoader:
    """이브 지식 로더 인스턴스 반환 (싱글톤)"""
    global _loader_instance
    if _loader_instance is None:
        _loader_instance = EveKnowledgeLoader()
    return _loader_instance


def get_eve_context(message: str) -> Optional[str]:
    """메시지에 대한 이브 컨텍스트 반환 (편의 함수)"""
    loader = get_eve_knowledge_loader()
    return loader.get_context(message)


# 테스트용
if __name__ == "__main__":
    loader = EveKnowledgeLoader()

    test_messages = [
        "유리야 네이비 이슈 피팅 어떻게 해?",
        "cfi가 뭐야?",
        "쉴드 탱킹이랑 아머 탱킹 차이가 뭐야",
        "널섹에서 랫팅하려면 뭐가 필요해?",
        "니수와 카르텔은 뭐하는 콥이야?",
        "오늘 뭐먹지?",  # 이브 관련 아님
    ]

    for msg in test_messages:
        print(f"\n{'='*50}")
        print(f"메시지: {msg}")
        categories = loader.detect_categories(msg)
        print(f"감지된 카테고리: {categories}")
        context = loader.get_context(msg)
        if context:
            print(f"컨텍스트:\n{context}")
        else:
            print("(이브 관련 아님)")

