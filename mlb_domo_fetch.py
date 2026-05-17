"""
MLB Japanese Players - Data Fetcher for Domo (v3.0)
=====================================================
設定は .env ファイルで管理。GitHub での運用に最適化。

セットアップ:
    1. pip install -r requirements.txt
    2. cp .env.example .env
    3. .env を編集して設定を入力
    4. python mlb_domo_fetch.py

設定項目 (.env):
    DAYS_BACK   : 取得日数（初回 50、更新時 2〜7）
    OUTPUT_FILE : 出力 Excel ファイル名
    PROXY_HTTP  : プロキシ URL（不要なら空欄）
    PROXY_HTTPS : プロキシ URL（不要なら空欄）
    PROXY_USER  : プロキシユーザー名（不要なら空欄）
    PROXY_PASS  : プロキシパスワード（不要なら空欄）
"""

import os
import time
import warnings
import requests
import pandas as pd
import logging
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple, Optional

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────
#  .env 読み込み
# ─────────────────────────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv がなくても環境変数から読めれば動作する

# ─────────────────────────────────────────────
#  設定（.env または環境変数から取得）
# ─────────────────────────────────────────────
DAYS_BACK   = int(os.getenv("DAYS_BACK",   "50"))
OUTPUT_FILE =     os.getenv("OUTPUT_FILE", "mlb_japanese_players.xlsx")
LOG_FILE    = "logs/mlb_domo_fetch.log"
SEASON      = datetime.now().year

# プロキシ設定
_proxy_http  = os.getenv("PROXY_HTTP",  "").strip() or None
_proxy_https = os.getenv("PROXY_HTTPS", "").strip() or None
_proxy_user  = os.getenv("PROXY_USER",  "").strip() or None
_proxy_pass  = os.getenv("PROXY_PASS",  "").strip() or None
PROXY_MAP    = {k: v for k, v in {"http": _proxy_http, "https": _proxy_https}.items() if v}
PROXY_AUTH   = (_proxy_user, _proxy_pass) if _proxy_user and _proxy_pass else None

# ─────────────────────────────────────────────
#  ログ設定
# ─────────────────────────────────────────────
Path("logs").mkdir(exist_ok=True)

def setup_logging() -> logging.Logger:
    logger = logging.getLogger("mlb_fetcher")
    logger.setLevel(logging.DEBUG)
    if logger.handlers:
        return logger  # 二重登録を防止

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")

    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)

    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)

    logger.addHandler(fh)
    logger.addHandler(ch)
    return logger

logger = setup_logging()

# ─────────────────────────────────────────────
#  対象選手（MLBAM ID）
# ─────────────────────────────────────────────
PLAYERS = [
    {"id": 660271, "name_ja": "大谷翔平",       "name_en": "Shohei Ohtani",       "team": "LAD", "is_batter": True,  "is_pitcher": True},
    {"id": 673548, "name_ja": "鈴木誠也",       "name_en": "Seiya Suzuki",         "team": "CHC", "is_batter": True,  "is_pitcher": False},
    {"id": 646240, "name_ja": "吉田正尚",       "name_en": "Masataka Yoshida",     "team": "BOS", "is_batter": True,  "is_pitcher": False},
    {"id": 808959, "name_ja": "村上宗隆",       "name_en": "Munetaka Murakami",    "team": "CWS", "is_batter": True,  "is_pitcher": False},
    {"id": 672960, "name_ja": "岡本和真",       "name_en": "Kazuma Okamoto",       "team": "TOR", "is_batter": True,  "is_pitcher": False},
    {"id": 808967, "name_ja": "山本由伸",       "name_en": "Yoshinobu Yamamoto",   "team": "LAD", "is_batter": False, "is_pitcher": True},
    {"id": 808963, "name_ja": "佐々木朗希",     "name_en": "Roki Sasaki",          "team": "LAD", "is_batter": False, "is_pitcher": True},
    {"id": 506433, "name_ja": "ダルビッシュ有", "name_en": "Yu Darvish",           "team": "SD",  "is_batter": False, "is_pitcher": True},
    {"id": 579328, "name_ja": "菊池雄星",       "name_en": "Yusei Kikuchi",        "team": "LAA", "is_batter": False, "is_pitcher": True},
    {"id": 673540, "name_ja": "千賀滉大",       "name_en": "Kodai Senga",          "team": "NYM", "is_batter": False, "is_pitcher": True},
    {"id": 684007, "name_ja": "今永昇太",       "name_en": "Shota Imanaga",        "team": "CHC", "is_batter": False, "is_pitcher": True},
    {"id": 669022, "name_ja": "松井裕樹",       "name_en": "Yuki Matsui",          "team": "SD",  "is_batter": False, "is_pitcher": True},
    {"id": 608372, "name_ja": "菅野智之",       "name_en": "Tomoyuki Sugano",      "team": "COL", "is_batter": False, "is_pitcher": True},
]

