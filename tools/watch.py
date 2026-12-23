#!/usr/bin/env python3
"""게시본 감시 — index.json 의 generated_at 이 36시간을 넘으면 종료코드 1.

NAS 러너가 꺼져도 동작하도록 데이터 레포의 GitHub Actions(GitHub 호스트 러너)에서 돈다.
이 파일은 다른 모듈에 기대지 않는다(데이터 레포에 그대로 복사해 쓴다).

  python3 watch.py --url https://<계정>.github.io/public-job-rate-data/index.json [--url <폴백>]
  python3 watch.py --file index.json --now 2026-12-11T18:10:00+09:00
"""
import argparse
import datetime as dt
import json
import sys
import urllib.request

UA = "public-data-collector/1.0"
KST = dt.timezone(dt.timedelta(hours=9))
MAX_AGE_HOURS = 36


def age_hours(index, now):
    gen = dt.datetime.fromisoformat(index["generated_at"])
    if gen.tzinfo is None:
        gen = gen.replace(tzinfo=KST)
    return (now - gen).total_seconds() / 3600.0


def check(index, now, max_age=MAX_AGE_HOURS):
    """→ (ok, 경과 시간, 메시지)."""
    try:
        h = age_hours(index, now)
    except (KeyError, TypeError, ValueError) as e:
        return False, None, f"generated_at 을 읽을 수 없음: {type(e).__name__}"
    if h > max_age:
        return False, h, f"게시본이 {h:.1f}시간 묵음(> {max_age}시간) — 수집기 확인 필요"
    return True, h, f"정상: {h:.1f}시간 전 생성"


def _fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def main(argv=None):
    ap = argparse.ArgumentParser(description="게시본 index.json 신선도 감시")
    ap.add_argument("--url", action="append", default=[], help="index.json 주소(여러 번 = 주→폴백)")
    ap.add_argument("--file", help="로컬 index.json")
    ap.add_argument("--max-age-hours", type=float, default=MAX_AGE_HOURS)
    ap.add_argument("--now", help="테스트용 현재 시각(ISO 8601)")
    a = ap.parse_args(argv)
    now = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(KST)
    if now.tzinfo is None:
        now = now.replace(tzinfo=KST)
    index, errors = None, []
    if a.file:
        try:
            with open(a.file, encoding="utf-8") as f:
                index = json.load(f)
        except (OSError, ValueError) as e:
            errors.append(f"{a.file}: {type(e).__name__}")
    for u in a.url:
        if index is not None:
            break
        try:
            index = _fetch(u)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{u}: {type(e).__name__}")
    if index is None:
        print("index.json 을 받지 못함: " + "; ".join(errors), file=sys.stderr)
        return 1
    ok, _h, msg = check(index, now, a.max_age_hours)
    print(msg, file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
