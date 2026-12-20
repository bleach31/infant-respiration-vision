# Tapo C236 × nightlight / breath-vis 初回実機試験

**目的:** 既存OSSを無改造で動かし、呼吸様運動の**観察・品質・不成立条件**を比較する。
**現状:** C236のRTSP **`stream1` / `stream2` とも接続・メタデータ取得成功**。breath-visは専用uv環境から起動し、go2rtcのMain 3KとSubの入力処理を短時間確認。**nightlight実機動作、breath-visの画面上のROI/FFT評価と呼吸様運動認識品質は未確認。**

## 取得済み実機結果（2026-12-20 JST、Ubuntu Linux PC）

ユーザー実行の `python3 scripts/probe_camera.py --stream stream1/stream2` から確認。認証情報・LANアドレス・映像データは含めない。

| 項目 | stream1 (メイン) | stream2 (サブ) |
|---|---|---|
| RTSP probe | **OK** | **OK** |
| Video codec | H.264 | H.264 |
| 解像度 | **2880×1620（3K）** | **640×360** |
| FPS（ffprobe報告値） | 30/1 | 30/1 |
| Audio codec | pcm_alaw | pcm_alaw |

実測ピクセル数比は**20.25倍**（4,665,600対230,400）。サブストリームより高精細な胸腹部ROIを切り出せる一方、3Kの全フレームデコードはCPU/メモリ負荷が大きくなり得る。**30fpsは報告値であり、実効FPS、安定性、呼吸様運動の推定品質は未測定。** 音声トラックの存在は泣き声検出成功を保証しない。

初期の比較方針：nightlightは軽量な`stream2`で始め、breath-visもまず同一ストリームで基準結果を得る。その後`stream1`に切り替えて可視化・推定品質と負荷の差を評価する。解析器は**同時起動せず順に**試す（RTSP接続数上限や相互干渉を評価後に判断）。

**次のゲート:** `nightlight` でROIプレビューと空床基準の採取、`breath-vis` で合成デモとC236実映像を確認する。

## 原則

- 起動環境は **Ubuntu/Linux** を第一候補とする（宅内のLinux端末）。カメラと同じLANに置く。
- 両OSSのソースをコピー・改変せず、上流リポジトリを指定SHAでチェックアウトする。
- まず1プロセスずつ動かし、RTSP接続上限・負荷・評価結果を確認する。
- 初回は `stream2`。微小運動の画質不足が確認できてから `stream1` を試す。
- カメラのIP・ユーザー名・パスワードは、ローカルの `.env` のみに入力。ログの公開・スクリーンショット共有ではRTSP URLをマスク。
- ウェブ画面は認証がない。承認済み家庭内LANアドレスへバインドし、WANへ公開・ポートフォワードしない。
- 乳児を使って危険な姿勢や顔遮蔽を再現しない。空床・人形・合成動画を反例試験に使用する。

## 0. 準備

Ubuntuで `git`、Python 3.11以降、venv、FFmpeg、ネットワーク接続を準備する。

```bash
sudo apt update
sudo apt install -y git python3 python3-venv ffmpeg
git clone -b poc/trial-nightlight-breath-vis-20261219 https://github.com/bleach31/infant-respiration-vision.git
cd infant-respiration-vision
cp .env.example .env
nano .env
# TAPO_IP、TAPO_RTSP_USER、TAPO_RTSP_PASSWORDをカメラ専用アカウントの値にする
# 比較用に TAPO_STREAM=stream2 を指定
python3 scripts/probe_camera.py --stream stream2
```

Tapoアプリの「詳細設定 → カメラアカウント」で、TP-Linkクラウドアカウントとは別のカメラアカウントを事前設定する。診断で `codec_name`、`width`、`height`、`avg_frame_rate` が取得できれば映像接続の第一ゲートを通過。認証情報入りコマンドをGitHubやチャットに貼らない。

## 1. nightlight を先に起動する