MLB_API    = "https://statsapi.mlb.com/api/v1"
END_DATE   = datetime.now().strftime("%Y-%m-%d")
START_DATE = (datetime.now() - timedelta(days=DAYS_BACK)).strftime("%Y-%m-%d")

# リクエストキャッシュ（セッション内で重複 API 呼び出しを防ぐ）
_cache: Dict[str, dict] = {}


# ─────────────────────────────────────────────
#  HTTP ユーティリティ
# ─────────────────────────────────────────────
def safe_get(url: str, params: Optional[Dict] = None, retries: int = 3) -> dict:
    """プロキシ・リトライ・キャッシュ付き HTTP GET。"""
    key = f"{url}|{json.dumps(params or {}, sort_keys=True)}"
    if key in _cache:
        return _cache[key]

    for attempt in range(retries):
        try:
            resp = requests.get(
                url, params=params,
                proxies=PROXY_MAP or None,
                auth=PROXY_AUTH,
                timeout=20,
                headers={"User-Agent": "mlb-japanese-players-fetcher/3.0"},
            )
            resp.raise_for_status()
            _cache[key] = resp.json()
            return _cache[key]
        except requests.exceptions.Timeout:
            wait = 2 ** attempt
            logger.warning(f"タイムアウト (試行 {attempt+1}/{retries})。{wait}秒後に再試行: {url}")
            if attempt < retries - 1:
                time.sleep(wait)
        except requests.exceptions.ConnectionError as e:
            wait = 2 ** attempt
            logger.warning(f"接続エラー (試行 {attempt+1}/{retries})。{wait}秒後に再試行: {e}")
            if attempt < retries - 1:
                time.sleep(wait)
        except Exception as e:
            logger.error(f"予期しないエラー: {url} - {e}")
            break

    logger.error(f"取得失敗（{retries}回試行）: {url}")
    return {}


def check_connectivity() -> bool:
    """MLB Stats API への疎通確認。"""
    logger.info("ネットワーク接続を確認中...")
    try:
        resp = requests.get(
            f"{MLB_API}/people/660271",
            proxies=PROXY_MAP or None,
            auth=PROXY_AUTH,
            timeout=10,
        )
        if resp.status_code == 200:
            logger.info("✓ ネットワーク接続 OK")
            return True
        logger.error(f"✗ API が HTTP {resp.status_code} を返しました")
        return False
    except requests.exceptions.ConnectionError:
        logger.error("✗ 接続失敗。プロキシ設定または VPN を確認してください (.env の PROXY_* 項目)")
        return False
    except Exception as e:
        logger.error(f"✗ 接続テスト中にエラー: {e}")
        return False


def dedup(df: pd.DataFrame, keys: List[str]) -> pd.DataFrame:
    if df.empty or not keys:
        return df
    valid_keys = [k for k in keys if k in df.columns]
    return df.drop_duplicates(subset=valid_keys, keep="last").reset_index(drop=True)


