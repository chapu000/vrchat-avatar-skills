# キャラ 3D 制作スキル 2 本

Claude Code などで使う、日本語のスキルです。

- **character-3d-modeling**: 1 枚の絵から、元絵に似た人型 3D キャラを Blender で作るための進め方・コツ・点検道具
- **vrchat-avatar-finishing**: できたモデルを Unity と VRChat で仕上げ、点検し、直すための進め方

片方だけでも使えますが、造形から VRChat まで通すなら両方入れてください。

## 入れ方 (Claude Code)

[Releases](https://github.com/chapu000/vrchat-avatar-skills/releases/latest) から `.skill` を 2 つダウンロードします。`.skill` は zip なので、開けないときは拡張子を `.zip` に変えてください。中のフォルダを、次の場所に置きます。

- Windows: `%USERPROFILE%\.claude\skills\`
- Mac / Linux: `~/.claude/skills/`

置いた後の形は `skills/character-3d-modeling/SKILL.md` です。新しく始めた会話から使われます。

## 要る物

Blender (付属の道具は 5.2 で確認)、Python 3 と numpy・pillow・scipy。VRChat まで進むなら Unity と VRChat SDK。回転動画を作るには動画生成モデル。詳しくは各スキルの `references/setup.md` にあります。

## 知っておいてほしいこと

- 和装のアニメ調キャラ 1 体を作った経験が元です。作風の違うキャラでは、数値を測り直してください。
- 自動でモデルができあがる道具ではありません。進め方と確かめ方をまとめた物です。
- PC 版の VRChat 向けです。Quest / スマホ版は扱っていません。
- VRChat の上限や画面は変わります。公式の資料も確かめてください。

## 利用条件

MIT ライセンスです。改変・再配布・商用利用は自由で、著作権表示と許諾文 (ライセンス文) を残してください。無保証です。

作者: [chapu000](https://github.com/chapu000)
