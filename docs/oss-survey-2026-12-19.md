# 既存OSS・研究実装調査（2026-12-19）

**状態：机上調査完了／実行・C236接続・精度検証は未実施。**

## 結論

- 既存実装の比較評価を最初に行い、呼吸様運動アルゴリズムを新規開発しない。
- **nightlight** は呼吸様運動の周期推定、体動・存在、昼夜切替、履歴・MQTTまで統合済みで最優先の全体ベースライン。
- **breath-vis** はEVMによる微小運動可視化とFFT診断に強く、第二の比較対象。現行実装は閲覧者がいないと処理を停止するため、常時観測に無改造で転用しない。
- **AIR-400** は乳児専用モデルの比較器として価値が高いが、主に録画動画のオフライン推論・外部学習済み重み・pyflowコンパイルが必要。
- **FiDIP / Infant-Posture-Estimation** は非商用目的の利用制限が明記されている。公開プロジェクトへの組込み・再配布を無条件に認められるOSSとは扱わない。
- 顔検出失敗≠顔に布が被ったこと。「遮蔽の疑い」「顔が見えない」「解析不能」は別の状態にする。

## 比較表

| 資産 | ライセンス確認 | 実装済みの範囲 | 制約・ギャップ | 推奨 |
|---|---|---|---|---|
| [chrisirhc/breath-vis](https://github.com/chrisirhc/breath-vis) | MIT（LICENSE確認） | RTSP・録画・合成入力、Eulerian輝度変化、ROI、波形・周波数・品質、FastAPI UI・HTTPテレメトリ | ROI手動、姿勢/遮蔽なし、空床でも周期誤検知あり得る。無閲覧者ではアイドル停止。認証なし | **P0/P1の呼吸可視化比較基準** |
| [adnanakil/nightlight](https://github.com/adnanakil/nightlight) | MIT＋非医療用途追記（LICENSE確認） | RTSP、基準画像差分で存在・体動、姿勢方向に沿う領域、呼吸様周波数推定、陰性対照領域、昼夜、履歴、MQTT、泣き声オプション | 基準画像の劣化に弱いと作者が説明。本人の環境向け調整が要る。顔遮蔽を直接判定しない | **統合ベースライン最優先** |
| [michaelwwan/air-400](https://github.com/michaelwwan/air-400) | コードMIT、公開動画・重みの利用条件は別途確認 | 乳児の呼吸波形・頻度、ROI detector、学習済み重み、研究データ、動画からのJSON/波形出力 | Python 3.9/conda、pyflowコンパイル、録画ファイル前提。常時運用未検証 | **オフライン精度比較** |
| [ostadabbas/Infant-Pose-Estimation](https://github.com/ostadabbas/Infant-Pose-Estimation) | READMEに非商用目的のみ | FiDIP乳児骨格推定、事前学習モデル、SyRIP関連資産 | GPU・旧依存、データ取得制約、利用許諾の確認必須 | 姿勢推定の**調査用候補** |
| [ostadabbas/Infant-Posture-Estimation](https://github.com/ostadabbas/Infant-Posture-Estimation) | READMEに非商用目的のみ | 4クラスの乳児姿勢分類（骨格から分類） | FiDIP依存・古い環境。分類のクラスと要件の「仰向け/横/うつ伏せ」が一致するか要確認 | 姿勢分類の**比較候補** |
| [GokulkrishnaR-GIT/baby-safe-sleep-monitor](https://github.com/GokulkrishnaR-GIT/baby-safe-sleep-monitor) | 明確な再利用ライセンス未確認 | MediaPipe顔・身体、顔検出欠落が続いた場合の「顔が見えない」判定 | 非可視と遮蔽を同一視しやすい。見逃し/誤報検証不十分、利用許諾未確認 | **考え方の参考のみ** |
| [calhargis/eeper](https://github.com/calhargis/eeper) | RepoメタデータはAGPL表示、READMEは最終決定前と記載 | go2rtc・WebRTC・MQTTの統合設計 | READMEでpre-alpha・起動方法未完成と明記 | **設計参考のみ** |
| [go2rtc](https://github.com/AlexxIT/go2rtc) / [MediaMTX](https://github.com/bluenviron/mediamtx) | 採用時に再確認 | RTSP映像の中継・複数クライアント向け配信 | 今のPoCで追加すると構成と認証面が複雑になる | 多重購読が必要になった時点で検討 |

### nightlight を有力視する技術的根拠

作者公開の `docs/architecture.md` に、RTSP最新フレーム保持、ベッドの空状態の昼夜別基準画像、Farneback optical flow、身体長軸からの胸部領域推定、5fps/45秒FFT、周囲の静止パッチとの比較、15秒での推定値失効、撮影姿勢変化でのバッファ破棄が説明されている。

ただし、品質値やラベルを医学的判定として解釈しない。実環境で性能が出るとは未確認。

### breath-vis を単独の常時監視としない理由

`src/breath_vis/ingest.py` の `get_telemetry()` は idle worker を起動しない。閲覧者がいないとワーカーを終了する設計。 `src/breath_vis/server.py` には `/api/streams/{name}/telemetry` のJSON APIがあるが、**APIの存在は無人連続解析を保証しない**。テレメトリは主に実験・調整で使用。

### AIR-400 を最初からオンライン運用しない理由

READMEの推論手順は動画ファイルを指定し、推論後にJSON/時系列ファイルを生成する。ROI detector・学習済みモデルの別途取得と `pyflow` コンパイルが必要。重い研究用構成を先に製品化しない。

### 姿勢・遮蔽モデルの利用権

公開GitHubリポジトリで閲覧・ダウンロードできることと、自由に複製・改変・再配布できることは別。FiDIP系には非商用目的との明記がある。公開コードへモデル・重み・試験動画をコピーする前に、個々の権利条件を確認する。利用できなければ、ライセンスが明確な別候補を選定する。

## C236の公式事実と矛盾点

- [Tapo C236公式仕様（日本）](https://www.tp-link.com/jp/home-networking/cloud-camera/tapo-c236/): RTSP/ONVIF対応、USB-C、赤ちゃんの泣き声検知、2.4GHz、画面の最大解像度2880×1620、撮影垂直範囲151°、レンズ垂直画角46°。151°を光軸のチルト最大下向き角に読み替えない。
- [Tapo RTSP/ONVIF FAQ（2026-08-14更新）](https://www.tp-link.com/jp/support/faq/4465/): RTSP=554、ONVIF=2020、Profile S、`/stream1` と `/stream2`、アプリでカメラ専用アカウント設定。SD・Tapo Care・NVRの録画利用は同時2方式まで。
- 日本の[旧RTSP手順](https://www.tp-link.com/jp/support/faq/2680/)には「アプリ以外のパンチルト非対応」とあるが、[英語の2026年手順](https://www.tp-link.com/us/support/faq/2680/)ではONVIFのPTZ管理機能に触れる。**C236固有のONVIF PTZを実機で検証するまでは採否未確定**。
- RTSP/ONVIFはLAN内で使い、554/2020をインターネットへ開けない。

## エビデンス水準

上記は2026-12-19時点のREADME・LICENSE・公開ソース・メーカー公開仕様に基づく**静的な調査**。実機での性能、音声・顔・遮蔽精度、サーバー負荷、長時間安定動作を保証するものではない。