# ─────────────────────────────────────────────
#  Sheet 1: players（選手マスタ）
# ─────────────────────────────────────────────
def build_players() -> pd.DataFrame:
    logger.info("取得中: players（選手マスタ）...")
    rows = []
    for p in PLAYERS:
        data = safe_get(f"{MLB_API}/people/{p['id']}")
        info = data.get("people", [{}])[0]
        rows.append({
            "player_id":     p["id"],
            "name_ja":       p["name_ja"],
            "name_en":       p["name_en"],
            "team":          p["team"],
            "is_batter":     p["is_batter"],
            "is_pitcher":    p["is_pitcher"],
            "birth_date":    info.get("birthDate"),
            "birth_country": info.get("birthCountry"),
            "height":        info.get("height"),
            "weight":        info.get("weight"),
            "bats":          info.get("batSide", {}).get("code"),
            "throws":        info.get("pitchHand", {}).get("code"),
            "mlb_debut":     info.get("mlbDebutDate"),
            "fetched_at":    datetime.now().isoformat(),
        })
    df = pd.DataFrame(rows)
    logger.info(f"  → {len(df)} 件")
    return df


# ─────────────────────────────────────────────
#  Sheet 2: batting_stats（打者・試合別スタッツ）
# ─────────────────────────────────────────────
def build_batting_stats() -> pd.DataFrame:
    logger.info("取得中: batting_stats（打者スタッツ）...")
    rows = []
    for p in [x for x in PLAYERS if x["is_batter"]]:
        data = safe_get(
            f"{MLB_API}/people/{p['id']}/stats",
            params={"stats": "gameLog", "season": SEASON, "group": "hitting", "hydrate": "team"},
        )
        splits = (data.get("stats") or [{}])[0].get("splits", [])
        for s in splits:
            if s.get("date", "") < START_DATE:
                continue
            st = s.get("stat", {})
            rows.append({
                "player_id": p["id"], "name_ja": p["name_ja"], "name_en": p["name_en"], "team": p["team"],
                "date": s.get("date"), "game_pk": s.get("game", {}).get("gamePk"),
                "opponent": s.get("opponent", {}).get("name"), "is_home": s.get("isHome"),
                "ab": st.get("atBats"), "r": st.get("runs"), "h": st.get("hits"),
                "doubles": st.get("doubles"), "triples": st.get("triples"), "hr": st.get("homeRuns"),
                "rbi": st.get("rbi"), "bb": st.get("baseOnBalls"), "so": st.get("strikeOuts"),
                "sb": st.get("stolenBases"), "avg": st.get("avg"), "obp": st.get("obp"),
                "slg": st.get("slg"), "ops": st.get("ops"),
                "fetched_at": datetime.now().isoformat(),
            })
    df = dedup(pd.DataFrame(rows), ["player_id", "date", "game_pk"])
    logger.info(f"  → {len(df)} 件")
    return df


# ─────────────────────────────────────────────
#  Sheet 3: pitching_stats（投手・試合別スタッツ）
# ─────────────────────────────────────────────
def build_pitching_stats() -> pd.DataFrame:
    logger.info("取得中: pitching_stats（投手スタッツ）...")
    rows = []
    for p in [x for x in PLAYERS if x["is_pitcher"]]:
        data = safe_get(
            f"{MLB_API}/people/{p['id']}/stats",
            params={"stats": "gameLog", "season": SEASON, "group": "pitching", "hydrate": "team"},
        )
        splits = (data.get("stats") or [{}])[0].get("splits", [])
        for s in splits:
            if s.get("date", "") < START_DATE:
                continue
            st = s.get("stat", {})
            rows.append({
                "player_id": p["id"], "name_ja": p["name_ja"], "name_en": p["name_en"], "team": p["team"],
                "date": s.get("date"), "game_pk": s.get("game", {}).get("gamePk"),
                "opponent": s.get("opponent", {}).get("name"), "is_home": s.get("isHome"),
                "w": st.get("wins"), "l": st.get("losses"), "sv": st.get("saves"),
                "ip": st.get("inningsPitched"), "h": st.get("hits"), "r": st.get("runs"),
                "er": st.get("earnedRuns"), "hr": st.get("homeRuns"), "bb": st.get("baseOnBalls"),
                "k": st.get("strikeOuts"), "era": st.get("era"), "whip": st.get("whip"),
                "pitches_thrown": st.get("pitchesThrown"), "strikes": st.get("strikes"),
                "fetched_at": datetime.now().isoformat(),
            })
    df = dedup(pd.DataFrame(rows), ["player_id", "date", "game_pk"])
    logger.info(f"  → {len(df)} 件")
    return df


