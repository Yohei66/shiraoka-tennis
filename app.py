"""
白岡市 テニスコート空き状況確認アプリ (Streamlit版)
"""

import re
import sys
import datetime
import requests
import streamlit as st

BASE_URL = "https://web103.rsv.ws-scs.jp/shiraoka/web"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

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
    session = requests.Session()
    session.headers.update(HEADERS)
    resp = session.get(f"{BASE_URL}/")
    resp.encoding = "shift-jis"
    match = re.search(r'name="loginJKey"\s+value="([^"]+)"', resp.text)
    if not match:
        raise RuntimeError("loginJKey が取得できませんでした")
    return session, match.group(1)


def navigate_to_search(session, login_j_key, today):
    session.post(
        f"{BASE_URL}/rsvWTransInstSrchVacantAction.do",
        data={"fcflg": "", "displayNo": "pawab2000", "loginJKey": login_j_key},
        headers={"Referer": f"{BASE_URL}/"},
    )
    session.post(
        f"{BASE_URL}/rsvWTransInstSrchMultipleAction.do",
        data={
            "displayNo": "prwaa1000",
            "selectAreaCd": "", "selectBldCd": "",
            "selectPpsdCd": "0", "selectPpsCd": "0", "selectPpsPpsdCd": "0",
            "selectInstNo": "0", "dispWeekNum": "0", "dispWeek": ["0"] * 8,
            "submmitMode": "1", "conditionMode": "3", "transVacantMode": "8",
            "dispSelectInstBldCd": "", "dispSelectInstCd": "",
            "selectCommunityManageCd": "", "selectCommunityPlaceCd": "",
        },
        headers={"Referer": f"{BASE_URL}/rsvWTransInstSrchVacantAction.do"},
    )
    session.post(
        f"{BASE_URL}/rsvWGetInstSrchInfAction.do",
        data={
            "displayNo": "prwbb7000",
            "selectAreaCd": "0", "selectBldCd": "0",
            "selectPpsdCd": "300", "selectPpsCd": "0", "selectPpsPpsdCd": "0",
            "selectInstNo": "0", "dispWeekNum": "0", "dispWeek": ["0"] * 8,
            "submmitMode": "1", "conditionMode": "3", "transVacantMode": "8",
            "dispSelectInstBldCd": "0", "dispSelectInstCd": "0",
            "selectCommunityManageCd": "0", "selectCommunityPlaceCd": "0",
            "selectYY": str(today.year),
            "selectMM": str(today.month),
            "selectDD": str(today.day),
        },
        headers={"Referer": f"{BASE_URL}/rsvWTransInstSrchMultipleAction.do"},
    )


def fetch_court(session, inst_no):
    resp = session.post(
        f"{BASE_URL}/rsvWInstSrchVacantAction.do",
        data={
            "displayNo": "prwcb1000",
            "wselectInstCd": "", "wselectUseYMD": "0",
            "wselectStZoneNo": "0", "dispStime": "0", "dispStZoneNo": "0",
            "dispEtime": "0", "dispEtZoneNo": "0",
            "transVacantMode": "6", "srchSelectInstNo": str(inst_no),
            "selectStime": "0", "selectStZoneNo": "0",
            "selectEtime": "0", "selectEtZoneNo": "0", "selectSize": "0",
        },
        headers={"Referer": f"{BASE_URL}/rsvWGetInstSrchInfAction.do"},
    )
    resp.encoding = "shift-jis"
    return resp.text


def parse_today_available(html):
    pattern = re.compile(
        r'name="\d+_(\d+)"[^>]*\s+alt="([^"]+)"><br>(\d+時\d+分)〜<br>(\d+時\d+分)'
    )
    results = []
    for col, status, start, end in pattern.findall(html):
        if col != "0" or status != "空き":
            continue
        results.append((
            start.replace("時", ":").replace("分", ""),
            end.replace("時", ":").replace("分", ""),
        ))
    return results


def fetch_all():
    today = datetime.date.today()
    session, login_j_key = get_session_and_key()
    navigate_to_search(session, login_j_key, today)

    rows = []
    for inst_no, court_name in TENNIS_COURTS.items():
        slots = parse_today_available(fetch_court(session, inst_no))
        for start, end in slots:
            rows.append({"施設名": court_name, "開始": start, "終了": end})
    return today, rows


# ---- Streamlit UI ----

st.set_page_config(
    page_title="白岡テニスコート空き確認",
    page_icon="🎾",
    layout="centered",
)

st.title("🎾 白岡市 テニスコート空き確認")

today_label = datetime.date.today().strftime("%Y年%-m月%-d日")
st.caption(f"対象日: {today_label}")

if st.button("空き状況を取得する", type="primary", use_container_width=True):
    with st.spinner("取得中..."):
        try:
            today, rows = fetch_all()
        except Exception as e:
            st.error(f"取得に失敗しました: {e}")
            st.stop()

    if not rows:
        st.warning("本日の空きコマはありませんでした。")
    else:
        st.success(f"{len(rows)} 件の空きコマが見つかりました")

        # 施設ごとにグループ表示
        from collections import defaultdict
        grouped = defaultdict(list)
        for row in rows:
            grouped[row["施設名"]].append(f'{row["開始"]} 〜 {row["終了"]}')

        for facility, slots in grouped.items():
            st.markdown(f"**{facility}**")
            for slot in slots:
                st.markdown(f"　・{slot}")
