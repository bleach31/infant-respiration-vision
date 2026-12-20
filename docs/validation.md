# 実機検証台帳

正例だけで合格としない。実施したものだけ「済」に更新する。証跡にカメラ認証情報・実IP・乳児の画像を含めない。

| ID | 検証 | 現状 |
|---|---|---|
| P0-01 | Tapoアプリ初期設定とカメラ専用アカウント | 未実施 |
| P0-02 | stream1/stream2 RTSP接続・codec・解像度・fps | 直接接続を2026-12-20に確認（H.264、2880×1620 / 640×360、ffprobe報告30/1）。同日にgo2rtc経由も短時間確認し、H.264と解像度を維持。約5秒サンプルはmain 76/sub 77フレーム、平均FPS報告値約15fps。持続FPSは未確認 |
| P0-03 | 昼夜・暗視映像の取得 | 未実施 |
| P0-04 | 20秒音声なし映像のローカル記録 | 未実施 |
| P0-05 | 30分連続取得と通信断時の振る舞い | 未実施 |
| P0-06 | 据え置き時の下向きチルト角・ONVIF/PTZ | 未実施 |
| P1-01 | breath-vis合成デモ | 未実施 |
| P1-02 | C236ライブ映像とROI設定 | 一部実施: breath-visでMain 3K入力を短時間処理。ROI/波形/FFTの目視評価は未実施 |
| P1-03 | 赤外線映像での周期信号の観察 | 未実施 |
| P1-04 | 空床・人形・照明変動・圧縮ノイズの反例 | 未実施 |

呼吸様運動の検出は医学的な呼吸確認ではない。危険な遮蔽や呼吸妨害を乳児で試験しない。

## RTSPハブ・ChronoSnap初回実機検証（2026-12-20）

### 構成と接続

| 項目 | 結果 |
|---|---|
| Python / ffprobe | Python 3.12.3、ffprobe 6.1.1 |
| Docker CLI / Compose v2 | Docker 29.1.3、Compose 2.40.3（ユーザー承認後に導入） |
| イメージ固定 | go2rtc 1.11.0-slim、ChronoSnap 3.9.1、BusyBox 1.36.1。Composeにタグとsha256 digestを固定 |
| Compose検証 | `config --quiet`成功。`timelapse` / `portal` profileを含めて検証。bind mountは相対パスで、アプリ設定・状態・メディアはリポジトリ内`data/` |
| 秘密設定 | `data/rtsp-hub/go2rtc.yaml`が存在し、通常ファイル・0600・Git ignoreを確認。内容は出力・記録していない |
| go2rtcのmain | H.264、2880×1620。5秒程度のサンプルは76フレーム、`avg_frame_rate` 15000/1001、`r_frame_rate` 25/1 |
| go2rtcのsub | H.264、640×360。5秒程度のサンプルは77フレーム、`avg_frame_rate` 15000/1001、`r_frame_rate` 25/1 |
| ChronoSnapからのRTSP取得 | コンテナ内ffprobeでmainを取得。H.264、2880×1620、5秒程度で76フレーム |
| LAN公開後の再確認 | ChronoSnapコンテナからmain/subを再取得。両方H.264、元解像度を維持。`-read_intervals %+5`の短時間試験は各126フレーム、`avg_frame_rate` / `r_frame_rate` は25/1。以前の短時間試験（約15fps）と差があるため、持続FPSは未確定 |
| ChronoSnap UI | ループバックHTTPで200応答。UIの「Test URL」操作によるプレビューは未確認 |
| go2rtc再起動 / Compose再作成 | 再起動後にmainを再取得。digest固定後の全profile再作成後も、UIとRTSP入力が利用可能 |
| 複数クライアント | `tapo_main`をffprobe 2クライアントで同時取得し、各10秒で152フレーム。go2rtcコンテナ内の同ストリーム上流RTSP接続は1本を観測 |
| go2rtcリソース | 2クライアント試験中の短時間サンプルでCPU 0.86%、メモリ約8.4 MiB。全サービス再作成後のアイドル時は0.00% / 約4.3 MiB |
| アイドル時リソース | ChronoSnap 0.34% / 約44.6 MiB、ポータル0.00% / 約0.6 MiB（単発の`docker stats`。撮影・負荷試験の値ではない） |
| RTSP/API/WebRTC listener | go2rtcコンテナ内ではTCP 8554のみlisten。API 1984とWebRTC 8555のTCP/UDP listenerなし |
| ホスト公開ポート（初回loopback検証時） | Compose由来は8554、18088、8090で、すべて`127.0.0.1`限定。1984/8555のホストport mappingなし。LAN公開後の状態は下記参照 |
| ポータル（初回loopback検証時） | HTTP 200応答を確認。初回は統合ブラウザからloopback接続できず視覚確認未実施。LAN公開後の確認は下記参照 |
| 保存データ（初回検証時） | ChronoSnapのcaptures/timelapsesはファイル数0。こちらの検証で撮影ジョブは作成していなかった（当時の記録） |
| ユニットテスト | `python3 -m unittest discover -s tests -v`、21件成功 |

