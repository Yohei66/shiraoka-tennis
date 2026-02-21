"""
白岡市 テニスコート空き状況取得スクリプト
対象: 市民テニスコート (A〜E面) / 総合運動公園 (人工芝A〜E面, クレイ1〜3)
"""

import re
import csv
import sys
import datetime
import requests

# Windows ターミナルでの文字化け防止
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_URL = "https://web103.rsv.ws-scs.jp/shiraoka/web"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

# 体育屋外カテゴリ内のテニスコートのインデックス
TENNIS_COURTS = {
    0:  "市民テニスコート A面",
    1:  "市民テニスコート B面",
    2:  "市民テニスコート C面",
    3:  "市民テニスコート D面",
    4:  "市民テニスコート E面",
    12: "総合運動公園 人工芝A面",
    13: "総合運動公園 人工芝B面",
    14: "総合運動公園 人工芝C面",
    15: "総合運動公園 人工芝D面",
    16: "総合運動公園 人工芝E面",
    17: "総合運動公園 クレイ1",
    18: "総合運動公園 クレイ2",
    19: "総合運動公園 クレイ3",
}


def get_session_and_key():
    """トップページからセッションとloginJKeyを取得する"""
    session = requests.Session()
    session.headers.update(HEADERS)

    resp = session.get(f"{BASE_URL}/")
    resp.encoding = "shift-jis"

    match = re.search(r'name="loginJKey"\s+value="([^"]+)"', resp.text)
    if not match:
        raise RuntimeError("loginJKey が取得できませんでした")

    login_j_key = match.group(1)
    return session, login_j_key


def navigate_to_search(session, login_j_key, today):
    """施設空き状況検索ページへ遷移する"""
    # ステップ1: 施設検索ページへ
    session.post(
        f"{BASE_URL}/rsvWTransInstSrchVacantAction.do",
        data={
            "fcflg": "",
            "displayNo": "pawab2000",
            "loginJKey": login_j_key,
        },
        headers={"Referer": f"{BASE_URL}/"},
    )

    # ステップ2: 複合検索条件ページへ
    session.post(
        f"{BASE_URL}/rsvWTransInstSrchMultipleAction.do",
        data={
            "displayNo": "prwaa1000",
            "selectAreaCd": "",
            "selectBldCd": "",
            "selectPpsdCd": "0",
            "selectPpsCd": "0",
            "selectPpsPpsdCd": "0",
            "selectInstNo": "0",
            "dispWeekNum": "0",
            "dispWeek": ["0"] * 8,
            "submmitMode": "1",
            "conditionMode": "3",
            "transVacantMode": "8",
            "dispSelectInstBldCd": "",
            "dispSelectInstCd": "",
            "selectCommunityManageCd": "",
            "selectCommunityPlaceCd": "",
        },
        headers={"Referer": f"{BASE_URL}/rsvWTransInstSrchVacantAction.do"},
    )

    # ステップ3: 体育屋外(コード300)で検索実行 → 最初のコート(A面)の空き状況ページ
    resp = session.post(
        f"{BASE_URL}/rsvWGetInstSrchInfAction.do",
        data={
            "displayNo": "prwbb7000",
            "selectAreaCd": "0",
            "selectBldCd": "0",
            "selectPpsdCd": "300",
            "selectPpsCd": "0",
            "selectPpsPpsdCd": "0",
            "selectInstNo": "0",
            "dispWeekNum": "0",
            "dispWeek": ["0"] * 8,
            "submmitMode": "1",
            "conditionMode": "3",
            "transVacantMode": "8",
            "dispSelectInstBldCd": "0",
            "dispSelectInstCd": "0",
            "selectCommunityManageCd": "0",
            "selectCommunityPlaceCd": "0",
            "selectYY": str(today.year),
            "selectMM": str(today.month),
            "selectDD": str(today.day),
        },
        headers={"Referer": f"{BASE_URL}/rsvWTransInstSrchMultipleAction.do"},
    )
    return resp


def fetch_court(session, inst_no):
    """指定インデックスのコート空き状況HTMLを取得する"""
    resp = session.post(
        f"{BASE_URL}/rsvWInstSrchVacantAction.do",
        data={
            "displayNo": "prwcb1000",
            "wselectInstCd": "",
            "wselectUseYMD": "0",
            "wselectStZoneNo": "0",
            "dispStime": "0",
            "dispStZoneNo": "0",
            "dispEtime": "0",
            "dispEtZoneNo": "0",
            "transVacantMode": "6",
            "srchSelectInstNo": str(inst_no),
            "selectStime": "0",
            "selectStZoneNo": "0",
            "selectEtime": "0",
            "selectEtZoneNo": "0",
            "selectSize": "0",
        },
        headers={"Referer": f"{BASE_URL}/rsvWGetInstSrchInfAction.do"},
    )
    resp.encoding = "shift-jis"
    return resp.text


def parse_today_available(html):
    """
    HTMLから「本日(day_col=0)」かつ「空き」の時間帯を抽出して返す。
    戻り値: [(開始時間, 終了時間), ...]
    """
    # name="行_列" ... alt="状態"><br>開始〜<br>終了
    pattern = re.compile(
        r'name="\d+_(\d+)"[^>]*\s+alt="([^"]+)"><br>(\d+時\d+分)〜<br>(\d+時\d+分)'
    )
    results = []
    for col, status, start, end in pattern.findall(html):
        if col != "0":          # 本日 = 列インデックス 0
            continue
        if status != "空き":
            continue
        start_fmt = start.replace("時", ":").replace("分", "")
        end_fmt   = end.replace("時", ":").replace("分", "")
        results.append((start_fmt, end_fmt))
    return results


def main():
    today = datetime.date.today()
    date_str = today.strftime("%Y/%m/%d(%a)").replace(
        "Mon", "月").replace("Tue", "火").replace("Wed", "水").replace(
        "Thu", "木").replace("Fri", "金").replace("Sat", "土").replace(
        "Sun", "日")

    print(f"白岡市テニスコート空き状況取得: {date_str}")
    print("セッション取得中...")

    session, login_j_key = get_session_and_key()

    print("検索ページへ遷移中...")
    navigate_to_search(session, login_j_key, today)

    rows = []
    for inst_no, court_name in TENNIS_COURTS.items():
        print(f"  取得中: {court_name}")
        html = fetch_court(session, inst_no)
        slots = parse_today_available(html)
        for start, end in slots:
            rows.append((court_name, start, end))

    output_file = f"tennis_{today.strftime('%Y%m%d')}_available.csv"
    with open(output_file, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["施設名", "開始時間", "終了時間"])
        writer.writerows(rows)

    print(f"\n完了: {len(rows)} 件の空きコマを {output_file} に保存しました\n")

    # コンソールにも表示
    print(f"{'施設名':<25} {'開始':>6} {'終了':>6}")
    print("-" * 42)
    for court, start, end in rows:
        print(f"{court:<25} {start:>6} ~ {end:>6}")


if __name__ == "__main__":
    main()
