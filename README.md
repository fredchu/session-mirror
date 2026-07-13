# session-mirror

> "People lie in journals. They perform in therapy. Nobody performs for a coding agent."
> — original prompt author (unknown; see [Attribution](#attribution))

A cross-agent skill that mines the AI-agent session archives already sitting on your
machine — Claude Code, Codex CLI, opencode, Pi, Hermes — into an evidence-backed mirror
of who you actually are: what you return to, what you abandon, what you correct, what
you ask for over and over, when you work, and what is conspicuously absent. Then it
turns the mirror into leverage: a 30-day roadmap and config diffs that kill your
repetition tax.

Not advice. Accuracy. Every claim carries a dated receipt from your own logs.

## How it works

Six phases, hard-gated in the skill ([SKILL.md](SKILL.md)):

| Phase | What happens | Gate |
|---|---|---|
| 1 Excavate | `scripts/excavate.py` inventories archives (metadata only) | you approve the mining plan before any content is read |
| 2 Distill | `scripts/distill.py` computes stats/samples; agent builds `evidence.md` | every section evidenced before interpretation |
| 3 Interview | 5 hypotheses tested as questions, one at a time | contradictions get receipts |
| 4 Mirror | who you are, receipts on every line | hardest truth last, once |
| 5 Leverage | WASTE / DELEGATE / FOCUS / DROP / KEEP / RHYTHM | every item has a first action |
| 6 Residue | `mirror.md`, `roadmap.md`, config diffs | diffs applied only on approval |

The deterministic layer (inventory, histograms, correction/repetition counts, stratified
voice sampling, secret redaction) is plain Python — stdlib only, zero runtime
dependencies. The judgment layer (interview, mirror, truth delivery) stays with the
model, under the discipline written in SKILL.md.

## Install

```bash
git clone https://github.com/fredchu/session-mirror ~/dev/session-mirror
cd ~/dev/session-mirror && ./install.sh
```

`install.sh` (macOS/Linux) symlinks the repo into every agent it finds — Claude Code
(`~/.claude/skills/`), Codex CLI (`~/.codex/skills/`), Pi (`~/.pi/agent/skills/`),
Hermes (`~/.hermes/skills/research/` + each profile) — prints the computed target list,
never overwrites anything it did not create, and `./install.sh --uninstall` removes only
its own links. Then say "mirror me" / 「照鏡子」 to your agent.

The scripts also run standalone:

```bash
python3 scripts/excavate.py            # inventory table; --deep for a wider sweep
python3 scripts/distill.py history ~/.claude/history.jsonl --out mirror-workdir
```

## Privacy

Two boundaries, stated bluntly:

1. **Scripts are local-only, guaranteed:** no network calls, read local files, write only
   the workdir, and every content-bearing output passes secret redaction (API keys, PEM
   blocks, JWTs, tokens, URL credentials — defense-in-depth, not a guarantee).
2. **The model is not:** whatever the agent reads enters model context; on hosted models
   that content reaches your model provider. The skill forces this disclosure into the
   Phase 1 approval gate. Run a local model if you want everything on-machine.

Everything stays on your disk in `mirror-workdir/` (gitignored) where you can audit
exactly what was extracted.

## Compatibility

- Archive discovery: macOS/Linux; best-effort on Windows (`%USERPROFILE%` dot-dirs).
- `distill.py`: developed and tested on macOS/Linux; expected but untested on Windows.
- `install.sh`: macOS/Linux only.
- Python ≥ 3.9. Development/testing needs `pytest` (the only dev dependency).

Parsers target the 2026-07 archive formats of each tool and degrade gracefully
(unknown records are counted, never crash). Reporting: issues and PRs welcome — for
anything privacy-sensitive, please describe the shape of the problem without pasting
your logs.

## Attribution

The six-phase concept (excavate → distill → interview → mirror → leverage → residue),
the honesty thesis, and the evidence-discipline rules are adapted from a prompt shared
on Twitter/X in July 2026 by an author we tried and failed to identify (it reached us
secondhand). The epigraph is the only verbatim quotation. All code and prose in this
repo are original writing. **If you are the author, or know who is: please open an
issue — we would love to credit you properly, however you prefer.**

## License

MIT (this repo's code and prose). See [LICENSE](LICENSE).

---

# session-mirror（繁體中文）

> 「人會在日記裡說謊，會在心理師面前表演。但沒有人會對 coding agent 演戲。」
> ——原 prompt 作者（佚名，見下方〈致謝〉）

一個跨 agent 的 skill：把你機器上早就存在的 AI agent 對話紀錄（Claude Code、Codex
CLI、opencode、Pi、Hermes）挖掘成一面有收據的鏡子——你反覆回到什麼、放棄什麼、
修正什麼、重複要求什麼、什麼時段工作、以及紀錄裡顯眼地缺了什麼。然後把鏡子變成
槓桿：一份 30 天的路線圖，和消滅重複稅的 config diff。

不是建議，是準確。每個主張都附上你自己 logs 裡帶日期的收據。

## 運作方式

六個階段、硬性關卡（詳見 [SKILL.md](SKILL.md)）：

| 階段 | 做什麼 | 關卡 |
|---|---|---|
| 1 挖掘 | `excavate.py` 盤點紀錄（只讀 metadata） | 你批准採礦計畫前，不讀任何內容 |
| 2 蒸餾 | `distill.py` 算統計與採樣；agent 寫 `evidence.md` | 先有證據，才准解讀 |
| 3 訪談 | 5 個假設化成問題，一次一題 | 答案與紀錄矛盾就亮收據 |
| 4 鏡子 | 你是誰，句句有收據 | 最重的真話放最後、只說一次 |
| 5 槓桿 | 浪費／外包／專注／停損／保留／節奏 | 每項都有第一步行動 |
| 6 殘留 | `mirror.md`、`roadmap.md`、config diff | diff 逐項批准才動手 |

確定性的部分（盤點、直方圖、修正與重複統計、分層採樣、機密遮蔽）是純 Python——
只用標準函式庫、零執行期依賴。需要判斷力的部分（訪談、鏡子、真話的交付）留給模型，
但受 SKILL.md 寫死的紀律約束。

## 安裝

```bash
git clone https://github.com/fredchu/session-mirror ~/dev/session-mirror
cd ~/dev/session-mirror && ./install.sh
```

`install.sh`（macOS/Linux）會把 repo symlink 到它找得到的每個 agent——Claude
Code、Codex CLI、Pi、Hermes（含各 profile）——先印出目標清單、絕不覆蓋不是它建的
東西，`--uninstall` 也只移除自己的連結。裝好後對你的 agent 說「照鏡子」即可。

## 隱私

兩條邊界，講清楚：

1. **腳本保證只在本機**：不連網、只讀本機檔案、只寫工作目錄，所有含內容的輸出都
   先過機密遮蔽（API key、PEM、JWT、token、URL 帳密——縱深防禦，非絕對保證）。
2. **模型不是**：agent 讀進去的東西都會進 model context；用雲端模型時，那些內容會
   到達你的模型供應商。這個揭露被寫死在 Phase 1 的批准關卡裡。想全程留在本機，
   就用本地模型跑。

所有產物都留在你磁碟上的 `mirror-workdir/`（已 gitignore），你可以逐字檢查到底
被抽出了什麼。

## 致謝

六階段概念（挖掘→蒸餾→訪談→鏡子→槓桿→殘留）、誠實紀錄的命題、以及證據紀律，改編自
2026 年 7 月在 Twitter/X 流傳的一份 prompt。它是輾轉分享到我們手上的，我們試著找出
原作者但沒有成功；題頭那三句話是全 repo 唯一逐字引用。這個 skill 之所以存在，是因為
那份 prompt 值得被留下來——**如果你是原作者，或知道原作者是誰，請開 issue，我們非常
樂意用你希望的方式補上署名。**

## 授權

MIT（本 repo 的程式碼與文字）。見 [LICENSE](LICENSE)。
