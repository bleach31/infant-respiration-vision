# 引き継ぎ — RTSP OSSハブとC236実機PoC

更新: 2026-12-20 JST。対象: Ubuntu上の `~/infant-respiration-vision` / VS Code Codex。

**今の正本:** [README.md](README.md)、[RTSPハブ構成・実機試験](docs/rtsp-oss-hub.md)、[AGENTS.md](AGENTS.md)。このファイルは作業の入り口と状態要約。Codexはコマンドを手動コピペさせず、アクセス可能な端末で直接実行する。

## 現在の意思決定

- リポジトリをRTSP OSSの共通実験ハブとして運用。**go2rtcによる映像fan-out**を中核とし、ChronoSnapを最初の追加OSSとして試す。
- 呼吸様運動観察は引き続きnightlight / breath-visで既存機能を比較。映像共有経由に切り替える前に直結との等価性を測る。
- 自作動画処理/新規Web UI/独自タイムラプス・呼吸検出器を作らない（[設計原則](docs/design-principles.md)）。
- PR #1（OSS設計）・#2（nightlight/breath-vis起動手順）は**mainにマージ済み**。PR #3のgo2rtc＋ChronoSnap構成もmainに統合する。既存の歴史的SHAやブランチを現在の正本とみなさない。
- ユーザーはローカルコマンド操作をVS Code Codexに委任。ブランチ・実機状態は必ず現物から確認する。
- **2026-12-20、家庭内LANでのWeb UI公開をユーザーが明示的に承認。** 「loopback限定なのでLAN公開できない」という古い指示は撤回。対象はランディングページおよび必要なOSSのWeb UI。WAN・ゲストネットワークへの公開は禁止。

## Tapo C236の確認済み事項

`python3 scripts/probe_camera.py --stream stream1/stream2` をUbuntu上で実行済み。

| 元ストリーム | 接続 | 映像 | ffprobe FPS報告値 | 音声 |
|---|---|---|---|---|
| stream1 | OK | H.264 2880×1620（3K） | 30/1 | pcm_alaw |
| stream2 | OK | H.264 640×360 | 30/1 | pcm_alaw |

**未確認:** 連続動作の実効FPS、go2rtc中継接続、ChronoSnapの画像/動画生成、nightlight/breath-vis実機での呼吸様運動認識、3K負荷、昼夜の画質。既存の試験結果にないものは勝手に「確認済み」にしない。

## Codexが次に実行する作業

1. 作業ツリーを壊さず最新mainの状態を確認。未コミット変更、既存の秘密`.env`・`data/`・`vendor/`は保護。
2. Docker Engine・Compose v2の有無、venv・ffprobe・Pythonの状況を確認。通常のOSS trialにはsudoインストーラを使用しない。
3. go2rtc設定を既存ローカル `.env` から生成して保持し、Composeの静的検証とPythonユニットテストを実行。結果の共有時に個人情報/認証情報を表示しない。
4. ユーザーが許可した範囲でopt-in go2rtcを起動。 `rtsp://127.0.0.1:8554/tapo_main` / `tapo_sub` を元ストリームと比較し、映像取得・FPS・接続回数/負荷/再接続を測る。
5. go2rtcを再利用するChronoSnapを起動し、`rtsp://go2rtc:8554/tapo_main` でプレビュー、短時間ジョブ、タイムラプス完成を確認。撮影前に寝床の映り込み・保存期間・ディスク使用を確認する。
6. 次にnightlightとbreath-visの順にハブ経由を評価。既存の試験手順は [docs/trial-nightlight-breath-vis.md](docs/trial-nightlight-breath-vis.md) と [docs/evaluation-plan.md](docs/evaluation-plan.md)。
7. すべて**pass/fail/unknown・証拠・未実施理由**を分けてレポート。サービス常駐/配布/無断main変更はしない。

## 必須の安全境界

- 公開GitHubなので秘密`.env`、IP、RTSPのユーザー名/パスワード、乳児の画像・録画・室内情報をコミットしない。匿名化しても生ログや写真を安易に公開しない。
- **ポータルと選択したWeb UIは信頼済み家庭内LANからのHTTPアクセスを許可。** 公開先はローカル設定の `LAN_BIND_IP` に限定し、全インターフェース `0.0.0.0`、WAN・ルーターのポート開放・ゲスト/不信頼LANへの公開は禁止。go2rtcのRTSPは当面loopbackのままでもよい。API/WebRTCは引き続き原則無効。ChronoSnapはUIにログイン認証がないため、家庭内LANの端末からは閲覧できる点を承知した上で最小範囲で運用。
- Pythonの依存はvenv/uvで隔離。Dockerの起動・OSパッケージ導入・サービス変更は確認してから実施。既存環境を汚染しない。
- 画像の周期的運動は医学的な呼吸・換気の保証ではなく、無呼吸・SIDS・窒息を検知できると主張しない。

[RTSPハブ詳細](docs/rtsp-oss-hub.md) · [元のOSS調査](docs/oss-survey-2026-12-19.md) · [実機検証台帳](docs/validation.md)

## 2026-12-20追記：LANポータルの実装・公開

ユーザー指定の家庭内LANのホストHTTPルート（ポート80）に、現在稼働中のOSSへ移動できる**見やすくクールなランディングページ**を設ける。既存実装の有無を最初に確認し、重複開発を避ける。稼働中のサービス名、用途、アクセスボタン、状態を表示。停止中/未導入の場合は誤って「稼働中」と表示しない。

外部AIからのユーザー報告（このリポジトリのGitHub HEADでは未検証）：ポータルはホスト127.0.0.1:8090、ChronoSnapは127.0.0.1:18088で起動し、RTSP中継とコンテナからの映像取得は確認できたとのこと。画像撮影・動画生成は未実施。**この報告を正本の検証完了として転記せず、実機で再確認する。**

Codexはローカル作業ツリーと現在の起動コンテナを調べ、既存のポータルを活用してLANバインド・UIリンクの修正を行う。公開リポジトリへIPや映像を登録せず、ローカル設定 `LAN_BIND_IP` を利用する。利用者のブラウザから実際に開けることまで確認し、ファイアウォールとDockerのポート公開状況を検査する。ポータルのみが動作しているのに他のOSSを「稼働中」と表示しない。
