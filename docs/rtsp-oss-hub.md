# go2rtcを中核にするRTSP OSS実験ハブ — 設計・試験v0.1

Status: **PoC / unverified on OptiPlex**. 2026-12-20 JST.

## 必須条件：環境隔離と移植性（実装の合否条件）

**ホスト環境を汚染しないこと、別のUbuntuマシンへ容易に移植できることは必須要件。** 機能が動いても、隔離と移植性が成立しなければ実装完了と判定しない。

| 対象 | 実行方式 | 禁止事項 |
|---|---|---|
| go2rtc | Docker Compose（公式イメージ、バージョン固定） | ホストへ直接常駐・勝手にsystemd登録 |
| ChronoSnap | Docker Compose（公式イメージ、バージョン固定、必要時のみprofile有効化） | ホストへ直接インストール |
| nightlight | そのOSS専用の Python `venv` | OS共通のPythonへのパッケージ追加 |
| breath-vis | そのOSS専用の `uv` / `venv`、ロックファイルを尊重 | `sudo pip`・グローバルpip |
| 将来のOSS | DockerまたはOSS専用 `uv`/`venv` 等で隔離 | 無断でホストのグローバル環境を変更 |

- 設定、生成物、DB、画像、録画、ログはリポジトリ内のGit管理外 `data/`（または明示的に文書化した独立ボリューム）へ集約する。既存の `.env`、キャプチャ、各種データを消さない。
- Composeは相対パスと閉じたネットワークで構成。固定のユーザー名、ホームディレクトリ絶対パス、ホスト固有IPを書かない。**ポータルと必要なOSS Web UIについては、ユーザー承認済みの家庭内LANインターフェースへのバインドを許可する。** ローカル無追跡設定の `LAN_BIND_IP` を参照し、原則 `0.0.0.0` は使わない。go2rtc RTSPポートは必要がなければloopbackに維持する。
- upstreamのインストール手順に `sudo`、global pip、systemdの有効化、ホストネットワークやprivileged指定が含まれていても、そのまま実行しない。
- イメージ/依存バージョンを固定し、最新版への暗黙更新を避ける。image tagの実在とComposeのマウント先・ユーザー権限を検証し、必要に応じdigestを固定する。
- Docker/Compose等の未導入を検出した場合は、**勝手にOSへ導入せず**前提条件と必要な権限を報告して承認を求める。ホストへ直接インストールする方法に切り替えない。
- **移植試験:** 新規クローンから秘密設定のみローカルに投入して再現できる起動手順、停止/再起動、バージョン確認、永続データのバックアップ・復元、旧環境への影響のない撤去手順を記載。環境変数のサンプルを公開しても秘密値を含めない。
- **完了条件:** 機能検証に加えて、ホストのグローバルPython/OSパッケージ変更なし、不要なサービス追加なし、閉域ポート、データの永続性、クリーン環境再現性を確認。未実施の項目は未検証と記載。

## このリポジトリの責務

このリポジトリを「映像を扱うOSSの実験ハブ」にする。ただし、**リポジトリ自身はRTSPサーバー/映像解析器/タイムラプスエンジンを実装しない**。既存製品の配置、設定、検証結果、相互運用条件を管理する。

```text
                          RTSP 554 / C236
                       +------------------+
                       | Tapo C236        |
                       | stream1 3K/30fps |
                       | stream2 360p/30  |
                       +--------+---------+
                                |
                     go2rtc (relay/fan-out)
                     tapo_main / tapo_sub
                         (no transcoding)
                                |
          +---------------------+----------------------+
          |                     |                      |
          v                     v                      v
  ChronoSnap             nightlight              breath-vis
  timelapse              movement/quality        motion magnification
  container profile      isolated venv           isolated uv venv
  (first PoC)            (later route change)    (later route change)
          |
          v
  local captures / MP4 (private)
```

go2rtcは**各名前付きストリームに対して必要な時にカメラへ接続し、複数利用者に配信**する。高画質と低画質は元々C236の別ストリームなので、同時に使えばカメラ側のRTSP接続も最大2つ発生し得る。「ハブ＝カメラとの接続が常に1本」とは言わない。ChronoSnapが10秒毎にアクセスするような断続的な場合、go2rtcの上流接続の開閉が増える可能性もある。必要性を測ってから `preload` を検討する。

## 公開する入力インターフェース

| 利用側 | stream1 (3K) | stream2 (360p) |
|---|---|---|
| ホストのプロセス（Python / ffprobe / VLC） | `rtsp://127.0.0.1:8554/tapo_main` | `rtsp://127.0.0.1:8554/tapo_sub` |
| 同じComposeのコンテナ | `rtsp://go2rtc:8554/tapo_main` | `rtsp://go2rtc:8554/tapo_sub` |