公式の [nightlight README](https://github.com/adnanakil/nightlight) に従う。**本試験では sudo installer やsystemdへの常駐登録は行わない。**

```bash
mkdir -p vendor data
git clone https://github.com/adnanakil/nightlight.git vendor/nightlight
git -C vendor/nightlight checkout --detach e0ba0a5e10287e9a04ec87a6fd3bf008d2d80cb3
python3 -m venv vendor/nightlight/.venv
vendor/nightlight/.venv/bin/python -m pip install -r vendor/nightlight/requirements.txt
python3 scripts/generate_nightlight_env.py
cd vendor/nightlight
.venv/bin/python -m nightlight.cli roi
```

ROI確認では寝床を含め、ベッド柵や隣のベッドはできるだけ除外する。最初に `CRIB_ROI` を編集して再確認する。

**寝床が空の時だけ**、同じカメラ固定位置で昼間と赤外線モードそれぞれの基準画像を取得する（時間をあけて2回実行）。

```bash
.venv/bin/python -m nightlight.cli capture
```

夜間・昼間両方を揃えるまでは `unknown` となることがあり、それは期待動作。実際の呼吸を安全に確認できたという意味にはならない。

2つのターミナルで起動（`cd infant-respiration-vision/vendor/nightlight` 相当から）:

```bash
.venv/bin/python -m nightlight.tracker
# 別のターミナルで
.venv/bin/python -m nightlight.web
```

ブラウザ: 承認済み家庭内LANアドレスの `8848`。止める場合はそれぞれ `Ctrl+C`。audioは未導入、MQTTも無効のまま。

## 2. breath-vis を無改造で試す

別ターミナルでリポジトリのルートに移動。**nightlightのtrackerを停止してから試す**。

```bash
git clone https://github.com/chrisirhc/breath-vis.git vendor/breath-vis
git -C vendor/breath-vis checkout --detach 5847b09783d27820bd71ddd0eb5e42f67821193d

# プロジェクト内の非追跡venvにuvを入れる（システムPythonを変更しない）
python3 -m venv data/uv-venv
data/uv-venv/bin/python -m pip install uv
python3 scripts/generate_breath_vis_config.py
cd vendor/breath-vis

# まず合成デモ（ROIとRef Boxを指定）
../../data/uv-venv/bin/uv run --locked --python 3.12 breath-vis --demo
# Ctrl+Cで停止後、実機映像に切り替える
../../data/uv-venv/bin/uv run --locked --python 3.12 breath-vis --config ../../data/breath-vis-go2rtc-config.yaml
```

ブラウザ: 承認済み家庭内LANアドレスの `8092`。ROIを胸腹部に設定し、背景の静止箇所をRef Boxにする。**画面の呼吸数らしい値だけで成功と判断しない**。同じ周波数が背景にも現れる、空床でも周期が出る、圧縮アーティファクトがある等の反例を確認する。

直接カメラ接続との基準比較には、元の`data/breath-vis-config.yaml`を使う。go2rtc用設定と混同したり、既存設定を上書きしたりしない。

2026-12-20の初回試験では、元の認証情報入り設定を変更せず、ignored設定を分けてgo2rtc `tapo_sub`と`tapo_main`を順に試した。Subは640×360で約31fps、Mainは2880×1620で約6fps・短時間CPU約104%だった。同条件の比較ではなく、検出品質の判断にも使えない。これらの単入力設定は保持し、既存設定を上書きしない。

現在はMain/Subを同時に設定した`data/breath-vis-go2rtc-dual.yaml`を使い、breath-vis標準UIのstream tabsから選択する。既存設定を上書きせずに作るには:

```bash
python3 scripts/generate_breath_vis_config.py \
  --go2rtc-streams \
  --output data/breath-vis-go2rtc-dual.yaml
```

`.env`の`WEB_HOST`は、無追跡`data/rtsp-hub/compose.env`の`LAN_BIND_IP`と一致させる。LANポータルの起動/停止ボタンを使う前に、専用venvのPythonでcontrollerを手動起動する:

```bash
vendor/breath-vis/.venv/bin/python scripts/breath_vis_controller.py
```

controllerは同じLANアドレスの8093だけで待受し、breath-visの固定entrypoint/configのみを起動・停止する。任意コマンド実行、Docker socket、systemd登録、自動起動はない。APIは家庭内LAN向けの無認証操作なのでWANへ公開しない。起動後にポータルからbreath-visを開き、標準UIの`Tapo C236 Main (3K)` / `Tapo C236 Sub (360p)`タブを選ぶ。初期表示はMain。今回UIで両方のタブを確認したが、呼吸様運動の検出品質は未評価。映像は表示・RAM処理のみで、撮影やファイル保存は行っていない。

## 3. 離れたPCから確認するとき

両Web UIは承認済み家庭内LANアドレスへバインドする。ルーターポート転送、クラウドトンネル、VPN経由の外部公開は行わない。

## 4. 比較の観点

| ID | 確認対象 | 成功を主張する条件 |
|---|---|---|
| C-01 | カメラRTSP/stream2 | フレーム取得、コーデック・解像度・FPS記録 |
| N-01 | nightlight ROI | 寝床領域と背景除外を視覚確認 |
| N-02 | nightlight 昼夜基準 | 空床・昼/IR双方を取得し、状態判定根拠を確認 |
| N-03 | nightlight 体動/呼吸様信号 | 体動・静止・空床の差を確認。未検出は無呼吸でない |
| B-01 | breath-vis 合成デモ | 24 BPMの合成信号についてROI/Ref Box・品質表示を確認 |
| B-02 | breath-vis C236 | RTSP映像、ROI、波形・FFT・品質表示を確認 |
| X-01 | 反例 | 空床、IR切替、照明変動、カメラ揺れ。虚偽の周期が出るか記録 |
| X-02 | 運用 | CPU使用、切断、復旧、映像の鮮度、無閲覧者時の挙動 |

**記録テンプレート（秘密情報・映像は貼らない）:**

```text
検証ID:
実施日(JST):
C236ファームウェアバージョン:
映像: stream1/stream2、解像度、fps、codec:
OSS / commit SHA:
入力: synthetic / empty crib / mannequin / normal safe sleep:
結果: pass / fail / unknown:
品質判定と反例の有無:
CPU/メモリ概算:
再現手順（カメラ認証情報を除く）:
```

## 5. 注意点と進め方

- 夜間で基準を取っていても、照明・寝具・カメラ位置の変更後はnightlightの基準画像が古くなる。
- breath-visは無閲覧者ではストリーム処理を停止する設計。**常時監視の実装ができたとは判断しない**。
- 両OSSの低解像度出力で呼吸様動作が検知できなければ、まず静止性、ROI、画質、照明変動、ベッド位置を確認。安易な閾値変更はしない。
- 実機・合成の結果を `docs/evaluation-plan.md` (設計PR #1) の評価ゲートと照らし、技術選定を行う。
- 医療的な呼吸状態・無呼吸・SIDSを判定しない。既存の体動センサーと通常の見守りを置き換えない。
