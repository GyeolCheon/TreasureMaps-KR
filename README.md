# 보물지도 파인더 (FFXIV Treasure Maps — KR)

파이널판타지14 한국 서버용 **보물지도(Timeworn Map) 발굴 지점 카탈로그**.
지도를 해독했을 때 나오는 그림이 *어느 지점*인지 빠르게 찾도록, 티어별 발굴
지점을 게임 지도 위에 그림 썸네일과 함께 보여주는 가벼운 단일 목적 도구입니다.

[갈론드 벨(KR)](../garlandbell-kr)과 같은 철학 — 올인원 툴이 부담스러운 분을 위한
가볍고 정적인 팬 도구. 전 확장팩(신생~황금) 보물지도를 수록합니다.

> 🚧 개발 중. 진행 계획은 [PLAN.md](PLAN.md) 참고.

## 어떻게 쓰나
1. 지도 티어 선택 (예: 황금 — `Br'aaxskin`)
2. 인게임에서 해독한 지도 그림을, 사이트의 발굴 지점 썸네일과 눈으로 매칭
3. 매칭된 지점 클릭 → 지역·정확한 발굴 좌표 표시

## 데이터 출처
전부 공개 데이터마인 소스에서 빌드합니다 (로컬 게임 클라이언트 불필요):

| 데이터 | 소스 |
|---|---|
| 발굴 좌표·티어·그림 | **XIVAPI v2** (`TreasureHuntRank` · `TreasureSpot` · `TreasureHuntTexture`) |
| 한국어 명칭 | **ffxiv-datamining-ko** (`PlaceName`, `Item`) |
| 영어 폴백 | XIVAPI v2 |

## 라이선스
MIT. 게임 데이터·아이콘·지도 그림 © SQUARE ENIX (비영리 팬 사용).
자세한 내용은 [LICENSE](LICENSE), [CREDITS.md](CREDITS.md) 참고.