# ─────────────────────────────────────────────
#  共通: playByPlay 取得（at_bats / pitches 共用）
# ─────────────────────────────────────────────
def _fetch_plays(game_pk: int) -> List[dict]:
    data = safe_get(f"https://statsapi.mlb.com/api/v1/game/{game_pk}/playByPlay")
    return data.get("allPlays", [])


# ─────────────────────────────────────────────
#  Sheet 4: at_bats（打席結果）
# ─────────────────────────────────────────────
def build_at_bats(batting_df: pd.DataFrame) -> pd.DataFrame:
    logger.info("取得中: at_bats（打席結果）...")
    if batting_df.empty:
        logger.warning("  batting_stats が空のためスキップ")
        return pd.DataFrame()

    rows = []
    game_pks = batting_df[["player_id", "game_pk", "date"]].dropna(subset=["game_pk"])

    for _, row in game_pks.iterrows():
        pid, game_pk, date = int(row["player_id"]), int(row["game_pk"]), row["date"]
        player = next((p for p in PLAYERS if p["id"] == pid), None)
        if not player:
            continue

        for play in _fetch_plays(game_pk):
            if play.get("matchup", {}).get("batter", {}).get("id") != pid:
                continue
            result  = play.get("result", {})
            about   = play.get("about", {})
            matchup = play.get("matchup", {})
            pitches = [e for e in play.get("playEvents", []) if e.get("isPitch")]

            rows.append({
                "player_id": pid, "name_ja": player["name_ja"], "name_en": player["name_en"],
                "team": player["team"], "game_date": date, "game_pk": game_pk,
                "inning": about.get("inning"), "half_inning": about.get("halfInning"),
                "at_bat_index": about.get("atBatIndex"), "outs_when_up": play.get("count", {}).get("outs"),
                "on_1b": 1 if matchup.get("postOnFirst")  else 0,
                "on_2b": 1 if matchup.get("postOnSecond") else 0,
                "on_3b": 1 if matchup.get("postOnThird")  else 0,
                "pitcher_id": matchup.get("pitcher", {}).get("id"),
                "pitcher_name": matchup.get("pitcher", {}).get("fullName"),
                "pitch_count": len(pitches),
                "balls_final":   play.get("count", {}).get("balls"),
                "strikes_final": play.get("count", {}).get("strikes"),
                "event": result.get("event"), "event_type": result.get("eventType"),
                "description": result.get("description"),
                "rbi": result.get("rbi"), "is_out": 1 if result.get("isOut") else 0,
                "fetched_at": datetime.now().isoformat(),
            })

    df = dedup(pd.DataFrame(rows), ["player_id", "game_pk", "at_bat_index"])
    logger.info(f"  → {len(df)} 件")
    return df