短時間サンプルの`avg_frame_rate`は初回約15fps、LAN公開後の再試験は25fpsと一定しなかった。30fpsの持続配信や、フレーム単位の完全な直結/中継等価性を示すものではない。解像度・codec維持と複数クライアントへのfan-outは確認したが、30分連続、通信断時の再接続、画質評価、ストリームごとの長時間上流接続数は未検証。

ChronoSnapはRTSP URLをコンテナから取得できるところまで確認した。UIの「Test URL」プレビュー、撮影スケジュール、画像保存、MP4生成、ディスク使用量、再起動後の撮影継続性は未検証。撮影範囲と保存期間の確認前なので、撮影ジョブを作成していない。

### ホスト環境・移植性

- Docker導入はユーザー承認後にAPTで実施。`docker.io` 29.1.3、`docker-compose-v2` 2.40.3に加え、`containerd`、`runc`、`bridge-utils`、`pigz`、`ubuntu-fan`が導入された。`docker`、`containerd`、`ubuntu-fan`はactive/enabled。`ubuntu-fan`はパッケージ導入時の副作用として確認したもので、無効化・削除していない。
- ユーザーの依頼により`docker`グループへ追加済み。このグループは実質root相当であり、現在のVS Codeセッションへの反映には再ログインが必要。検証時は`sg docker`を使用した。
- 作業中にホストのグローバルPython依存を追加していない。既存のPython/ffprobeを利用。
- 公開ポートのloopback制約はCompose設定と実際のport mappingで確認。別の既存UI port 8848は非loopback listenのまま存在し、この作業では変更していない。
- clean cloneからの再構築、およびバックアップ/復元は文書化のみで実地未検証。Compose停止後の実データ保持も、保存データがまだないため未検証。設定ファイル・保存ディレクトリの相対配置とGit ignoreは確認済み。

### 未実施

- ChronoSnap「Test URL」プレビュー、撮影ジョブ、画像/タイムラプス保存。
- nightlight / breath-visをgo2rtc経由に変更しての比較、呼吸様運動検出品質の比較。
- 接続断・自動再接続、長時間安定性、夜間映像品質、保存容量、バックアップ/復元、クリーンな別PCでの再現。

## 家庭内LANポータル・UI公開（2026-12-20）

| 項目 | 結果 |
|---|---|
| LAN_BIND_IP | ignored `data/rtsp-hub/compose.env`に0600で保持。ホストに割り当てられた指定LAN interface addressと一致。実IPはこの公開台帳に記載しない |
| Composeの公開範囲 | ポータル `LAN_BIND_IP:80→8080`、ChronoSnap `LAN_BIND_IP:18088→8080`。go2rtc RTSP 8554はloopbackのまま。1984/8555はホストへ公開せず、`0.0.0.0`へのbindなし |
| listener確認 | port 80と18088は指定LAN interfaceにのみbind。既存nightlight UI port 8848、breath-vis UI port 8092、制御API port 8093も指定interfaceでHTTP到達可能 |
| ホストFW/ルーター | UFWはinactive。ホストFW・ルーター設定は変更していない。WAN/ゲストネットワークからの非到達は外部端末から実測しておらず、未確認 |
| LANブラウザ | ブラウザでポータルのHTTP rootとChronoSnap UIをLAN URLから開けることを確認。HTTP応答も200。リンク先はアクセス元hostnameを利用し、ChronoSnap/nightlightへ到達 |
| 状態表示 | ポータルはChronoSnap/nightlightのHTTP到達性、breath-vis controllerのプロセス/health、内部CGIからgo2rtcのTCP 8554 listenerを確認。今回の操作後はChronoSnap/nightlight=`HTTP REACHABLE`、go2rtc=`RTSP PORT OPEN`、breath-vis=`RUNNING`、Motion=`NOT INSTALLED`。breath-vis停止中はリンクを無効化し、停止状態を表示 |
| スマートフォン幅 | 390px viewportで一列レイアウト・横方向overflowなし、header縦積みを確認。ダークテーマ、外部リソースなし |
| ChronoSnap認証 | UIにはログイン保護がない。ユーザー承認済みの信頼LANに限って公開。LAN内の他端末から閲覧できることは既知のリスク |
| WAN公開 | ルーターのポート転送やWAN公開設定は行っていない。外部ネットワークからの到達性テストは未実施 |
| メディア | 初回検証時はcaptures/timelapsesとも空。12:53 JSTの後続確認ではcapturesに36ファイルを確認。中身は開かず、ジョブ/作成元は未確認。今回のbreath-vis再起動ではChronoSnapのファイルを作成・削除・閲覧していない |

