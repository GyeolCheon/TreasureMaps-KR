# 구현 계획 — 보물지도 파인더 (KR)

## 0. 목표 한 줄
보물지도를 해독했을 때 나오는 그림을 보고, **어느 발굴 지점인지 빠르게 식별**.
전 확장팩 보물지도 티어의 발굴 지점을 게임 지도 위에 그림 썸네일과 함께 카탈로그화.

## 1. 접근 (확정)
- **형태**: 인터랙티브 지도 카탈로그 (정적 사이트). 자동 이미지 인식 ❌ → 그림 썸네일
  눈매칭이 더 빠르고 견고. 이미지 드래그 매칭은 phase 4 선택 사항.
- **스택**: garlandbell-kr 답습 — Python 빌드 파이프라인(`tools/`) + 정적 사이트(`docs/`)
  GitHub Pages 배포, PWA, 한국어 우선 + 영어`*` 폴백.
- **수록 범위**: 전 확장팩 (신생 2.x ~ 황금 7.x).

## 2. 데이터 모델 (XIVAPI v2 — 검증 완료)
전 데이터가 XIVAPI v2 하나로 닫힘. **로컬 게임 클라/SaintCoinach 추출 불필요.**
재현 가능한 검증 스크립트: [`tools/probe_sources.py`](tools/probe_sources.py)

```
TreasureHuntRank (티어)
  ├─ ItemName        → Item.Name   (지도 아이템명, 예: "Timeworn Br'aaxskin Map")
  ├─ Icon            → ui/icon/.../*.tex (지도 아이템 아이콘)
  └─ TreasureHuntTexture (int)      → 발굴 위치 그림 텍스처 인덱스

TreasureSpot (발굴 지점, subrow 시트)  ── (row_id, subrow_id) = 지점 1개
  └─ Location        → Level
                         ├─ X, Y, Z (월드 좌표; 맵은 X·Z 사용, Y=고도)
                         └─ Map
                              ├─ PlaceName    → 지역명
                              ├─ TerritoryType
                              ├─ SizeFactor   (좌표 변환 스케일)
                              └─ OffsetX/Y
```

### 좌표 변환 공식 (검증됨)
`Level.X/Z` (월드) → 인게임 맵 좌표:
```python
def to_map_coord(value, size_factor, offset=0):
    c = size_factor / 100.0
    return (41.0 / c) * (((value + offset) * c + 1024.0) / 2048.0) + 1.0
# 검증: TreasureSpot/1 → X=364.93, Z=60.06, SF=100 → 약 (28.8, 22.7)
```

### phase 1 스파이크 결과 (probe_sources.py 로 검증)
1. ✅ **티어 ↔ 발굴지점 연결**: `TreasureSpot.row_id` == `TreasureHuntRank.row_id`.
   그룹(0~31) 32개 = 전 티어. 그룹당 8~64개 subrow = 발굴 지점. **페이지네이션 필수**
   (XIVAPI v2 페이지 500행 한계 → `after` 커서로 순회). 총 ~1,200 지점.
2. ✅ **확장팩 분류**: 그룹 row_id 순서 = 확장팩 순서. 검증된 매핑:
   | 그룹 | 확장팩 | 대표 지역 |
   |---|---|---|
   | 1–8 | 신생(ARR) | 흑의 삼림·다날란·라노시아 |
   | 9–11 | 창천(HW) | 쿠르잠·드라바니아 |
   | 12–16 | 홍련(SB) | 아짐 대초원·길라바니아 |
   | 17–20 | 칠흑(ShB) | 암 아랭·일 메그·코르시아 |
   | 21–26 | 효월(EW) | 가레마르드·라비린토스·엘피스 |
   | 27–31 | 황금(DT) | 유산이 잠든 곳·코자마우카·리빙 메모리 |
   (8/34/48개 등 그룹 크기 차 → 일반 지도 vs 특수 지도(엘피스/리빙메모리 8개) 구분 가능)