# ─────────────────────────────────────────────
#  Sheet 5: pitches_batter（打者視点・全投球）
# ─────────────────────────────────────────────
def build_pitches_batter(batting_df: pd.DataFrame) -> pd.DataFrame:
    logger.info("取得中: pitches_batter（投球・打者視点）...")
    if batting_df.empty:
        logger.warning("  batting_stats が空のためスキップ")
        return pd.DataFrame()

    rows = []
    game_pks = batting_df[["player_id", "game_pk", "date"]].dropna(subset=["game_pk"])

    for _, row in game_pks.iterrows():
        pid, game_pk, date = int(row["player_id"]), int(row["game_pk"]), row["date"]
        player = next((p for p in PLAYERS if p["id"] == pid), None)
        if not player:
            continue

        for play in _fetch_plays(game_pk):
            if play.get("matchup", {}).get("batter", {}).get("id") != pid:
                continue
            about   = play.get("about", {})
            matchup = play.get("matchup", {})
            pitches = [e for e in play.get("playEvents", []) if e.get("isPitch")]

            for i, pitch in enumerate(pitches):
                pd_data = pitch.get("pitchData", {})
                coords  = pd_data.get("coordinates", {})
                details = pitch.get("details", {})
                rows.append({
                    "player_id": pid, "name_ja": player["name_ja"], "name_en": player["name_en"],
                    "team": player["team"], "game_date": date, "game_pk": game_pk,
                    "inning": about.get("inning"), "at_bat_index": about.get("atBatIndex"),
                    "pitch_number": i + 1,
                    "pitcher_id":   matchup.get("pitcher", {}).get("id"),
                    "pitcher_name": matchup.get("pitcher", {}).get("fullName"),
                    "pitch_type":      details.get("type", {}).get("description"),
                    "pitch_type_code": details.get("type", {}).get("code"),
                    "speed_mph":  pd_data.get("startSpeed"),
                    "spin_rate":  pd_data.get("breaks", {}).get("spinRate"),
                    "plate_x":    coords.get("pX"),
                    "plate_z":    coords.get("pZ"),
                    "description": details.get("description"),
                    "balls":   pitch.get("count", {}).get("balls"),
                    "strikes": pitch.get("count", {}).get("strikes"),
                    "outs":    pitch.get("count", {}).get("outs"),
                    "is_final_pitch": 1 if i == len(pitches) - 1 else 0,
                    "is_strike":  1 if details.get("isStrike")  else 0,
                    "is_ball":    1 if details.get("isBall")    else 0,
                    "is_in_play": 1 if details.get("isInPlay")  else 0,
                    "launch_speed":  pitch.get("hitData", {}).get("launchSpeed"),
                    "launch_angle":  pitch.get("hitData", {}).get("launchAngle"),
                    "hit_distance":  pitch.get("hitData", {}).get("totalDistance"),
                    "fetched_at": datetime.now().isoformat(),
                })

    df = dedup(pd.DataFrame(rows), ["player_id", "game_pk", "at_bat_index", "pitch_number"])
    logger.info(f"  → {len(df)} 件")
    return df


# ─────────────────────────────────────────────
#  Sheet 6: pitches_pitcher（投手視点・全投球）
# ─────────────────────────────────────────────
def build_pitches_pitcher(pitching_df: pd.DataFrame) -> pd.DataFrame:
    logger.info("取得中: pitches_pitcher（投球・投手視点）...")
    if pitching_df.empty:
        logger.warning("  pitching_stats が空のためスキップ")
        return pd.DataFrame()

    rows = []
    game_pks = pitching_df[["player_id", "game_pk", "date"]].dropna(subset=["game_pk"])

    for _, row in game_pks.iterrows():
        pid, game_pk, date = int(row["player_id"]), int(row["game_pk"]), row["date"]
        player = next((p for p in PLAYERS if p["id"] == pid), None)
        if not player:
            continue

        for play in _fetch_plays(game_pk):
            if play.get("matchup", {}).get("pitcher", {}).get("id") != pid:
                continue
            about   = play.get("about", {})
            matchup = play.get("matchup", {})
            result  = play.get("result", {})
            pitches = [e for e in play.get("playEvents", []) if e.get("isPitch")]

            for i, pitch in enumerate(pitches):
                pd_data = pitch.get("pitchData", {})
                coords  = pd_data.get("coordinates", {})
                details = pitch.get("details", {})
                is_final = (i == len(pitches) - 1)
                rows.append({
                    "player_id": pid, "name_ja": player["name_ja"], "name_en": player["name_en"],
                    "team": player["team"], "game_date": date, "game_pk": game_pk,
                    "inning": about.get("inning"), "at_bat_index": about.get("atBatIndex"),
                    "pitch_number": i + 1,
                    "batter_id":    matchup.get("batter", {}).get("id"),
                    "batter_name":  matchup.get("batter", {}).get("fullName"),
                    "batter_stand": matchup.get("batSide", {}).get("code"),
                    "pitch_type":      details.get("type", {}).get("description"),
                    "pitch_type_code": details.get("type", {}).get("code"),
                    "speed_mph": pd_data.get("startSpeed"),
                    "spin_rate": pd_data.get("breaks", {}).get("spinRate"),
                    "plate_x": coords.get("pX"), "plate_z": coords.get("pZ"),
                    "pfx_x": pd_data.get("breaks", {}).get("breakHorizontal"),
                    "pfx_z": pd_data.get("breaks", {}).get("breakVertical"),
                    "description": details.get("description"),
                    "balls":   pitch.get("count", {}).get("balls"),
                    "strikes": pitch.get("count", {}).get("strikes"),
                    "outs":    pitch.get("count", {}).get("outs"),
                    "is_final_pitch": 1 if is_final else 0,
                    "is_strike":  1 if details.get("isStrike")  else 0,
                    "is_ball":    1 if details.get("isBall")    else 0,
                    "is_in_play": 1 if details.get("isInPlay")  else 0,
                    "at_bat_result": result.get("event") if is_final else None,
                    "launch_speed": pitch.get("hitData", {}).get("launchSpeed"),
                    "launch_angle": pitch.get("hitData", {}).get("launchAngle"),
                    "fetched_at": datetime.now().isoformat(),
                })

    df = dedup(pd.DataFrame(rows), ["player_id", "game_pk", "at_bat_index", "pitch_number"])
    logger.info(f"  → {len(df)} 件")
    return df


