# VS Code / Codex 引き継ぎ — C236実機PoC

更新日: 2026-12-20 (JST)
対象: Ubuntu Linux PC上の `~/infant-respiration-vision`
**最初の指示: この文書を読んだら、ユーザーにコマンドのコピー＆ペーストを要求せず、アクセス可能なVS Codeターミナルとファイル操作で直接作業を進めること。** ただし、認証・現物操作・権限昇格が必要な箇所は本人に確認する。

## A. 目的と優先順位

Tapo C236の映像から**乳児の呼吸に伴う体表の周期的運動を観察・推定**する研究用PoC。
機能階層: (1) 呼吸様運動の観察、(2) そのための体表運動・姿勢・遮蔽/可視性認識、(3) 状態品質評価、(4) 履歴/通知。
**最優先の設計原則: 車輪の再発明をしない。** 自作アルゴリズム、独自Web UI、専用Docker構成の作成より、既存 `nightlight` と `breath-vis` の無改造比較を優先。

医療機器ではない。呼吸の正常性、無呼吸、窒息、SIDSを画像から判定/保証しない。異常の可能性を実験用の観測情報として扱うにとどめる。

## B. GitHub状態（確認済み時点）

- 正本リポジトリ: https://github.com/bleach31/infant-respiration-vision （**public**）
- `main`: `c7ff48ab869b982ac652fda2f212a8cc91754c3a`（初期コード、要件v0.2、P0 RTSP診断）
- [Draft PR #1](https://github.com/bleach31/infant-respiration-vision/pull/1): `design/oss-first-architecture-20261219`、`b02a06f`。OSS調査・設計・評価計画。**未マージ**。
- [Draft PR #2](https://github.com/bleach31/infant-respiration-vision/pull/2): `poc/trial-nightlight-breath-vis-20261219`。C236実機のstream1/2結果、nightlight接続生成器、2つのOSSの起動手順、`AGENTS.md`、この引き継ぎ。**未マージ**。
- ローカルで現在どのブランチにいるかは不明。**破壊的な checkout/reset/clean をしない。** `git status --short --branch`で未コミットファイルを先に確認し、`git fetch origin`後、安全に試験ブランチへ切り替える（既存のローカル変更は保護）。
- PR #1と#2は**独立した並行PR**。必要なら設計文書をPR #1のリモート参照から読む。勝手にマージしない。
- 次の作業報告には実際のコード/ログ/実機確認だけを記載。前任者の推測を実測として扱わない。

## C. 実機で確認した事実

ユーザーがUbuntu Linux PC上で `python3 scripts/probe_camera.py` を実行済み。**両方成功**。

| | stream1 | stream2 |
|---|---|---|
| video | H.264 | H.264 |
| resolution | 2880×1620（3K） | 640×360 |
| fps (ffprobe metadata) | 30/1 | 30/1 |
| audio | pcm_alaw | pcm_alaw |
| RTSP result | ok:true | ok:true |

**まだ確認していないもの**: 実効FPS、長時間安定性、カメラ音声の実用性、夜間画質、乳児姿勢認識、微小運動の検出、`nightlight`や`breath-vis`のライブ起動。
秘密情報はすでに`.env`に設定されている可能性あり。**存在を確認するだけにし、内容を表示/送信/コミットしない。**

## D. 初回作業: 既存2OSSの起動と比較（実行を伴う）

**順序を守る。** 作業場所はユーザーのUbuntu Linux PC上のリポジトリ。Codex自身がターミナルを操作する。

1. **安全確認**: `pwd`, `git status --short --branch`, `git remote -v`, Python/ffmpeg/uv/venvの有無とバージョン、`.env` の存在のみ確認。環境変数や認証入りのRTSP URLは絶対に表示しない。`vendor/` `data/`内の既存ファイルを削除しない。
2. **作業ブランチ**: `git fetch origin`し、`poc/trial-nightlight-breath-vis-20261219`を安全に取得/チェックアウトする。未コミットの変更が衝突する場合は保存方法を確認する。 `docs/trial-nightlight-breath-vis.md`、`AGENTS.md`、`docs/evaluation-plan.md`（PR #1側）を読む。
3. **nightlight**: 上流 `adnanakil/nightlight` を指定SHA `e0ba0a5e10287e9a04ec87a6fd3bf008d2d80cb3` に固定、`vendor/nightlight/.venv`に依存を閉じ込める。既存ディレクトリがあれば再cloneしない。インストーラ(`sudo ./scripts/install.sh`)やsystemd常駐は使わず、`scripts/generate_nightlight_env.py`で無追跡設定ファイルを生成する（既存の設定は上書きしない）。`CRIB_ROI` のプレビューを作り、**本人にROIが適切か視覚確認してもらう**。昼・IRの空床基準画像は寝床が本当に空と確認してから取得。これは外部APIや通知には流さない。試験としてtrackerとwebを別々に起動し、状態、時刻の鮮度、CPU、通信断のふるまいを確認。Web UIは承認済み家庭内LANアドレスに限定し、WANへの公開・ポートフォワードを行わない。
4. **breath-vis**: nightlightを停止してから上流 `chrisirhc/breath-vis` を指定SHA `5847b09783d27820bd71ddd0eb5e42f67821193d` に固定。`uv`を隔離環境で使い、合成デモ（24 BPM）→C236 `stream2` → `stream1`の順に確認。ブラウザは承認済み家庭内LANアドレスの `8092` を使用する。適切な胸腹部ROIと背景参照ROIで、波形・頻度・品質、空床の偽陽性、フレーム処理負荷を確認。
5. **比較**: 同じ試験条件・同じカメラ位置で、少なくとも空床/人形/安全な通常映像/IR照明切替の反例を検証する。必要ならプライバシー保護済みの録画をローカルに保存して比較入力を固定する。ただし外部送信はしない。両OSSを同時にカメラへ接続する前に、各々の単体評価を終える。
6. **結果を残す**: `docs/validation.md` または別の評価記録に、条件・匿名化した環境・上流SHA・実測・不可/未検証・次のギャップを記載。ログ/画像/RTSP URL/認証情報をPRに載せない。`python3 -m unittest discover -s tests -v`を実施し、実際のCI結果を確認してDraft PR #2へ追加。**PR #1/#2のマージ・運用切替・通知有効化は本人の指示があるまでしない。**

## E. コードと操作方針

- `nightlight`は720p程度を推奨するが、実機`stream2`は640×360。**最初はstream2**。動き検出品質が不十分ならstream1で比較。
- `breath-vis`はEVM系微小運動可視化ツール。閲覧者がいないとアイドル停止する現行実装で、無改造では常時監視とは言えない。
- `nightlight`は空床基準を昼とIRで取得する必要がある。寝具・設置位置が変わると基準画像が古くなる。
- 両OSSは**認証なしWeb UI**。承認済み家庭内LANアドレスに限定し、WANへ公開しない。公開リポなのでカメラ実IP、ホスト実IP、ID、PW、乳児の画像・動画などを絶対にコミットしない。
- ユーザーは**uv/venvによる依存隔離を希望**。pipのグローバルインストール、`sudo pip`、`--break-system-packages`は禁止。OSパッケージ追加・systemd登録・Docker構成新設・外部サービスへのアップロードは本人の承認が必要。
- テスト対象は画像上の運動信号であり、医学的な呼吸/換気ではない。乳児を危険な姿勢に置いたり、呼吸を妨げたりしてテストしない。

## F. 作業終了時の報告形式

- 現在のブランチ・SHA
- 起動したOSS名と上流SHA
- 実測できたこと / できなかったこと / 判断不能、理由
- CPU・メモリ・遅延の計測値（取れた場合）
- 反例、残課題、次の実験
- 変更ファイル、テスト、CI、Draft PRリンク
- 秘密情報、室内映像、子供の映像、IP、RTSP URLは添付せず要約のみ

初回の最優先成果は「nightlightのROIと実機入力が確認できた」あるいは、失敗した場合の再現可能な切り分け結果。UIや通知の独自開発にはまだ進まない。
