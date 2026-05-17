# セットアップガイド

## 前提条件

- Python 3.9 以上
- pip

---

## インストール手順

### 1. リポジトリをクローン

```bash
git clone https://github.com/YOUR_USERNAME/mlb-japanese-players.git
cd mlb-japanese-players
```

### 2. 仮想環境を作成（推奨）

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Mac / Linux
source .venv/bin/activate
```

### 3. ライブラリをインストール

```bash
pip install -r requirements.txt
```

### 4. 設定ファイルを作成

```bash
cp .env.example .env
```

`.env` を編集：

```env
# 取得設定
DAYS_BACK=50
OUTPUT_FILE=mlb_japanese_players.xlsx

# プロキシ（不要なら空欄のままでOK）
PROXY_HTTP=
PROXY_HTTPS=
PROXY_USER=
PROXY_PASS=
```

### 5. 実行

```bash
python mlb_domo_fetch.py
```

---

## プロキシ設定

会社のネットワーク・VPN 経由でアクセスする場合は `.env` に設定します。  
IT 部門に以下を確認してください：

- プロキシサーバーのアドレス（例: `proxy.company.com`）
- ポート番号（例: `8080`）
- 認証の要否

設定例：

```env
PROXY_HTTP=http://proxy.company.com:8080
PROXY_HTTPS=http://proxy.company.com:8080
PROXY_USER=your_username
PROXY_PASS=your_password
```

---

## 運用スケジュール

| タイミング | `DAYS_BACK` | 目的 |
|-----------|-------------|------|
| 初回 | `50` | 過去 50 日分を全取得 |
| 2 日目以降（毎日） | `2` | 昨日・今日の差分を更新 |
| 週次 | `7` | 念のため1週間分を再取得 |

---

## Windows タスクスケジューラで定期実行

1. `mlb_fetch_task.bat` を作成：

```bat
@echo off
cd /d C:\path\to\mlb-japanese-players
call .venv\Scripts\activate
python mlb_domo_fetch.py
```

2. タスクスケジューラを開く（`Win + R` → `tasksched.msc`）
3. 「基本タスクの作成」→ 任意のスケジュールを設定
4. アクション：`mlb_fetch_task.bat` を指定