**契約:** カメラ専用アカウント、IPアドレスなどはgo2rtcだけが持ち、各OSSには秘密なしの安定した内部RTSP URLを渡す。画像の共有・加工は各OSSで独立。

**実測済み**: C236 `stream1` H264 2880×1620 30/1, `stream2` H264 640×360 30/1, 双方音声pcm_alaw。ただしffprobe報告値であり、持続的な実効FPSではない。go2rtcを経由して同じcodec/FPSで取り出せるかは**未検証**。

## 最初の導入: ChronoSnap

- go2rtc upstream: https://github.com/AlexxIT/go2rtc / Docker `alexxit/go2rtc:1.11.0-slim`
- ChronoSnap upstream: https://github.com/kernelkaribou/chronosnap / Docker `ghcr.io/kernelkaribou/chronosnap:3.9.1`
- ChronoSnapは**既存Web UI**でジョブ作成、撮影間隔/時刻帯、動画生成の設定を行う。自作Web UI/独自FFmpegバッチは不要。
- まず10秒間隔・夜間の短時間ジョブを手動作成し、C236からのスナップショット・動画生成・CPU/容量を測る。**録画開始・画像保存前にユーザーが許可した撮影範囲と保存期間を確認する**。
- Dockerの`profile: timelapse`はChronoSnapのみを起動対象にする。実験に参加しないOSSは停止したまま。
- 初期PoCではWeb UIをloopbackで検証したが、ユーザーは**信頼済み家庭内LANからの直接アクセスを承認済み**。実機上の `LAN_BIND_IP` のみへバインドし、ChronoSnapを家庭内のPC・スマホから利用可能にする（WAN公開は不可）。
- **ChronoSnapはAPIキーを発行するが、Web UI自体にユーザーログイン保護があるわけではない。** 同一オリジン画面はAPIキーなしでアクセス可能。外部公開しない。

## 最小実行手順（VS Code側のCodex自身が実施）

1. Docker EngineとCompose v2が既にあるか**確認のみ**。OSパッケージインストール・Dockerデーモンの設定変更・`sudo`はユーザー承認後。
2. ローカル`.env`の存在を確認。**値は出力しない**。リポジトリルートから `python3 scripts/generate_go2rtc_config.py` を実行。生成先 `data/rtsp-hub/go2rtc.yaml`。初回専用で既存設定は上書きしない。
3. `docker compose -f infra/rtsp-hub/compose.yaml config --quiet` で静的検証。イメージの取得・コンテナ起動はユーザーが開始を認めた実験のみ。
4. `docker compose -f infra/rtsp-hub/compose.yaml up -d go2rtc` で中継を起動。 `ffprobe`等でループバックの `tapo_main`・`tapo_sub` を検査。映像実データは外部へ送信しない。
5. `HOST_UID=$(id -u) HOST_GID=$(id -g) docker compose -f infra/rtsp-hub/compose.yaml --profile timelapse up -d` でChronoSnapを起動。ブラウザの `http://127.0.0.1:18088` へ接続。
6. ChronoSnapの「RTSP source」に `rtsp://go2rtc:8554/tapo_main` を入力し、`Test URL`でプレビュー。初回短時間ジョブと動画生成を実測する。画像/動画は`data/rtsp-hub/chronosnap/`内に保存。
7. 停止: `docker compose -f infra/rtsp-hub/compose.yaml --profile timelapse down`。**-vを付けない**。保存データも勝手に消さない。
8. 結果をコミット可能な匿名化済み検証レポートに記録（上流SHA/タグ、負荷、解像度、音声、周期的接続/切断、長時間安定性、プライバシー）。夜間評価も必要。
9. nightlight/breath-visは、直結からhub配信に切り替える前に、**直接映像とhub映像の等価性/フレーム遅延**を比較し、うまくいかない場合はすぐ直結へ戻せるようにする。現存の既存PoCを壊さない。

## セキュリティ制限

