# infant-respiration-vision — RTSP OSS 実験ハブ

**Tapo C236の映像を既存OSSで共有・評価するための実験リポジトリ。** 最初のユースケースは乳児の呼吸様運動観察、次にタイムラプス。目的に応じて新しいRTSP対応OSSを増やせるよう、カメラ接続を共通化する。

> **安全上の注意:** 呼吸様運動の画像解析は医療機器・無呼吸警報・SIDS防止装置ではありません。呼吸や換気の正常性を保証せず、見逃しと誤検知があります。保護者による見守りの代替にしません。

## 全体構成

```text
Tapo C236 ── RTSP (stream1:3K / stream2:360p)
     │
     └── go2rtc（既存のRTSP再配信OSS）
             ├── tapo_main  → ChronoSnap（タイムラプス、初回実験）
             ├── tapo_sub   → nightlight（存在・体動・呼吸様運動）
             ├── tapo_main ─┐
             │   tapo_sub  ─┴→ breath-vis（UIでMain/Sub切替）
             └── ...        → Motion / その他のOSS（将来）
```

**このリポジトリは独自のRTSPサーバー、タイムラプスエンジン、呼吸検出エンジンを開発しない。** 各OSSのWeb UIは再実装しないが、稼働サービスへのリンクと状態を集約する薄いポータルは許可する。既存OSSの設定・起動構成・比較結果・連携に必要な最小限の接着コードのみ管理する。詳細は [RTSP OSSハブ設計・試験手順](docs/rtsp-oss-hub.md) と [設計原則](docs/design-principles.md) を参照。

## OSS構成

