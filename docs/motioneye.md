# motionEye：5秒ごとの寝相撮影
[公式 motionEye 0.44.0](https://github.com/motioneye-project/motioneye/releases/tag/0.44.0) の単独Compose profile。ChronoSnapとは別のデータを使う。ポータルの起動／停止はmotionEyeだけを操作する。初期状態はカメラ無効で、起動するだけでは撮影しない。一度カメラを有効にすると次回起動時も再開する。

## 初回だけ（リポジトリのルートで）
専用の空ディレクトリに、初期管理者・閲覧者の異なるパスワードと無効なカメラプリセットを作成する。既存の設定・パスワードは上書きしない。公開前に2アカウントの認証設定を必須にする。秘密・画像をGitへ入れない。

```sh
umask 077
D="$PWD/data/rtsp-hub/motioneye"
mkdir -m 700 -p "$D/config" "$D/media" "$D/handoff"
IMG=ghcr.io/motioneye-project/motioneye:0.44.0@sha256:7da31d62e6c46ee8b61280f872801e429ec6f3db81bb23aca11c83863939cade
docker pull "$IMG"
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" --entrypoint python3 \
  -v "$PWD/infra/rtsp-hub/motioneye/bootstrap.py:/bootstrap.py:ro" \
  -v "$D/config:/etc/motioneye" -v "$D/handoff:/handoff" \
  --tmpfs /var/lib/motioneye -e PYTHONDONTWRITEBYTECODE=1 "$IMG" /bootstrap.py init
```

ローカルの所有者だけが `data/rtsp-hub/motioneye/handoff/access.txt` を読む。チャットに貼らない。ポータルの起動後、管理者はadmin、閲覧者はuserでログイン。設定画面で変更したら初期ファイルのパスワードは古くなる。WAN公開禁止。信頼済みLANのHTTPでのみ使用し、ルーターのポート転送はしない。WAN・ゲスト・不信頼LANには公開しない。UIはホストのLAN IP:18090のみ、Motionの制御・配信ポートは外に公開しない。

## 撮影・動画の作り方
1. ポータルからmotionEyeを起動し、画面を開いてadminでログイン。
2. 設定で「Sleep timelapse」を有効にして適用。プリセットはgo2rtcのtapo_sub、Still ImagesのInterval Snapshots＝5秒。ユーザーが有効化するまで録画しない。音声は記録しない。
3. 撮影だけ止めるには、カメラ自体は有効のままStill ImagesのCapture ModeをManualにして適用。カメラ枠の写真一覧で対象の日付からタイムラプスを選択。全コマを使う場合は抽出間隔を1秒にし、再生FPS（例24）を選び、MP4を保存する。撮影間隔と再生FPSは別。日付またぎは写真のグループ別。保存後に必要ならカメラを無効にして適用。次回はCapture ModeをInterval Snapshotsに戻す。ユーザーの撮影結果で実効間隔を確認する。
4. ポータル「停止」はこのコンテナだけを止める。写真・設定は残る。`data/rtsp-hub/motioneye/media` の容量は所有者が管理する。撮影が続く前に空き・保存期間を確認する。

### 一晩分を全コマ残したいとき
5秒で8時間なら最大5,760枚。[0.44.0の写真一覧からの生成](https://github.com/motioneye-project/motioneye/blob/0.44.0/motioneye/mediafiles.py#L772-L797)は写真名を1つのシェル引数にまとめるため、日付フォルダを丸ごと選ぶとOSの引数長制限で失敗する場合がある。写真が失われたわけではない。GUIで使う分は短区間または抽出間隔を広げる。撮影を5秒に保って**全コマ**使う場合は、標準同梱FFmpegのglob入力で日別に書き出せる（下の日付は実際の撮影日に変更）。カメラを無効、サービスは起動した状態で実行する。

```sh
DAY=2026-12-23
docker compose --env-file data/rtsp-hub/compose.env -f infra/rtsp-hub/compose.yaml --profile motioneye exec -T motioneye \
  ffmpeg -nostdin -n -framerate 24 -pattern_type glob -i "/var/lib/motioneye/Camera1/$DAY/*.jpg" \
  -an -c:v libx264 -pix_fmt yuv420p -movflags +faststart "/var/lib/motioneye/sleep-$DAY.mp4"
```

日付をまたげば2日分をそれぞれ実行。出力は `data/rtsp-hub/motioneye/media/sleep-日付.mp4`、JPEGはそのまま。これは利用者用の手順で、今回のデプロイ時に実行しない。