ポータルのUI状態はHTTP到達性、go2rtc状態はRTSP TCP portのlisten有無であり、OSS内部の機能健全性やnamed streamの配信正常性を保証しない。go2rtcの管理APIを有効化せず、追加の状態判定は行わない。カメラ映像プレビュー、撮影、タイムラプス生成は引き続き未実施。

## breath-vis 起動・go2rtc入力確認（2026-12-20）

| 項目 | 結果 |
|---|---|
| 実行方式 | 固定SHAのupstream checkoutと専用uv環境を使用。host-global Python変更、Docker化、systemd登録なし |
| UI | `http://<LAN_BIND_IP>:8092/`でHTTP 200。`/healthz`は正常 |
| 入力設定 | 既存のカメラ認証情報入り単入力設定を保持。Sub用`data/breath-vis-go2rtc-config.yaml`とMain用`data/breath-vis-go2rtc-main-config.yaml`を別々に作成し、両方0600。この直接起動試験ではMain用を使用 |
| Sub入力の短時間試験 | 640×360、約31fps、worker status=`streaming`、エラーなし。閲覧終了後は上流仕様どおりstatus=`idle` |
| Main入力の短時間試験 | 2880×1620、8秒で48フレーム進行（約6fps、FPS EMA 6.0）、エラーなし。単発`ps`表示はCPU約104%・RSS 473132 KiB（約462 MiB）。長時間負荷ではない |
| ブラウザ表示 | 共有ブラウザは非表示状態で、UI側のtelemetry pollが止まりバッジは`connecting`のまま。API telemetryではMain workerのフレーム処理を確認 |
| 評価・保存 | Main/Subは同一条件で比較しておらず、ROI/Ref Boxの目視調整、波形/FFT品質、合成デモ、呼吸様運動の正確性は未評価。処理フレームはRAM上。保存操作は行わず、画像/動画ファイルを生成していない |

起動コマンド（リポジトリルートから）:

```sh
cd vendor/breath-vis
../../data/uv-venv/bin/uv run --locked --python 3.12 breath-vis --config ../../data/breath-vis-go2rtc-main-config.yaml
```

この直接起動プロセスは後述のポータル制御へ引き継いだ。自動起動やsystemd登録は設定していない。HTTP UIサーバーは稼働を継続するが、映像処理はUIを開いている間だけ行い、無閲覧時は上流仕様によりidle停止する。既存の単入力設定は変更せず保持する。

## breath-vis LANポータル制御・Main/Sub選択（2026-12-20）

