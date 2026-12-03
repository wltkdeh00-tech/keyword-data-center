# Blog Data Center 1.1.0
기존 collect.py / data/latest.json 및 예약 수집 유지. 별도 blog-center.yml은 06:37 / 14:37 KST 예약(실제 실행 지연 가능).
- data/blog/manifest.json: 최신 실행의 모듈별 결과.
- posts: 공개 sitemap/RSS의 게시글 URL 및 순환 메타데이터 조사(회당 18개, 예약/비공개 미포함).
- expanded-keywords: 기존 관찰 키워드에서 분야당 최대 1개 seed를 순환해 자동완성 확장.
- official: 한국은행 보도자료/주간보도계획, 미 연준 통화정책 RSS.
- calendar: BLS/BEA 공식 ICS 향후 60일 일정; 가능한 경우 한국시간, 날짜만 있는 자료는 원천 날짜.
- news-groups: 뉴스 제목 유사도 기반 묶음, 동일 사건 자동 확정 아님.
- site-audit: 부자의 로드맵/숫자생활/파일생활 공개 HTTP, robots, sitemap, ads, 기본 메타, 일부 내부 링크 확인. 실제 색인/애드센스 판단 아님.
각 모듈 -attempt.json은 최신 시도, 정상 관측 시 name.json 갱신, 실패하면 이전 정상 데이터 보존. 일부 출처 실패도 기록. 수집 성공 여부와 실제 사용은 별도 검증. 자동완성은 비공식 방식이며 차단 시 우회하지 않음. RSS/ICS는 공식 공개 제공 주소만 이용. 공개 저장소에 개인 데이터 및 인증정보를 저장하지 않음. 기존 블로그 및 플러그인은 수정하지 않음. 경제 일정과 건강 정보는 발행 전에 공식 자료를 직접 재검증.