- このGitHubリポジトリはpublic。`.env`、`data/`、カメラIP、パスワード、RTSP源URL、室内/子供の映像をコミット・PR・外部サービスへ送らない。
- go2rtcの **HTTP APIは起動設定で無効**（`api.listen: ""`）。WebRTCも原則無効。RTSP中継TCP 8554は当面ホストloopbackだけに公開。**ポータルと選択したOSSのWeb UIは、ユーザー承認により家庭内LANの指定IPに限定して公開できる**。ルーターのポート転送、WAN公開、VPN等を含む不信頼インターフェースへの公開はしない。
- Dockerはコンテナ同士のネットワークを共有するが、ホストからの通信・Dockerコンテナ間では無認証の内部RTSP URLが使える。信頼しない外部コンテナを同じDockerネットワークへ追加しない。
- go2rtc設定は標準権限0600・保存ディレクトリ0700で生成する。ログにも秘密が出る可能性があるのでログをそのまま公開しない。
- ChronoSnap画像・DBはローカルにのみ保存。自動削除、バックアップ、保存期間、ディスク容量の監視は運用前の未解決事項。
- Dockerが旧バージョンの場合、loopback publishのアクセス制限を実機確認。LAN端末から無認証閲覧可能になっていないことを検証する。
- 生画像と解析結果は医療上の生命安全を保証しない。

## OSSプラグイン登録の方法（将来）

新しいOSSを追加する時は、OSSコードをコピーしない。以下の情報を`docs/`と独立したCompose profile（またはホストvenv用起動構成）として追加する。

| 項目 | 記録事項 |
|---|---|
| ソース | upstream URL・ライセンス・タグ/commit |
| 接続 | named RTSP stream（main/sub）、必要音声、ホスト/コンテナ |
| 資源 | CPU/GPU/メモリ/ストレージ、処理FPS |
| セキュリティ | Web UI認証・公開ポート・秘密情報・保存先 |
| 成功/失敗 | 正常例、空床等の反例、遅延・再接続 |
| 有効化 | opt-in profile、無影響で停止できること |

他OSSを評価するたびに全サービスを再構築せず、**go2rtcの2本の安定入力を再利用**するのが狙い。OS全体にサービスをばらまくのではなく、このリポジトリに検証環境・証拠・設定方針を集約する。

設計関連：マージ済みPR #1（OSS比較）、PR #2（nightlight/breath-vis初回試験）。

## 家庭内LANポータルとWeb UI公開（2026-12-20 ユーザー承認）

ユーザーは、**信頼済み家庭内LANの範囲でポータルおよび各OSSのWeb UIを直接アクセス可能にする**ことを明示的に承認した。これまでの「Web UIは127.0.0.1限定、SSH転送以外禁止」という前提は、Web UIについて撤回する。WAN公開や認証情報・録画のGitHub公開は引き続き禁止する。

- 目的：ホストの **HTTPポート80** に、稼働中のOSS一覧、起動リンク、用途、状態が見られる、分かりやすく洗練されたランディングページを設置する。別PCやスマホから利用可能にする。
- 既存のローカルポータル実装がある場合は**それを調査・継続利用**し、二重実装しない。OSSは設定ベースで追加でき、停止中は「停止中」または非表示にする。誤った「稼働中」は不可。
- 設定の例：Composeのポート割当で `${LAN_BIND_IP:-127.0.0.1}:80:80` を使い、ローカルの無追跡設定に `LAN_BIND_IP` を保持する（例のIP値そのものは公開リポジトリに書かない）。リポジトリに固定IPやホスト固有の絶対パスを埋め込まない。
- ChronoSnapをLANから使うには、Web UIの待受ポートを `LAN_BIND_IP` へ公開し、ポータル上のリンクがアクセス元PCから正しく開くことを確認する。ブラウザでのリンクに `127.0.0.1`、Dockerコンテナ内の名前 `go2rtc` を使わない。
- 無認証のChronoSnap UIには、信頼済みLANの端末がアクセスできることに注意する。必要に応じたリバースプロキシ認証を検討できるが、**このリスクを理由にユーザー承認済みのLAN公開を拒否しない**。
- RTSP再配信TCP 8554は既定でloopbackに保持してよい。LAN RTSPクライアントを追加する場合にのみ個別に公開範囲と接続制御を評価する。go2rtcの管理APIは無効のまま。
- Dockerのポート公開はホストFWを迂回する実装差があるため、**ホストの特定LAN IPへのバインド、公開中ポートの列挙、家庭内端末からの到達、外部/WANへの非到達**を検証する。ルーター/NATでのポート開放はしない。
- Docker／uv／venvによる隔離・バージョン固定・持ち運び容易な設定はこれまで通り必須。ポータルのためにホストへWebサーバーをグローバルインストールしない。

現物（GitHubに未反映の可能性があるユーザー報告）：ポータル `127.0.0.1:8090`、ChronoSnap `127.0.0.1:18088` が動作中とのこと。Codexはそれらを調査してから、**既存コンテナ・ローカル変更を壊さず**LAN向けに構成を調整する。撮影・動画生成は報告時点では未実施。
