# Camera Viewer

TapoWeb を go2rtc の既存ストリームに接続する追加サービス。映像は
`tapo_main` / `tapo_sub` から取得し、FFmpeg が HLS に変換する。
ONVIF は別接続で PTZ とプリセットを操作する。スナップショットと手動録画も
go2rtc の入力を使う。go2rtc の設定や既存コンテナは変更しない。

## 選定

| OSS | 外部 RTSP | PTZ | ライト | Docker |
|---|---|---|---|---|
| [TapoWeb](https://github.com/DilshanHarshajith/TapoWeb) | 標準はカメラ直結。差分で go2rtc に固定 | ONVIF、プリセット | Tapo ローカル API。機種依存 | 対応 |
| [Frigate](https://docs.frigate.video/configuration/cameras/) | 手動 URL と restream を設定可能 | [ONVIF の画面操作](https://docs.frigate.video/usage/live/) | 専用操作は資料で確認できず | 対応 |

TapoWeb は軽量な既存 UI とライト制御を再利用できるため採用した。
Frigate は検出処理や内蔵 go2rtc の構成も伴う。既存ハブへの変更を避けるため
今回は導入しない。TapoWeb は GPL-3.0 の固定サブモジュール
`abe425bc5e31bb0cfac9cc1ac5b1a7cb64e5bcf8`。
変更は `infra/rtsp-hub/camera-viewer/tapoweb.patch` に集約する。
入力の固定、画質切替、PTZ の停止保護、認証失敗後の再試行防止を追加した。
LAN 認証と操作 API の保護は同ディレクトリの起動ラッパーで行う。

## 導入

Docker Engine、Compose v2、Python 3 と Git が必要。ホストへのパッケージ追加は行わない。
既存の go2rtc とローカル設定を保持する。

1. 新しいチェックアウトでは `git submodule update --init third_party/TapoWeb` を実行する。
2. [ハブの手順](rtsp-oss-hub.md)に従い、無追跡の `.env`、`data/rtsp-hub/go2rtc.yaml`、
   `data/rtsp-hub/compose.env` を用意する。公開する信頼済み LAN のアドレスを
   `LAN_BIND_IP` に設定する。既存ファイルは上書きしない。
3. リポジトリ直下で次を実行する。

```sh
python3 scripts/generate_camera_viewer_env.py
python3 scripts/generate_viewer_access.py
export HOST_UID="$(id -u)" HOST_GID="$(id -g)"
docker compose --env-file data/rtsp-hub/compose.env -f infra/rtsp-hub/compose.yaml --profile camera-viewer config --quiet
docker compose --env-file data/rtsp-hub/compose.env -f infra/rtsp-hub/compose.yaml --profile camera-viewer build camera-viewer
docker compose --env-file data/rtsp-hub/compose.env -f infra/rtsp-hub/compose.yaml --profile camera-viewer up -d --no-deps camera-viewer
```

ポータルの Camera Viewer カードから起動・停止できる。操作には LAN 制御サービス（8093）が必要。
起動時は作成済みのビューアイメージを使用し、他サービスの起動やビルドは行わない。

ポータルの Camera Viewer、または `http://<LAN_BIND_IP>:18089/` を開く。
認証情報は無追跡の `data/rtsp-hub/camera-viewer-access.env` にある。
HTTP Basic 認証は暗号化されないため、信頼済み LAN のみで使う。
WAN 公開、ルーターのポート転送、ゲスト LAN への公開は禁止。
IP と認証情報を Git に登録しない。

ライトと昼夜モードには Tapo アプリのアカウントパスワードが別途必要。
使用する場合は保護されたローカル `.env` に `TAPO_CLOUD_PASS` を設定し、
既存の `camera-viewer.env` を退避した上で生成器を再実行する。
ビューアだけを再作成すると設定が反映される。Tapo ログイン失敗後は
繰り返し操作せず、設定とロック解除までの待機時間を確認する。
実際の照明や画角を変える操作は周囲の確認後に行う。

```sh
docker compose --env-file data/rtsp-hub/compose.env -f infra/rtsp-hub/compose.yaml --profile camera-viewer stop camera-viewer
docker compose --env-file data/rtsp-hub/compose.env -f infra/rtsp-hub/compose.yaml --profile camera-viewer start camera-viewer
```

設定・認証情報・録画は `data/rtsp-hub/` 配下に保持する。録画は既定で開始しない。
移行時はサービスを停止し、これらのファイルを暗号化した媒体で移す。
バックアップに映像や認証情報が含まれる。映像や設定を公開しない。
ビューアは `unless-stopped` で再起動する。既存 go2rtc の起動方針は変更しない。

## 実機検証

2026-12-20 に OptiPlex 上で確認した。

- Chrome で HLS の 2880×1620 と 640×360 の再生と切替を確認。
  LAN アドレスへの HTTP 接続、ポータルの CGI、未認証時の 401 を確認。
  Chrome のスマートフォン相当表示でも切替と画面幅を確認。
  別の LAN 端末からの到達性は未確認。
- 許可を得てパン、チルト、停止、プリセット移動を実施した。
  停止後の位置変化と自動停止後の位置変化は測定範囲で 0。
  試験後に元の位置へ復帰した。
- ビューア稼働中に ChronoSnap コンテナから Main を取得できた。
  ビューア停止中も go2rtc の両ストリームを取得でき、ビューア再起動後に再接続した。
- ライトと昼夜モードの実操作はユーザーの希望により未実施。
  Tapo アカウント情報が未設定のため実機での対応状況は未確認。
- nightlight・breath-vis は画角や照明に依存する。PTZ、プリセット、照明、
  昼夜モードを変更した後は ROI と背景基準を点検し、必要なら再設定する。
  元位置への復帰後も解析品質の再評価が必要。
- 映像による呼吸様運動の観察は医療用の無呼吸警報を代替しない。

## テスト

`python3 -m unittest discover -s tests -v` で回帰テストを実行する。
認証と Tapo ログイン失敗時の再試行防止は、ビルド済みコンテナ内で次を実行する。

```sh
docker compose --env-file data/rtsp-hub/compose.env -f infra/rtsp-hub/compose.yaml --profile camera-viewer exec -T camera-viewer python3 - < infra/rtsp-hub/camera-viewer/test_security.py
```