| 役割 | 採用候補 | 実行環境 | 状態 |
|---|---|---|---|
| カメラ入力・RTSPファンアウト | [go2rtc](https://github.com/AlexxIT/go2rtc) | Docker | **実機中継確認済み（短時間）／長時間安定性は未確認** |
| タイムラプス | [ChronoSnap](https://github.com/kernelkaribou/chronosnap) | Docker（opt-in profile） | **UI・RTSP入力確認済み／プレビュー・撮影・動画生成は未確認** |
| OSS画面へのリンク・サービス制御 | LANポータル | BusyBox（Docker）+ 専用venvのcontroller | **HTTP port 80でLANアクセス確認済み／ChronoSnap・nightlight・breath-vis・Camera Viewerの起動/停止に対応** |
| 体動・存在・呼吸様運動の推定 | [nightlight](https://github.com/adnanakil/nightlight) | 独立venv | ポータルから起動/停止可能／検出評価・ハブ経由は未確認 |
| 微小運動の可視化 | [breath-vis](https://github.com/chrisirhc/breath-vis) | uv + 独立venv | ポータルから起動・停止可能。UIでgo2rtc Main (3K)/Sub (360p)を選択。検出品質は未確認 |
| 動体検知等（将来候補） | [Motion](https://github.com/Motion-Project/motion) | 未決定 | 未導入 |

OSSのソースは基本的にforkせず、上流のバージョン/ライセンスと実機評価結果を記録する。機能が足りない場合も、まず既存の設定・連携機能で解決する。

Camera Viewer の導入・LAN内ログイン不要設定・検証結果は [Camera Viewer](docs/camera-viewer.md) を参照。

## 確認済みのカメラ入力

ユーザーがUbuntu上で `python3 scripts/probe_camera.py` を実行して確認したRTSPメタデータ（2026-12-20）。

| | stream1 | stream2 |
|---|---|---|
| 映像 | H.264 / **2880×1620（3K）** | H.264 / **640×360** |
| FPS（ffprobe報告値） | 30/1 | 30/1 |
| 音声 | pcm_alaw | pcm_alaw |
| カメラへの直接RTSP接続 | **成功** | **成功** |

直接接続で確認した値は接続・メタデータの検証結果であり、持続的な実効FPSを示すものではありません。go2rtc経由でも両ストリームのH.264映像と解像度を短時間確認しましたが、取得サンプルは約15fps相当でした。長時間のFPS・安定性、呼吸様運動推定、ChronoSnapのプレビュー・撮影・動画生成は未検証です。詳しくは [検証台帳](docs/validation.md) を参照してください。

## 共通のRTSP入力契約（ハブ稼働後）

| consumerの実行場所 | 高画質 | 軽量サブストリーム |
|---|---|---|
| 同じDocker Compose内 | `rtsp://go2rtc:8554/tapo_main` | `rtsp://go2rtc:8554/tapo_sub` |
| Ubuntuホスト上（venv等） | `rtsp://127.0.0.1:8554/tapo_main` | `rtsp://127.0.0.1:8554/tapo_sub` |

C236実機へのIP/ログイン情報はgo2rtcの**無追跡・ローカル設定**にのみ置く。複数consumerへ再配信するが、3K/360pは別の上流ストリームであり、接続数・負荷・再接続動作は実測する。既存OSSは当面、直接RTSPへ戻せる構成を維持する。

## リポジトリ内の配置と作業方法

- `infra/rtsp-hub/compose.yaml` — opt-inのgo2rtc＋ChronoSnap構成。Dockerの可用性確認と明示的な起動が必要。
- `infra/rtsp-hub/compose.env.example` — LAN bind address設定の例。実際のIPはignored `data/rtsp-hub/compose.env`にだけ保存する。
- `web/portal/index.html` — 稼働OSSへのリンク・状態と、ChronoSnap / nightlight / breath-visの起動・停止を表示するLANポータル。
- `scripts/breath_vis_controller.py` — LAN bindの固定サービス操作API。ChronoSnapとCamera ViewerはComposeの固定profile/service、nightlightは専用venv、breath-visは固定entrypointだけを操作する。任意コマンド実行やコンテナへのDocker socket公開は行わず、controllerは手動起動でsystemd登録なし。
- `scripts/generate_go2rtc_config.py` — 既存 `.env` から無追跡 `data/rtsp-hub/go2rtc.yaml` を生成。認証情報を標準出力に出さず、既存設定も上書きしない。
- `docs/rtsp-oss-hub.md` — **最初に読む**ハブ設計・導入・検証手順。
- `docs/trial-nightlight-breath-vis.md` — Python/uvによる2OSSの実機比較。
- `docs/oss-survey-2026-12-19.md` / `docs/evaluation-plan.md` / `docs/architecture-proposal.md` — 既存OSS調査、比較基準、研究PoCの設計。
- `docs/requirements.md` — 乳児の呼吸様運動観察の要求（ハブの最初のユースケース）。
- `hardware/` — C236設置・3Dプリント台座の検討。
- `AGENTS.md` / `HANDOFF.md` — **VS Code Codex向けの作業方針と最新の引き継ぎ**。

VS Code上のCodexが作業ツリーを確認し、依存環境の構築・コマンド実行・試験・記録を行う。人によるコマンド転記を前提にしない。実機映像の保存、運用設定変更、OSパッケージ導入、外部公開は慎重に管理する。

## プライバシー・安全・運用

- このリポジトリは**公開**。カメラIP、認証情報、`.env`、`data/`、室内写真、乳児の画像・動画、個人の観測履歴をGitに含めない。
- **家庭内LANへのWeb UI公開はユーザー承認済み。** ポータルは信頼済みLANのホストHTTPルート（ポート80）で開けるようにし、稼働中のChronoSnap等へのリンク・状態を表示する。公開インターフェースはローカル無追跡設定 `LAN_BIND_IP` で限定し、公開Gitに実IPを埋め込まない。**WAN公開・ルーターのポート開放は禁止**。RTSP/管理APIは必要最小限の公開にとどめる。
- OSS controller API (`8093`) は信頼済みLAN内の無認証操作。Origin検査は認証ではない。WAN公開しない。ChronoSnap停止は撮影スケジュールを止める。
- go2rtc、ChronoSnap、ポータルは**無承認の自動起動をしない**試験構成。現在の実機接続検証では映像を取得しましたが、画像・動画は保存していません。
- 保存期間、暗視品質、3K負荷、タイムラプスの出力、consumer同時接続、ディスク使用量、復旧性は今後の検証対象。

詳細は [go2rtcを中核にしたRTSP OSS実験ハブ](docs/rtsp-oss-hub.md) を参照。