3. ⚠️ **지점별 그림 이미지 (유일한 잔여 항목)**: `TreasureHuntTexture`는 계절/특수
   지도용 문자열(`TreasureMap_seasonal`)이라 **지점별 그림 출처가 아님.** 해독 시 뜨는
   ~1,200장의 그림 텍스처는 별도 추적 필요(텍스처 추출 가능성). **단, 카탈로그 핵심은
   정확한 좌표 마커라 그림 없이도 완성됨** — 그림은 눈매칭용 부가 요소.

## 3. 파이프라인 (`tools/build_treasure_data.py`)
```
XIVAPI v2 (TreasureHuntRank + TreasureSpot)
   → 티어별 발굴지점 = {tier, expansion, placeName, mapId, coords{x,y}, textureUrl}
   → datamining-ko 로 placeName·itemName 한국어 매칭 (없으면 영어 + '*')
   → docs/db/treasures.min.js (또는 .json)
   → 그림 텍스처·지도 타일·아이콘 다운로드 → docs/files/maps, docs/files/icons
```
garlandbell 규칙 계승: **신규만 병합, 기존 큐레이션 보존**, 2-패스 번역.

## 4. 사이트 (`docs/`)
- `index.html` + 가벼운 JS. 지도 렌더: 게임 맵 이미지 위에 좌표 마커
  (Leaflet 또는 자체 캔버스 — garlandbell은 자체 구현이라 그쪽 답습 검토).
- UX: 티어 선택 → 지역 그룹 → 발굴지점 카드(그림 썸네일 + 좌표) → 클릭 시 지도 마커.
- 다크/라이트 테마, PWA(manifest + service-worker) — garlandbell 자산 재사용.

## 5. 로드맵 (phase)
| # | 단계 | 산출물 | 상태 |
|---|---|---|---|
| 1 | **데이터 스파이크** | 미해결 3항목 확정 (`probe_sources.py`) | ✅ 완료 |
| 2 | **파이프라인** | `build_treasure_data.py` → `docs/db/treasures.json` (26티어/965지점, KO 100%) | ✅ 완료 |
| 3 | **사이트 MVP** | 티어 카탈로그 + 지역별 좌표 + 딥링크 + 좌표복사 (`docs/`), 헤드리스 검증 | ✅ 완료 |
| 3b | **지도 마커** | 게임 맵 타일(XIVAPI jpg) + 좌표 위 번호 마커, 마커↔목록 연동, 호버 돋보기(2.6x) | ✅ 완료 |
| 4 | (선택) **이미지 매칭** | 클라이언트 perceptual hash — 그림 드래그 → 최근접 지점 | ⬜ 보류 |
| 5 | **배포** | GitHub Pages, LICENSE 본 프로젝트용 정리, README/CREDITS 마감 | ⬜ (GitHub 생성 후) |

### 데이터 QA 항목 (배포 전 확인)
- **일반 vs 특수/단종 지도 구분**: `TreasureHuntRank`에 일반 농사 지도 외에 섞여 있음 —
  rank6 수수께끼의 지도, rank7 1등급 숨겨진 지도(포탈 던전용), rank8 **손씨 왕조 시대의
  지도(2015 꼬마 아가씨의 날 이벤트·단종)**, rank16/20/25/26 특N등급(특수). →
  "일반 보물지도만" 필터 또는 별도 표시(배지) 필요. 단종 아이템은 숨기는 게 나을 수도.
- **단일지역 8지점 티어**: rank24 Ophiotauroskin(엘피스), rank30 Gargantuaskin(리빙메모리),
  rank26 특4등급(엘피스). 특수 던전행 지도로 추정되나, 일반 티어 좌표가 맞는지
  알려진 소스(Teamcraft/위키)와 1건 대조 필요.
- `TreasureSpot.row_id` ↔ `TreasureHuntRank.row_id` 1:1 가정 — 23/26 티어는 지역
  정합성으로 검증됨. 위 3건만 재확인.

## 6. 로컬 실행
```bash
python tools/build_treasure_data.py        # 데이터 빌드 → docs/db/treasures.json
cd docs && python -m http.server 8777      # http://127.0.0.1:8777/
```
딥링크: `#tier-<rank_id>` (예: `#tier-28` = Br'aaxskin).
