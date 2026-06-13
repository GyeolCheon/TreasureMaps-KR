#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_treasure_data.py — 보물지도 발굴지점 데이터 빌드 (phase 2)

흐름:
  XIVAPI v2 TreasureHuntRank (티어) + TreasureSpot (발굴지점, 페이지네이션)
   → 좌표 변환 (Level 월드좌표 → 인게임 맵좌표)
   → 티어↔지점 = row_id 동일, 확장팩 = rank id 범위
   → ffxiv-datamining-ko 로 PlaceName·Item 한국어 매칭 (없으면 영어 + '*')
   → docs/db/treasures.json

사용:
  python tools/build_treasure_data.py
  # 한국어명 로컬 클론 우선(없으면 raw github):
  KO_CSV_DIR=/path/to/ffxiv-datamining-ko/csv python tools/build_treasure_data.py

의존: 표준 라이브러리만. 네트워크 필요.
"""
import csv
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

XIVAPI = "https://v2.xivapi.com/api"
KO_BASE = "https://raw.githubusercontent.com/Ra-Workspace/ffxiv-datamining-ko/master/csv"
KO_CSV_DIR = os.environ.get("KO_CSV_DIR", "")  # 로컬 클론 csv 경로 (우선)
PENDING = "*"  # 한국어 없을 때 임시 영어명 표시

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "db", "treasures.json")

# rank id → 확장팩 (probe_sources.py 로 검증된 그룹 범위)
EXPANSION = {}
for _r in range(1, 9):   EXPANSION[_r] = "신생"
for _r in range(9, 12):  EXPANSION[_r] = "창천"
for _r in range(12, 17): EXPANSION[_r] = "홍련"
for _r in range(17, 21): EXPANSION[_r] = "칠흑"
for _r in range(21, 27): EXPANSION[_r] = "효월"
for _r in range(27, 32): EXPANSION[_r] = "황금"


# ───────── 공용 ─────────
def get(path, retries=4, **params):
    url = f"{XIVAPI}/{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "TreasureMaps-KR/build"})
    last = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.load(r)
        except Exception as e:  # 타임아웃/일시 오류 → 백오프 재시도
            last = e
            wait = 2 ** attempt
            print(f"      …재시도 {attempt + 1}/{retries} ({type(e).__name__}, {wait}s)")
            time.sleep(wait)
    raise last


def dig(obj, *keys, default=None):
    for k in keys:
        if not isinstance(obj, dict):
            return default
        obj = obj.get(k)
    return obj if obj is not None else default


def to_map_coord(value, size_factor, offset=0):
    """Level 월드좌표 → 인게임 맵좌표 (검증됨)."""
    c = (size_factor or 100) / 100.0
    return round((41.0 / c) * (((value + offset) * c + 1024.0) / 2048.0) + 1.0, 1)


def asset_url(tex_path, fmt="png"):
    """ui/.../*.tex → XIVAPI v2 자산 URL."""
    if not tex_path:
        return None
    return f"{XIVAPI}/asset?" + urllib.parse.urlencode({"path": tex_path, "format": fmt})


def map_image_url(map_id_str, fmt="jpg"):
    """Map.Id('x6f1/00') → ui/map/x6f1/00/x6f100_m.tex 자산 URL."""
    if not map_id_str:
        return None
    flat = map_id_str.replace("/", "")
    return asset_url(f"ui/map/{map_id_str}/{flat}_m.tex", fmt)


# ───────── 한국어 CSV (datamining-ko) ─────────
def open_ko_csv(sheet):
    """로컬 KO_CSV_DIR 우선, 없으면 raw github 스트림."""
    if KO_CSV_DIR:
        path = os.path.join(KO_CSV_DIR, f"{sheet}.csv")
        return open(path, encoding="utf-8-sig", newline="")
    url = f"{KO_BASE}/{sheet}.csv"
    req = urllib.request.Request(url, headers={"User-Agent": "TreasureMaps-KR/build"})
    data = urllib.request.urlopen(req, timeout=120).read().decode("utf-8-sig")
    return io.StringIO(data)


def load_ko_names(sheet, want_ids=None):
    """{key: 한국어 Name}. want_ids 주면 그 id만 보존(메모리 절약)."""
    out = {}
    with open_ko_csv(sheet) as fh:
        reader = csv.reader(fh)
        rows = iter(reader)
        next(rows, None)                  # 1행: 컬럼 인덱스 (key,0,1,...)
        names = next(rows, None) or []    # 2행: 컬럼명 (#,Name,...)
        next(rows, None)                  # 3행: 타입
        try:
            name_col = names.index("Name")
        except ValueError:
            name_col = 1
        for row in rows:
            if not row:
                continue
            try:
                key = int(row[0])
            except (ValueError, IndexError):
                continue
            if want_ids is not None and key not in want_ids:
                continue
            val = row[name_col] if name_col < len(row) else ""
            if val:
                out[key] = val
    return out


def ko_or_en(ko_map, key, en):
    """한국어 우선, 없으면 영어 + '*'."""
    ko = ko_map.get(key)
    if ko:
        return ko, False
    return (f"{en}{PENDING}" if en else None), True


# ───────── 수집 ─────────
def fetch_ranks():
    """TreasureHuntRank → {rank_id: {item_id, name_en, icon}}."""
    out = {}
    rows = get("sheet/TreasureHuntRank", fields="ItemName.Name,Icon", limit=80).get("rows", [])
    for row in rows:
        f = row.get("fields", {})
        name_en = dig(f, "ItemName", "fields", "Name")
        if not name_en:
            continue
        out[row["row_id"]] = {
            "item_id": dig(f, "ItemName", "value"),
            "name_en": name_en,
            "icon_path": dig(f, "Icon", "path"),
        }
    return out


def fetch_spots():
    """TreasureSpot 전체(페이지네이션) → {group_id: [spot, ...]}."""
    # after=N 은 row_id N(포함)부터 limit개 반환(subrow 시트). 커서를 페이지 최대
    # row_id로 전진시키고, 새 (row_id,subrow)가 0개면(=최종 그룹 재반복) 종료.
    groups = {}
    maps = {}              # map_id → {id, size_factor, offset_x, offset_y, place_id, zone_en}
    seen = set()
    after = None
    page = 0
    prev_max = -1
    limit = 250
    fields = ("Location.X,Location.Z,Location.Map.Id,Location.Map.SizeFactor,"
              "Location.Map.OffsetX,Location.Map.OffsetY,"
              "Location.Map.PlaceName.Name")
    while page < 80:  # 안전 상한
        params = {"fields": fields, "limit": limit}
        if after is not None:
            params["after"] = after
        rows = get("sheet/TreasureSpot", **params).get("rows", [])
        if not rows:
            break
        page += 1
        new = 0
        page_max = after or 0
        for row in rows:
            rid = row["row_id"]
            page_max = max(page_max, rid)
            key = (rid, row.get("subrow_id", 0))
            if key in seen:
                continue
            seen.add(key)
            new += 1
            loc = dig(row, "fields", "Location", "fields", default={})
            m = dig(loc, "Map", "fields", default={})
            place = dig(loc, "Map", "fields", "PlaceName", default={})
            if not loc:
                continue
            sf = m.get("SizeFactor") or 100
            map_id = dig(loc, "Map", "value")
            if map_id is not None and map_id not in maps:
                maps[map_id] = {
                    "id": m.get("Id"),
                    "size_factor": sf,
                    "offset_x": m.get("OffsetX", 0),
                    "offset_y": m.get("OffsetY", 0),
                    "place_id": place.get("value"),
                    "zone_en": dig(place, "fields", "Name"),
                }
            spot = {
                "place_id": place.get("value"),
                "zone_en": dig(place, "fields", "Name"),
                "map_id": map_id,
                "x": to_map_coord(loc.get("X", 0), sf, m.get("OffsetX", 0)),
                "y": to_map_coord(loc.get("Z", 0), sf, m.get("OffsetY", 0)),
            }
            groups.setdefault(rid, []).append(spot)
        print(f"      page {page} (+{new} new / {len(rows)}, row_id≤{page_max})")
        if new == 0 or page_max <= prev_max:   # 최종 그룹 도달 → 종료
            break
        prev_max = page_max
        after = page_max
    return groups, maps


# ───────── 빌드 ─────────
def main():
    print("[1/4] XIVAPI: 티어 수집…")
    ranks = fetch_ranks()
    print(f"      티어 {len(ranks)}종")

    print("[2/4] XIVAPI: 발굴지점 수집(페이지네이션)…")
    groups, maps = fetch_spots()
    total_spots = sum(len(v) for v in groups.values())
    print(f"      그룹 {len(groups)}개 / 지점 {total_spots}개 / 맵 {len(maps)}종")

    # 한국어명에 필요한 id 수집
    item_ids = {r["item_id"] for r in ranks.values() if r.get("item_id")}
    place_ids = {s["place_id"] for g in groups.values() for s in g if s.get("place_id")}

    print("[3/4] datamining-ko: 한국어명 매칭…")
    src = KO_CSV_DIR or "raw.githubusercontent.com"
    ko_item = load_ko_names("Item", item_ids)
    ko_place = load_ko_names("PlaceName", place_ids)
    print(f"      소스={src} · Item {len(ko_item)}/{len(item_ids)} · "
          f"PlaceName {len(ko_place)}/{len(place_ids)}")

    # 맵 메타 = 지역(KO) + 이미지 URL + 좌표→픽셀 스케일
    maps_out = {}
    for mid, mi in maps.items():
        zone_ko, _ = ko_or_en(ko_place, mi.get("place_id"), mi.get("zone_en"))
        maps_out[mid] = {
            "zone": zone_ko, "zone_en": mi.get("zone_en"),
            "size_factor": mi.get("size_factor", 100),
            "image": map_image_url(mi.get("id")),
        }

    print("[4/4] 조립 + 기록…")
    pending = []
    tiers = []
    for rank_id in sorted(ranks):
        r = ranks[rank_id]
        spots_raw = groups.get(rank_id, [])
        if not spots_raw:
            continue  # 발굴지점 없는 티어(특수/계절) 스킵
        name_ko, miss = ko_or_en(ko_item, r.get("item_id"), r["name_en"])
        if miss:
            pending.append(f"Item:{r.get('item_id')}:{r['name_en']}")
        spots = []
        for s in spots_raw:
            zone_ko, zmiss = ko_or_en(ko_place, s.get("place_id"), s.get("zone_en"))
            if zmiss and s.get("zone_en"):
                pending.append(f"PlaceName:{s.get('place_id')}:{s.get('zone_en')}")
            spots.append({
                "zone": zone_ko, "zone_en": s.get("zone_en"),
                "map_id": s.get("map_id"), "x": s["x"], "y": s["y"],
            })
        # 지역 → 좌표 순으로 정렬
        spots.sort(key=lambda s: (s["zone_en"] or "", s["x"], s["y"]))
        tiers.append({
            "id": rank_id,
            "name": name_ko, "name_en": r["name_en"],
            "expansion": EXPANSION.get(rank_id, "?"),
            "icon": asset_url(r.get("icon_path")),
            "spot_count": len(spots),
            "spots": spots,
        })

    out = {
        "schema": 2,
        "source": "XIVAPI v2 (TreasureHuntRank, TreasureSpot, Map) + ffxiv-datamining-ko",
        "tier_count": len(tiers),
        "spot_count": sum(t["spot_count"] for t in tiers),
        "map_count": len(maps_out),
        "maps": maps_out,
        "tiers": tiers,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)

    # 영어 폴백 로그 (패스2 교체용)
    pending = sorted(set(pending))
    if pending:
        with open(os.path.join(HERE, "pending-translation.json"), "w", encoding="utf-8") as fh:
            json.dump(pending, fh, ensure_ascii=False, indent=1)

    print(f"\n[ok] {os.path.relpath(OUT, HERE)} — 티어 {out['tier_count']} / 지점 {out['spot_count']}")
    if pending:
        print(f"     영어 폴백 {len(pending)}건 → tools/pending-translation.json")
    # 미리보기
    for t in tiers[:3] + tiers[-2:]:
        print(f"     [{t['expansion']}] {t['name']} ({t['name_en']}) — {t['spot_count']}지점")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("[error]", type(e).__name__, e, file=sys.stderr)
        sys.exit(1)
