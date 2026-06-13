#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
probe_sources.py — 보물지도 데이터 출처 검증 / phase 1 스파이크

XIVAPI v2 의 TreasureHuntRank / TreasureSpot / TreasureHuntTexture 구조를
재현 가능하게 확인하고, PLAN.md 의 미해결 3항목을 역추적한다:
  1) 티어 ↔ 발굴지점 연결
  2) TreasureHuntTexture 인덱스 → 실제 그림 경로
  3) 티어 → 확장팩 매핑

사용:  python tools/probe_sources.py
의존:  표준 라이브러리만 (urllib). 네트워크 필요.
"""
import json
import sys
import urllib.parse
import urllib.request

# Windows 콘솔(cp949)에서도 한글이 깨지지 않게
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

XIVAPI = "https://v2.xivapi.com/api"


def dig(obj, *keys, default=None):
    """중첩 dict에서 안전하게 꺼내기 (None/누락 허용)."""
    for k in keys:
        if not isinstance(obj, dict):
            return default
        obj = obj.get(k)
    return obj if obj is not None else default


def get(path, **params):
    url = f"{XIVAPI}/{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "TreasureMaps-KR/probe"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def to_map_coord(value, size_factor, offset=0):
    """Level 월드 좌표 → 인게임 맵 좌표 (검증됨)."""
    c = size_factor / 100.0
    return round((41.0 / c) * (((value + offset) * c + 1024.0) / 2048.0) + 1.0, 1)


def probe_ranks():
    print("\n=== TreasureHuntRank (티어) ===")
    rows = get("sheet/TreasureHuntRank",
               fields="ItemName.Name,TreasureHuntTexture,Icon", limit=60).get("rows", [])
    for row in rows:
        f = row.get("fields", {})
        name = dig(f, "ItemName", "fields", "Name")
        tex = f.get("TreasureHuntTexture")
        if name:  # 빈 티어 스킵
            print(f"  rank {row['row_id']:>3} | tex={tex} | {name}")
    return rows


def probe_spots(limit=20):
    print(f"\n=== TreasureSpot (발굴 지점, 처음 {limit}개) ===")
    rows = get("sheet/TreasureSpot",
               fields="Location.X,Location.Y,Location.Z,"
                      "Location.Map.SizeFactor,Location.Map.PlaceName.Name,"
                      "Location.Map.TerritoryType.Name",
               limit=limit).get("rows", [])
    for row in rows:
        loc = dig(row, "fields", "Location", "fields", default={})
        m = dig(loc, "Map", "fields", default={})
        sf = m.get("SizeFactor") or 100
        place = dig(m, "PlaceName", "fields", "Name", default="?")
        mx = to_map_coord(loc.get("X", 0), sf)
        my = to_map_coord(loc.get("Z", 0), sf)
        print(f"  spot {row['row_id']:>3}.{row.get('subrow_id',0):<2} "
              f"| {place:<28} | map({mx}, {my})")
    return rows


def probe_texture():
    print("\n=== TreasureHuntTexture (그림 경로 역추적) ===")
    try:
        row = get("sheet/TreasureHuntTexture/2")
        print("  row 2 fields:", json.dumps(row.get("fields", {}), ensure_ascii=False)[:400])
    except Exception as e:
        print("  TreasureHuntTexture 조회 실패:", e)


if __name__ == "__main__":
    try:
        probe_ranks()
        probe_spots()
        probe_texture()
        print("\n[ok] 위 출력으로 PLAN.md 미해결 3항목을 확정하세요.")
    except Exception as e:
        print("[error]", e, file=sys.stderr)
        sys.exit(1)
