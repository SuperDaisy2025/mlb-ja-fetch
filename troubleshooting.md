# トラブルシューティング

## ネットワーク・接続エラー

### `getaddrinfo failed` / `Failed to resolve 'statsapi.mlb.com'`

DNS が解決できない状態です。

**対処法:**
1. ブラウザで `https://statsapi.mlb.com/api/v1/people/660271` を開けるか確認
2. 開けない → VPN・プロキシが必要な可能性あり。IT 部門に確認
3. 開ける → `.env` のプロキシ設定を確認

### `Timeout`

API の応答が遅い状態です。

**対処法:**
- ネットワーク負荷が低い時間帯に再試行
- `mlb_domo_fetch.py` 内の `timeout=20` を `timeout=30` に変更

### `407 Proxy Authentication Required`

プロキシ認証が必要です。

**対処法:** `.env` に認証情報を設定

```env
PROXY_USER=your_username
PROXY_PASS=your_password
```

---

## ファイル・実行エラー

### `PermissionError: [Errno 13]`

Excel ファイルが開かれています。

**対処法:** Excel を閉じてから再実行

### `ModuleNotFoundError`

```bash
pip install -r requirements.txt
```

### `pybaseball` のエラー

Statcast 補完はスキップされますが、他のシートは正常に出力されます。  
pybaseball を使いたい場合:

```bash
pip install pybaseball
```

---

## データが取得できない

### 特定の選手のデータが空

- シーズン開幕前・故障離脱中の選手はデータがない場合があります
- ログ（`logs/mlb_domo_fetch.log`）で詳細を確認

### `batting_stats` が空で `at_bats` もスキップされる

`batting_stats` は `at_bats` と `pitches_batter` の元データです。  
`batting_stats` が取得できない場合は後続シートもスキップされます。  
ネットワーク接続を確認してください。

---

## ログの確認

```bash
# 最新のログを確認
type logs\mlb_domo_fetch.log       # Windows
cat logs/mlb_domo_fetch.log        # Mac / Linux
```

エラー行を検索：

```bash
# Windows (PowerShell)
Select-String "ERROR" logs\mlb_domo_fetch.log

# Mac / Linux
grep "ERROR" logs/mlb_domo_fetch.log
```
