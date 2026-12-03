# KEYWORD DATA CENTER V1.0.1
한국어 공개 검색 신호 수집기. Google Trends RSS, 제한된 공개 Google 자동완성, Google News RSS. 뉴스와 검색어는 별도 저장. 정확한 검색량·CPC·순위가 아니며 개인 정보와 API 키를 저장하지 않습니다.

## 자동 실행
GitHub Actions: 첫 소스 push, 수동 실행, 매일 한국시간 06:17 / 14:17(지연 가능). 표준 공개 저장소 러너. 외부 접근이 제한되면 우회하지 않으며 수집 실패는 별도 기록합니다. 자동완성은 비공식 경로라 차단 가능성이 있습니다.

## 데이터
- data/last-attempt.json: 이번 실제 실행 상태 및 출처별 결과
- data/latest.json: 마지막 성공한 실제 키워드 데이터(뉴스만 수집되거나 실패 시 보존)
- data/keywords.csv: 최신 정상 키워드 요약
- data/history.json: 최근 90일 일자별 키워드 출현 기록(검색량 아님)
- 건강 카테고리는 별도 분류, 분류되지 않은 급상승어는 후속 조사 필요.

## 확인
python3 -m unittest discover -s tests -v
python3 inspect_data.py --file data/last-attempt.json
실제 생성된 자료만 게시합니다. BLOG STUDIO AI는 최신 날짜와 수집 상태를 검증하고 경쟁 콘텐츠와 공식 자료를 추가 조사해야 합니다. 오래된 자료를 최신으로 사용하지 않습니다. 저장소에는 공개 데이터만 둡니다.
