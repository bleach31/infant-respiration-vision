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

**追加確認（2026-12-20）:** go2rtc経由でmain/subを短時間ffprobeし、H.264と元解像度を確認。初回の約5秒サンプルはmain 76/sub 77フレーム、平均FPS報告値は約15fps。LAN公開後の再試験ではChronoSnapコンテナから両方の元解像度で取得し、各126フレーム・`avg_frame_rate` 25/1だった。短時間試験間で値が変動しており、持続FPS・長時間安定性は未確認。こちらのChronoSnap「Test URL」/撮影/動画生成試験は未実施。初回のcapturesは空だったが、12:53の確認時にはcaptures内に36ファイルを確認。内容は開かず、作成元やジョブ状態も確認していない。

**breath-vis追加確認（2026-12-20）:** 専用uv環境のUIをLAN公開。要望により現在はgo2rtc `tapo_main`へ切替済み。入力フレーム2880×1620、短い処理サンプルは約6fps、単発`ps`表示はCPU約104%・RSS約462MiB。Subの前回サンプルは約31fpsだが、同条件での比較・ROI/FFTの目視・検出品質評価は未実施。閲覧終了時は上流仕様どおりworkerがidleになる。認証情報入り元設定とSub用設定は保持し、Main用設定を0600の別ファイルに作成。

**未確認:** 30分連続動作、通信断時の再接続、ChronoSnapのプレビュー/撮影/動画生成、nightlightとbreath-visの検出品質比較、3Kの長時間負荷、昼夜の画質。既存の試験結果にないものは勝手に「確認済み」にしない。

## Codexが次に実行する作業

1. 作業ツリーを壊さず最新mainの状態を確認。未コミット変更、既存の秘密`.env`・`data/`・`vendor/`は保護。
2. Docker Engine・Compose v2の有無、venv・ffprobe・Pythonの状況を確認。通常のOSS trialにはsudoインストーラを使用しない。
3. go2rtc設定を既存ローカル `.env` から生成して保持し、Composeの静的検証とPythonユニットテストを実行。結果の共有時に個人情報/認証情報を表示しない。
4. 現在の作業機ではgo2rtcの短時間中継確認済み。既存結果を [検証台帳](docs/validation.md) で確認し、必要ならユーザーの許可を得て長時間FPS・接続断/再接続・負荷を追加検証する。
5. ChronoSnap UIとコンテナからのRTSP取得は確認済み。UIの「Test URL」プレビューは未確認。撮影ジョブ・画像保存・動画生成は、撮影範囲と保存期間をユーザーに確認し、許可を得てから行う。
6. breath-visはgo2rtc `tapo_main`経由で起動済み。Main/Subを同じ条件で比較し、画角を確認してROI/波形/FFTを評価する。その後nightlightをハブ経由で比較する。既存の試験手順は [docs/trial-nightlight-breath-vis.md](docs/trial-nightlight-breath-vis.md) と [docs/evaluation-plan.md](docs/evaluation-plan.md)。
7. すべて**pass/fail/unknown・証拠・未実施理由**を分けてレポート。サービス常駐/配布/無断main変更はしない。

## 必須の安全境界

- 公開GitHubなので秘密`.env`、IP、RTSPのユーザー名/パスワード、乳児の画像・録画・室内情報をコミットしない。匿名化しても生ログや写真を安易に公開しない。
- **ポータルと選択したWeb UIは信頼済み家庭内LANからのHTTPアクセスを許可。** 公開先はローカル設定の `LAN_BIND_IP` に限定し、全インターフェース `0.0.0.0`、WAN・ルーターのポート開放・ゲスト/不信頼LANへの公開は禁止。go2rtcのRTSPは当面loopbackのままでもよい。API/WebRTCは引き続き原則無効。ChronoSnapはUIにログイン認証がないため、家庭内LANの端末からは閲覧できる点を承知した上で最小範囲で運用。
- Pythonの依存はvenv/uvで隔離。Dockerの起動・OSパッケージ導入・サービス変更は確認してから実施。既存環境を汚染しない。
- 画像の周期的運動は医学的な呼吸・換気の保証ではなく、無呼吸・SIDS・窒息を検知できると主張しない。

[RTSPハブ詳細](docs/rtsp-oss-hub.md) · [元のOSS調査](docs/oss-survey-2026-12-19.md) · [実機検証台帳](docs/validation.md)

## 2026-12-20追記：LANポータルの実装・公開

ユーザー指定の家庭内LANのホストHTTPルート（ポート80）に、現在稼働中のOSSへ移動できる**見やすくクールなランディングページ**を設ける。既存実装の有無を最初に確認し、重複開発を避ける。稼働中のサービス名、用途、アクセスボタン、状態を表示。停止中/未導入の場合は誤って「稼働中」と表示しない。

家庭内LAN公開は実機で確認済み。LAN bind addressはignored `data/rtsp-hub/compose.env`にだけ保存し、公開リポジトリへIPを記載しない。

- ポータルはホストのHTTP port 80、ChronoSnap UIは18088でアクセス可能。既存nightlight UIもHTTP到達可能。RTSP 8554はloopbackのまま、go2rtc API/WebRTC listenerは無効。
- ポータルはChronoSnap/nightlight/breath-visのプロセス/コンテナ状態とHTTP到達性、go2rtcのTCP listenerを確認し、3サービスの固定起動/停止操作に対応。ChronoSnap停止は撮影スケジュールを止める。
- LANブラウザからbreath-visの起動・停止を確認。標準UIでMain (3K)/Sub (360p)タブを表示し、両方へ切替可能。終了時はMainを選んで起動状態へ戻した。検出品質は未評価。
- controllerはport 8093でLAN_BIND_IPにbindし、breath-vis固定entrypoint、nightlight専用venv、ChronoSnap固定Compose serviceのみ操作する。Docker socketをコンテナへ渡さず、Docker group権限は固定Composeコマンドに限る。APIは無認証LAN操作でOrigin検査は認証ではない。手動起動で、自動起動/systemd登録なし。
- nightlightの新規controller起動はdebug画像とreference-capture flagを`/dev/shm`へ一時保存し、停止時に消去。既存nightlightプロセス/`.env`は変更せず、現在の入力経路と既存データも触らない。既存プロセスの専用venv/一時debug設定が確認できない場合、ポータルは警告を出し、将来起動分だけ専用venvとRAM一時保存を使う。
- controllerのstatusと、既にrunningのChronoSnap/nightlightに対する冪等Start、Origin拒否403、LANブラウザ表示を確認。停止や停止状態からの起動は、既存ChronoSnap capturesの由来/ジョブ状態が不明なため未実施。現行nightlightのruntime隔離・debug保存先も未確認で、controllerからの自動再起動はしていない。
- UFWはinactiveで、ホストFW・ルーター設定は変更していない。WAN/ゲストネットワークからの非到達は外部確認していない。
- 初回確認時のcaptures/timelapsesは空。12:53の確認時にはcapturesに36ファイルを確認したため、現在の保存状態は「空」ではない。ファイル内容・作成元は確認せず、こちらから作成/削除もしていない。ChronoSnapの「Test URL」プレビューとタイムラプス生成は引き続き未確認。

## Camera Viewer

TapoWeb を go2rtc 経由の HLS と ONVIF 制御に接続した。実機試験、照明の未検証事項、移植手順は [Camera Viewer](docs/camera-viewer.md) を参照。PTZ 試験後は元位置へ復帰済み。
