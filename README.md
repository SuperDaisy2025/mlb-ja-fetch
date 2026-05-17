# ⚾ MLB Japanese Players Data Fetcher

MLB で活躍する日本人選手13名のシーズンデータを自動取得し、  
BIツール（Domo）にインポート可能な Excel ファイルを生成するスクリプトです。

---

## 📋 対象選手（2026年シーズン）

| 選手名 | 英名 | チーム | 区分 |
|--------|------|--------|------|
| 大谷翔平 | Shohei Ohtani | LAD | 打者 / 投手 |
| 鈴木誠也 | Seiya Suzuki | CHC | 打者 |
| 吉田正尚 | Masataka Yoshida | BOS | 打者 |
| 村上宗隆 | Munetaka Murakami | CWS | 打者 |
| 岡本和真 | Kazuma Okamoto | TOR | 打者 |
| 山本由伸 | Yoshinobu Yamamoto | LAD | 投手 |
| 佐々木朗希 | Roki Sasaki | LAD | 投手 |
| ダルビッシュ有 | Yu Darvish | SD | 投手 |
| 菊池雄星 | Yusei Kikuchi | LAA | 投手 |
| 千賀滉大 | Kodai Senga | NYM | 投手 |
| 今永昇太 | Shota Imanaga | CHC | 投手 |
| 松井裕樹 | Yuki Matsui | SD | 投手 |
| 菅野智之 | Tomoyuki Sugano | COL | 投手 |

---

## 🚀 クイックスタート

### 1. リポジトリをクローン

```bash
git clone https://github.com/YOUR_USERNAME/mlb-japanese-players.git
cd mlb-japanese-players
```

### 2. ライブラリをインストール

```bash
pip install -r requirements.txt
```

### 3. 設定ファイルを作成

```bash
cp .env.example .env
```

`.env` を開いて必要に応じて編集：

```env
DAYS_BACK=50          # 初回は50、以降は2〜7を推奨
OUTPUT_FILE=mlb_japanese_players.xlsx

# 会社のプロキシが必要な場合のみ記入（不要なら空欄）
PROXY_HTTP=
PROXY_HTTPS=
PROXY_USER=
PROXY_PASS=
```

### 4. 実行

```bash
python mlb_domo_fetch.py
```

`mlb_japanese_players.xlsx` が生成されます。

---

## 📁 リポジトリ構成

```
mlb-japanese-players/
│
├── mlb_domo_fetch.py        # メインスクリプト
├── requirements.txt         # 依存ライブラリ
├── .env.example             # 設定テンプレート（コピーして .env を作成）
├── .gitignore               # Excel・ログ・.env を除外
│
├── docs/
│   ├── setup.md             # セットアップ詳細
│   └── troubleshooting.md   # トラブルシューティング
│
└── logs/                    # 実行ログ（自動生成・Git管理外）
    └── mlb_domo_fetch.log
```

> **注意**: `.env`・`*.xlsx`・`logs/` は `.gitignore` で除外されています。  
> 機密情報や出力データは Git にコミットされません。

---

## 📊 出力ファイル仕様

`mlb_japanese_players.xlsx`（6シート）

| # | シート名 | 内容 | 主キー |
|---|---------|------|--------|
| 1 | `players` | 選手マスタ | `player_id` |
| 2 | `batting_stats` | 打者・試合別スタッツ（AVG/HR/OPS等） | `player_id, date, game_pk` |
| 3 | `pitching_stats` | 投手・試合別スタッツ（ERA/WHIP/K等） | `player_id, date, game_pk` |
| 4 | `at_bats` | 打席ごとの結果（イニング・相手・結果） | `player_id, game_pk, at_bat_index` |
| 5 | `pitches_batter` | 打者視点・全投球（球種/球速/Statcast） | `player_id, game_pk, at_bat_index, pitch_number` |
| 6 | `pitches_pitcher` | 投手視点・全投球（球種/球速/Statcast） | `player_id, game_pk, at_bat_index, pitch_number` |

---

## 🔄 増分更新の仕組み

既存の Excel ファイルが存在する場合、**自動的に新旧データをマージ**します。  
重複は主キーで判定し、新しいデータを優先します。

```
初回実行（DAYS_BACK=50）
  → 過去50日分を全取得 → mlb_japanese_players.xlsx 生成

2回目以降（DAYS_BACK=2〜7）
  → 差分を取得 → 既存ファイルとマージ → 上書き保存
```

---

## ⚙️ 設定一覧（.env）

| 項目 | デフォルト | 説明 |
|------|-----------|------|
| `DAYS_BACK` | `50` | 取得する過去の日数 |
| `OUTPUT_FILE` | `mlb_japanese_players.xlsx` | 出力ファイル名 |
| `PROXY_HTTP` | （空欄） | HTTP プロキシ URL |
| `PROXY_HTTPS` | （空欄） | HTTPS プロキシ URL |
| `PROXY_USER` | （空欄） | プロキシ認証ユーザー名 |
| `PROXY_PASS` | （空欄） | プロキシ認証パスワード |

---

## 🗃️ データソース

| ソース | 用途 | 認証 |
|--------|------|------|
| [MLB Stats API](https://statsapi.mlb.com) | スタッツ・試合データ・打席詳細 | 不要（無料公開） |
| [Baseball Savant](https://baseballsavant.mlb.com)（pybaseball） | Statcast 詳細データ（球速・xBA等） | 不要（無料公開） |

---

## 🛠️ トラブルシューティング

### 接続エラー

```
✗ 接続失敗。プロキシ設定または VPN を確認してください
```

`.env` の `PROXY_*` 項目を設定してください。詳細は [docs/troubleshooting.md](docs/troubleshooting.md) を参照。

### パッケージが見つからない

```bash
pip install -r requirements.txt
```

### Excel がロックされている

Excel ファイルを閉じてから再実行してください。

---

## 📝 更新履歴

詳細は [CHANGELOG.md](CHANGELOG.md) を参照。

| バージョン | 日付 | 内容 |
|-----------|------|------|
| v3.0 | 2026-05-15 | .env 対応・GitHub 運用最適化 |
| v2.0 | 2026-05-10 | ネットワーク対応強化・詳細ログ追加 |
| v1.0 | 2026-03-01 | 初版リリース |

---

## 📄 ライセンス

Private repository - 社内利用のみ
