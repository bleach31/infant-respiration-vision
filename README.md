# infant-respiration-vision

Tapo C236を用いた、乳児の**呼吸様運動の非接触観察・周期推定**の研究用PoC。

> **医療機器・生命安全監視装置ではありません。** 映像上の動きは呼吸や正常な換気を保証せず、見逃し・誤検知があります。無呼吸の判定、SIDS予防、保護者の見守りの代替に利用しません。

## 目的と構成

呼吸様運動の検知を最上位目的とする。**体表運動・姿勢・遮蔽認識**は検知や信頼性評価の手段であり、**可視化・履歴・通知**は結果を扱う機能。

- [要件定義 v0.2](docs/requirements.md)
- [設計原則: 車輪の再発明をしない](docs/design-principles.md)
- [実機検証台帳](docs/validation.md)
- [3DP台座の設計・採寸項目](hardware/README.md)

## 再利用方針

呼吸様運動の可視化には [chrisirhc/breath-vis](https://github.com/chrisirhc/breath-vis)、体動・存在状態の観察には [adnanakil/nightlight](https://github.com/adnanakil/nightlight) を候補として、既存OSSを無改造で評価する。映像取得にはFFmpeg/ffprobeとカメラ標準のRTSP/ONVIFを使い、独自の動画デコーダ・EVM実装・Web UIの複製を避ける。独自コードは機器接続・設定・検証に必要な最小限のグルーに限定する。OSSのライセンス、利用バージョン、検証結果を記録する。

## Phase 0: Tapo C236のRTSP取得

必要: Python 3.11以降、FFmpeg/ffprobe（PATH登録）、Tapoアプリ上の専用「カメラアカウント」。アプリのクラウドログインとは別。

```powershell
Copy-Item .env.example .env
notepad .env
python scripts/probe_camera.py
python scripts/probe_camera.py --stream stream2
python scripts/capture_sample.py --seconds 20
```

録画は明示的に実行したときだけ行い、音声は保存しない。`.env`、`data/`内の録画、乳児映像、カメラ認証情報はGitに含めない。

## Phase 1: 既存OSSの検証

nightlightとbreath-visは、カメラ接続の競合を避けるため同時に起動せず、順番に比較する。nightlightの隔離環境と空床基準の準備を含む手順は[実機比較手順](docs/trial-nightlight-breath-vis.md)を参照。

```powershell
git clone https://github.com/chrisirhc/breath-vis.git vendor/breath-vis
cd vendor/breath-vis
uv run --locked --python 3.12 breath-vis --demo
# http://127.0.0.1:8092 を開いてデモ確認、Ctrl+Cで終了
cd ../..
python scripts/generate_breath_vis_config.py
cd vendor/breath-vis
uv run --locked --python 3.12 breath-vis --config ../../data/breath-vis-config.yaml
```

実機検証後は使用した上流コミットSHAを固定・記録する。設定ファイルにRTSPの認証情報が含まれるので公開しない。両ツールは認証なしのWeb UIなので、承認済みの家庭内LANだけで使用し、WANへ公開・ポートフォワードしない。

## テスト

```powershell
python -m unittest discover -s tests -v
```

## 現在の状態

- [x] 要件定義v0.2・再利用優先の設計原則
- [x] RTSP接続用診断・短時間サンプル取得・nightlight/breath-vis接続設定
- [ ] 実機のRTSP、昼夜映像、画角、信頼性の検証
- [ ] 姿勢・遮蔽に利用できる既存モデルの選定
- [ ] 呼吸様運動・姿勢・遮蔽の統合評価
- [ ] 通知・履歴
- [ ] 実機寸法に基づく安全な3Dプリント台座

**このリポジトリは公開されています。家庭内の住所・IP・秘密情報・画像・映像をコミットしないでください。**