| 項目 | 結果 |
|---|---|
| 設定 | `data/breath-vis-go2rtc-dual.yaml`を新規生成、0600。Main/Subの2入力だけを含み、RTSP credentialsは含まない。既存の単入力設定は変更せず保持 |
| 分離・公開範囲 | breath-vis本体は専用`vendor/breath-vis/.venv`、controllerは同じ専用venvのPython標準ライブラリで実行。UI 8092とcontroller 8093はローカル`LAN_BIND_IP`にbind。Docker socket、shell経由の任意コマンド実行、systemd登録なし |
| Portal操作 | LANブラウザから起動・停止を操作。開始後`RUNNING`、停止後`STOPPED`とリンク無効化を確認。作業終了時は、作業前と同じくcontroller管理下で起動状態に復帰 |
| 入力選択 | breath-vis標準画面に`Tapo C236 Main (3K)`と`Tapo C236 Sub (360p)`タブが表示され、Subへ切替後Mainへ戻せることを確認。初期表示はMain |
| API制御 | 正規portal Originからstatus/start/stopを確認。無関係なOriginのPOSTは403。controllerは固定したbreath-vis実行ファイルとconfig pathだけを使い、状態・アプリログはignored `data/breath-vis-control/`に0600で保持 |
| 再現・自動起動 | 設定生成: `python3 scripts/generate_breath_vis_config.py --go2rtc-streams --output data/breath-vis-go2rtc-dual.yaml`。controller起動: `vendor/breath-vis/.venv/bin/python scripts/breath_vis_controller.py`。controllerは自動起動せず、手動で起動/終了する。ホストのPython package、systemd、FW、routerの変更なし |
| メディア・品質 | Main/Sub UI確認は表示のみ。画像や動画の保存・ChronoSnap操作はなし。呼吸様運動の検出品質、長時間動作、Main/Sub同条件性能比較は未評価 |

LAN制御APIは無認証で、Origin検査は認証ではない。信頼LANの利用者は操作できる。WAN/guest networkからの到達性は実機で未確認。controller再起動中もbreath-visを維持し、状態ファイルから稼働プロセスを再検出して停止/起動できることを確認。controller自体は自動起動しない。

ChronoSnapのcapturesディレクトリは12:53 JST時点で36ファイルを含む。ファイル内容を開かず、作成元やジョブ状態は未確認。以前の「capturesは空」という記録は初回確認時の履歴として扱う。

## ChronoSnap / nightlight ポータル操作（2026-12-20）

| 項目 | 結果 |
|---|---|
| 実装 | 既存controllerに固定サービス操作を追加。ChronoSnapは`docker compose ... --profile timelapse up -d chronosnap` / `stop chronosnap`のみ、nightlightは専用venvの`nightlight.tracker` / `nightlight.web`のみを操作。任意コマンド引数やコンテナへのDocker socket mountなし |
| 環境分離 | Compose起動時に現在のUID/GIDを渡す。docker groupはComposeの固定コマンドにだけ使用し、breath-vis/nightlightの子プロセスへ権限継承しない。nightlightの将来のcontroller起動は専用venvを使う |
| データ保護 | `.env`とRTSP入力設定は変更しない。新規controller起動時のnightlight debug画像とreference-capture flagだけは`/dev/shm`上のユーザー専用ディレクトリへ一時保存し、停止時に消去。`/dev/shm`がtmpfs mountであることを確認。既存プロセスや既存メディアは変更/閲覧/削除していない |
| ユニット/静的検証 | `python3 -m unittest discover -s tests -v`で29件成功。`py_compile`とCompose `config --quiet`成功。RuffとNode.jsは未導入のため実行していない |
| LAN API | 新status endpointはHTTP 200。ChronoSnap/nightlightの既に稼働中の状態でStartを呼ぶとHTTP 200のまま状態維持（冪等）。無関係なOriginのPOSTは403 |
| ブラウザ | LANポータルで3サービスすべて`RUNNING`、リンク有効、各Startはdisabled/Stopはenabledを確認。スマートフォン相当の狭い260px viewportで横overflowなし |
| ChronoSnap / nightlightのstop・停止状態からのstart | **未実施**。ChronoSnapのcaptures 36件の作成元/ジョブ状態が不明なため停止せず、nightlightも既存処理を中断しない。APIとUIの操作経路は実装・静的/冪等動作を確認したが、実停止・再起動は未検証 |
| 既存nightlight runtime | 既存tracker/Web UIはrunningかつHTTP応答あり。ただし稼働プロセスの専用venv起動とRAM debug overrideは確認できず、statusは`isolation=unverified` / `debug_frames=persistent-or-unverified`。既存プロセスは再起動せず、設定・出力・入力経路を保持。将来controllerから新規起動する場合だけ専用venvとRAM一時保存を使う |
| 入力経路 | 現在のnightlight `.env` / RTSP入力は変更していない。go2rtc経由への比較切替・検出品質評価は別途未実施 |

停止ボタンはサービスを止める。ChronoSnapではスケジュール撮影も停止するため、既存ジョブや保存状況を確認してから操作する。すべての操作APIは信頼済み家庭内LAN上で無認証であり、Origin/Host検査は認証ではない。WAN公開・ルーターのポート開放は行っていない。
