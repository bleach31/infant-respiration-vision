# ChronoSnap 5s（任意、標準版と独立）

家庭内LAN専用。ポータルの **ChronoSnap 5s → 起動 → Open workspace**。標準版 (:18088) と motionEye (:18090) の設定・撮影データとは別。初期状態はジョブ0件なので、起動だけでは撮影しない。

1. 新規ジョブで RTSP を選び、同じCompose内の `rtsp://go2rtc:8554/tapo_main`（高画質）を入力。間隔5秒、必要な開始・終了時刻で保存する。
2. 5秒未満は登録・更新不可。5秒は目標間隔で、カメラ応答、並列ジョブ、CPU負荷などで遅延・欠測し得る。
3. 写真からMP4を作る操作は通常版と同じ。保存は専用の `data/rtsp-hub/chronosnap-5s/{captures,timelapses,state}`。終了時はまずジョブを無効化してからポータルで停止する。アプリ停止だけでは有効なジョブが次回起動時に再開し得る。
4. UIにログインはない。家族内で信頼するLANアドレスだけにbindし、転送・WAN・共有トンネルに公開しない。写真・パスワード・カメラ直接URLをGitに含めない。

## 構築・取り消し（リポジトリ直下）

既存go2rtcと同じComposeネットワークを再利用。通常版 3.9.1 と同じ固定imageに、追加/編集時の下限・新規画面の初期値・スケジューラーのチェック間隔のみ変更する。標準版は改変しない。

```sh
mkdir -p data/rtsp-hub/chronosnap-5s/{captures,timelapses,state}
docker compose --env-file data/rtsp-hub/compose.env -f infra/rtsp-hub/compose.yaml --profile chronosnap-5s build chronosnap-5s
```

専用ディレクトリをHOST_UID/GIDが書けるようにしてから既存のポータル制御を使う。UIは `LAN_BIND_IP:18091`。取り消す場合はこのサービスだけを停止する。写真・DBは削除されない。