# ─────────────────────────────────────────────
#  Statcast 補完（pybaseball）
# ─────────────────────────────────────────────
def enrich_with_statcast(
    pitches_batter_df: pd.DataFrame,
    pitches_pitcher_df: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    try:
        from pybaseball import statcast_batter, statcast_pitcher, cache
        cache.enable()
    except ImportError:
        logger.warning("pybaseball 未インストール。Statcast 補完をスキップ (pip install pybaseball)")
        return pitches_batter_df, pitches_pitcher_df

    logger.info("Statcast データを補完中（pybaseball）...")

    # 打者
    batter_chunks = []
    for p in [x for x in PLAYERS if x["is_batter"]]:
        try:
            sc = statcast_batter(START_DATE, END_DATE, player_id=p["id"])
            if sc is not None and not sc.empty:
                sc["player_id"] = p["id"]
                batter_chunks.append(sc)
        except Exception as e:
            logger.debug(f"  Statcast batter {p['name_en']}: {e}")

    if batter_chunks and not pitches_batter_df.empty:
        sc_df = pd.concat(batter_chunks, ignore_index=True).rename(columns={
            "at_bat_number": "at_bat_index",
            "launch_speed": "sc_launch_speed", "launch_angle": "sc_launch_angle",
            "estimated_ba_using_speedangle": "xba", "estimated_slg_using_speedangle": "xslg",
            "barrel": "is_barrel",
        })
        keep = [c for c in ["player_id","at_bat_index","pitch_number",
                             "sc_launch_speed","sc_launch_angle","xba","xslg","is_barrel",
                             "release_spin_rate","effective_speed","release_extension"] if c in sc_df.columns]
        pitches_batter_df = pitches_batter_df.merge(
            sc_df[keep].drop_duplicates(["player_id","at_bat_index","pitch_number"]),
            on=["player_id","at_bat_index","pitch_number"], how="left",
        )

    # 投手
    pitcher_chunks = []
    for p in [x for x in PLAYERS if x["is_pitcher"]]:
        try:
            sc = statcast_pitcher(START_DATE, END_DATE, player_id=p["id"])
            if sc is not None and not sc.empty:
                sc["player_id"] = p["id"]
                pitcher_chunks.append(sc)
        except Exception as e:
            logger.debug(f"  Statcast pitcher {p['name_en']}: {e}")

    if pitcher_chunks and not pitches_pitcher_df.empty:
        sc_df = pd.concat(pitcher_chunks, ignore_index=True).rename(columns={
            "at_bat_number": "at_bat_index",
            "release_speed": "sc_speed", "release_spin_rate": "sc_spin_rate",
            "pfx_x": "sc_pfx_x", "pfx_z": "sc_pfx_z",
        })
        keep = [c for c in ["player_id","at_bat_index","pitch_number",
                             "sc_speed","sc_spin_rate","sc_pfx_x","sc_pfx_z",
                             "release_extension","effective_speed","zone"] if c in sc_df.columns]
        pitches_pitcher_df = pitches_pitcher_df.merge(
            sc_df[keep].drop_duplicates(["player_id","at_bat_index","pitch_number"]),
            on=["player_id","at_bat_index","pitch_number"], how="left",
        )

    return pitches_batter_df, pitches_pitcher_df


# ─────────────────────────────────────────────
#  既存 Excel とのマージ（増分更新）
# ─────────────────────────────────────────────
DEDUP_KEYS = {
    "players":         ["player_id"],
    "batting_stats":   ["player_id", "date", "game_pk"],
    "pitching_stats":  ["player_id", "date", "game_pk"],
    "at_bats":         ["player_id", "game_pk", "at_bat_index"],
    "pitches_batter":  ["player_id", "game_pk", "at_bat_index", "pitch_number"],
    "pitches_pitcher": ["player_id", "game_pk", "at_bat_index", "pitch_number"],
}

def merge_with_existing(new_dfs: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
    if not Path(OUTPUT_FILE).exists():
        logger.info("既存ファイルなし。新規作成します。")
        return new_dfs

    logger.info(f"既存ファイルとマージ中: {OUTPUT_FILE}")
    existing = pd.read_excel(OUTPUT_FILE, sheet_name=None)
    merged = {}
    for name, new_df in new_dfs.items():
        old_df = existing.get(name, pd.DataFrame())
        if old_df.empty:
            merged[name] = new_df
            continue
        combined = dedup(pd.concat([old_df, new_df], ignore_index=True), DEDUP_KEYS.get(name, []))
        merged[name] = combined
        logger.info(f"  {name}: {len(old_df)} 件 + {len(new_df)} 件 → {len(combined)} 件")
    return merged


# ─────────────────────────────────────────────
#  Excel 書き出し
# ─────────────────────────────────────────────
def write_excel(dfs: Dict[str, pd.DataFrame]) -> None:
    logger.info(f"Excel 書き出し中: {OUTPUT_FILE}")
    with pd.ExcelWriter(OUTPUT_FILE, engine="openpyxl") as writer:
        for name, df in dfs.items():
            if df is None or df.empty:
                logger.warning(f"  {name}: データなし（スキップ）")
                continue
            df.to_excel(writer, sheet_name=name, index=False)
            ws = writer.sheets[name]
            for col in ws.columns:
                width = max(len(str(col[0].value or "")),
                            *[len(str(c.value or "")) for c in col[1:11]])
                ws.column_dimensions[col[0].column_letter].width = min(width + 2, 40)
            logger.info(f"  ✓ {name}: {len(df):,} 行")
    logger.info(f"✅ 保存完了: {OUTPUT_FILE}")


# ─────────────────────────────────────────────
#  メイン
# ─────────────────────────────────────────────
def main() -> None:
    logger.info("=" * 60)
    logger.info("MLB Japanese Players Data Fetcher v3.0")
    logger.info("=" * 60)
    logger.info(f"期間: {START_DATE} 〜 {END_DATE} ({DAYS_BACK} 日分)")
    logger.info(f"対象: {len(PLAYERS)} 選手")
    if PROXY_MAP:
        logger.info(f"プロキシ: {PROXY_MAP}")

    if not check_connectivity():
        logger.error("接続できません。.env のプロキシ設定を確認してください。処理を中止します。")
        return

    t0 = time.time()

    df_players  = build_players()
    df_batting  = build_batting_stats()
    df_pitching = build_pitching_stats()
    df_at_bats  = build_at_bats(df_batting)
    df_pb       = build_pitches_batter(df_batting)
    df_pp       = build_pitches_pitcher(df_pitching)
    df_pb, df_pp = enrich_with_statcast(df_pb, df_pp)

    new_dfs = {
        "players":         df_players,
        "batting_stats":   df_batting,
        "pitching_stats":  df_pitching,
        "at_bats":         df_at_bats,
        "pitches_batter":  df_pb,
        "pitches_pitcher": df_pp,
    }

    merged = merge_with_existing(new_dfs)
    write_excel(merged)

    elapsed = time.time() - t0
    logger.info(f"\n⏱ 所要時間: {elapsed:.0f} 秒")
    logger.info("\n📊 出力サマリー:")
    logger.info("-" * 60)
    for name, df in merged.items():
        if df is not None and not df.empty:
            logger.info(f"  {name:<20s}: {len(df):>6,} 行 × {len(df.columns):>3} 列")
    logger.info(f"\n📝 ログ: {LOG_FILE}")


if __name__ == "__main__":
    main()
