"""export_questions.py — turns the notebooks into draft questions for the trainer.

Run it with:  python lab.py export-questions            (drafts with Claude)
              python lab.py export-questions --no-draft (extraction only)
              options: --model=<id> (default claude-haiku-5-5), --limit=<n> drafts

Every notebook ends with "Which would you choose" decisions, and its `fix`
exercises are small, real defects. Both are exam-shaped. This script turns
them into draft items for the Anthropic Certification Trainer's Exam
Simulation bank, in its own format (`SIM_QUESTIONS.push(...)`, documented at
the top of the trainer's src/data/data-sim-questions-dv.js), PLAN.md §4.6.

Two halves, kept apart on purpose:

  1. Extraction (deterministic, no model): parse each decision (situation,
     pick, tiebreaker, docs links) and each fix exercise (the symptom from its
     markdown, the broken code exactly as the starter shows it, the fixed code
     and the comment naming the bug), plus the notebook's DVF skills.
  2. Drafting (Claude, through labkit, with structured outputs): write a
     scenario stem and three plausible wrong options with explanations. The
     schema restricts `objective` to the notebook's skills and `tiebreaker`
     to the trainer's named principles, so neither can be invented.

Then it validates every draft against the trainer's own data (tiebreaker
names, DVF objectives and their domains), spreads correct answers across
positions A-D, and writes exports/ (git-ignored): the drafts as a JS file and
a review report. Drafts are reviewed by hand before anything enters the
trainer; the trainer's `npm run check` is the final gate.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

from make_starters import starter_source
from notebook import cell_text, list_notebooks, read_notebook, tags

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TRAINER = ROOT.parent / "anthropic-certification-trainer"
GUIDE = {
    "title": "CCDV-F exam guide v1.1 (effective December 7, 2026)",
    "url": "https://cc.sj-cdn.net/instructor/6nizmqk8tpzpfjvt6qmmav7rh/public/1794946771/"
    "Claude_Certified_Developer_-_Foundations_Exam_Guide_Updated_Dec_7.pdf",
    "type": "exam_guide",
}
# Guide domain number → the trainer's internal domain key (its data-exams.js).
DOMAIN_KEY = {"1": "v3", "2": "v1", "3": "v7", "4": "v8", "5": "v2", "6": "v4", "7": "v6", "8": "v5"}


def normalize(name: str) -> str:
    """Tiebreaker names compare equal regardless of straight or curly apostrophes."""
    return name.replace("’", "'").strip().lower()


def trainer_tiebreakers() -> dict[str, str]:
    """normalized name → the trainer's exact spelling. Empty if the trainer is absent."""
    path = TRAINER / "src" / "data" / "data-tiebreakers.js"
    if not path.exists():
        return {}
    return {normalize(n): n for n in re.findall(r'name:"([^"]+)"', path.read_text(encoding="utf-8"))}


def trainer_objectives() -> dict[str, str]:
    """DVF-n.n → trainer domain key, from the trainer's objectives file."""
    path = TRAINER / "src" / "data" / "data-sim-objectives-dv.js"
    if not path.exists():
        return {}
    found = re.findall(
        r'"id":"(DVF-\d+\.\d+)","exam":"CCDV-F","domain":"(v\d)"', path.read_text(encoding="utf-8")
    )
    return dict(found)


# ---------------------------------------------------------------------------
# 1. Extraction
# ---------------------------------------------------------------------------


def notebook_skills(cells: list[dict[str, Any]]) -> list[str]:
    """The DVF skills the notebook's opening cell names, in order."""
    return list(dict.fromkeys(re.findall(r"DVF-\d+\.\d+", cell_text(cells[0])))) if cells else []


def extract_decisions(cells: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each numbered item of the "Which would you choose" section."""
    section = next((cell_text(c) for c in cells if cell_text(c).startswith("## Which would you choose")), "")
    body = section.split("## Try this")[0]
    items = re.split(r"\n(?=\d+\. \*\*)", body)
    decisions = []
    for item in items:
        situation = re.search(r"^\d+\. \*\*(.+?)\*\*", item.strip(), re.S)
        pick = re.search(r"Pick:\s*(.+?)(?=\s*Tiebreaker:)", item, re.S)
        tiebreaker = re.search(r"Tiebreaker:\s*\*(.+?)\*", item)
        if not (situation and pick and tiebreaker):
            continue
        decisions.append({
            "situation": situation.group(1).strip(),
            "pick": pick.group(1).strip(),
            "tiebreaker": tiebreaker.group(1).strip(),
            "docs": re.findall(r"https://[^\s)]+", item.split("Docs:", 1)[1]) if "Docs:" in item else [],
            "context": item.strip(),
        })  # fmt: skip
    return decisions


def extract_fixes(cells: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each `fix` exercise: symptom, broken code (the starter's), fixed code."""
    fixes = []
    for i, cell in enumerate(cells):
        if "fix" not in tags(cell) or i == 0:
            continue
        intro = cell_text(cells[i - 1])
        worked = cell_text(cell)
        fixes.append({
            "symptom": intro.split("**Goal:**")[0].replace("**Exercise** (fix).", "").strip(),
            "broken": starter_source(worked, "fix", "").split("\n", 1)[1],
            "fixed": "\n".join(line for line in worked.split("\n") if "@starter" not in line),
        })  # fmt: skip
    return fixes


# ---------------------------------------------------------------------------
# 2. Drafting
# ---------------------------------------------------------------------------

# The first export's hand review (2026-12-04, PLAN.md §11) reworded 73 of 110
# drafts. The commonest fixes were distractors built on `temperature`, which
# current models reject, and exhibits using models retired on 2026-11-30, so
# STYLE forbids both and check() flags any that slip through. Update this set
# when the model lineup changes (§11 records it).
CURRENT_MODELS = {"claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5", "claude-fable-5-2"}
SAMPLING = re.compile(r"\b(temperature|top_p|top_k)\b")
MODEL_ID = re.compile(r"\bclaude-[a-z]+-\d[\w-]*")

STYLE = (
    "You write certification exam items for the Claude Certified Developer – Foundations (CCDV-F) exam, "
    "for a practice trainer. Rules: the stem is a short, concrete workplace scenario about a production "
    "system that names its subject and ends with a question, without listing or hinting at the options; "
    "never mention notebooks, labkit, exercises, starters or a study lab: the material comes from a study "
    "notebook, but the item must read like a real engineering situation; exactly one option is correct; the "
    "three distractors are plausible things a real engineer might do, each wrong for a specific reason; all "
    "four options are parallel in form; write the correct option first and concisely, then make every "
    "distractor at least as long as it; no 'all/none of the above', no 'both' or 'neither'; explanations "
    "say in one sentence why each option is right or wrong; American English; do not copy text from any "
    "real exam. Base every fact only on the material given. Facts every item must respect: current Claude "
    "models reject sampling parameters (temperature, top_p, top_k), so never offer tuning one as a fix "
    "unless the material is itself about that rejection; "
    "name only current models (" + ", ".join(sorted(CURRENT_MODELS)) + "), never a 3.x or 4.x model; no "
    "distractor may also fix the problem or be defensible as correct, and an explanation must not claim an "
    "API behavior the material does not state."
)


def correct_is_longest(item: dict[str, Any]) -> bool:
    """True when the correct option is strictly the longest: a cue test-takers exploit."""
    correct = len(item["correct"]["text"])
    return all(correct > len(d["text"]) for d in item["distractors"])


def schema(objectives: list[str], tiebreakers: list[str]) -> dict[str, Any]:
    option = {"type": "object", "properties": {"text": {"type": "string"}, "explanation": {"type": "string"}},
              "required": ["text", "explanation"], "additionalProperties": False}  # fmt: skip
    return {
        "type": "object",
        "properties": {
            "stem": {"type": "string"},
            "correct": option,
            "distractors": {"type": "array", "items": option},
            "rationale": {"type": "string"},
            "objective": {"type": "string", "enum": objectives},
            "tiebreaker": {"type": "string", "enum": tiebreakers},
            "volatile": {"type": "boolean"},
            "exhibit_code": {"type": "string"},
        },
        "required": [
            "stem",
            "correct",
            "distractors",
            "rationale",
            "objective",
            "tiebreaker",
            "volatile",
            "exhibit_code",
        ],  # fmt: skip
        "additionalProperties": False,
    }


def decision_material(src: dict[str, Any], tiebreaker: str) -> str:
    """What the drafting model is given for a "Which would you choose" decision."""
    return (
        f"Decision from a study notebook:\n{src['context']}\n\nThe correct option must express this "
        f"pick: {src['pick']}\nThe deciding principle is: {tiebreaker}\n"
        "This item has no exhibit: set exhibit_code to an empty string."
    )


def fix_material(src: dict[str, Any]) -> str:
    """What the drafting model is given for a fix exercise. The exhibit is rewritten as plain SDK
    code, because the notebooks' own code uses lab helpers no exam item would show."""
    return (
        f"A defect from a study notebook.\nSymptom: {src['symptom']}\n\nBroken code:\n{src['broken']}\n\n"
        f"Fixed code (with a comment naming the bug):\n{src['fixed']}\n\nWrite an item that shows the "
        "broken code as an exhibit and asks which change fixes the defect. In exhibit_code, rewrite the "
        "broken code as plain Python using the anthropic SDK directly (client.messages.create and so on), "
        "keeping exactly the same defect, with no study-lab helpers (no call(), knobs, label=, quiet=, "
        "provider=, labkit, guard). The stem describes the situation and refers to the exhibit, but must "
        "not contain the code itself."
    )


def draft(material: str, objectives: list[str], tiebreakers: list[str], model: str) -> dict[str, Any] | None:
    """One drafted item from Claude, or None if it did not come back well formed."""
    from labkit import call, message_text

    params: dict[str, Any] = {
        "model": model,
        "max_tokens": 3000,
        "system": STYLE,
        "messages": [{"role": "user", "content": material + "\n\nWrite exactly 3 distractors. Set volatile to true "
                      "if the correct answer depends on an API parameter name, limit or product setting likely to change."}],
        "output_config": {"format": {"type": "json_schema", "schema": schema(objectives, tiebreakers)}},
    }  # fmt: skip
    best: dict[str, Any] | None = None
    for _ in range(3):
        reply = call(params, provider="claude", label="draft question", quiet=True)
        if reply.stop_reason != "end_turn":
            continue
        item: dict[str, Any] = json.loads(message_text(reply))
        if len(item["distractors"]) != 3:
            continue
        if not correct_is_longest(item):
            return item
        # Usable but cued: keep it as a fallback and ask again with the reason.
        best = item
        params["messages"] = params["messages"][:1] + [
            {"role": "assistant", "content": message_text(reply)},
            {"role": "user", "content": "The correct option is the longest, which gives the answer away. Rewrite "
                                        "the item: shorten the correct option or lengthen the distractors."},
        ]  # fmt: skip
    return best


def assemble(item: dict[str, Any], *, qid: str, position: int, exhibit: dict[str, str] | None,
             docs: list[str], note: str, domain: str) -> dict[str, Any]:  # fmt: skip
    """A trainer Exam Simulation item, with the correct answer at `position` (0-3)."""
    options = list(item["distractors"])
    options.insert(position, item["correct"])
    keys = "ABCD"
    return {
        "id": qid, "exam": "CCDV-F", "set": "notebook_lab_drafts", "format": "single_select", "select": 1,
        "scn": None, "domains": [domain], "objectives": [item["objective"]], "stem": item["stem"],
        "exhibit": exhibit,
        "options": [{"key": keys[i], "text": o["text"], "explanation": o["explanation"]} for i, o in enumerate(options)],
        "correct": keys[position], "tiebreaker": item["tiebreaker"], "rationale": item["rationale"],
        "sources": [GUIDE] + [{"title": url.rsplit("/", 1)[-1].replace("-", " ").capitalize() or url, "url": url, "type": "docs"} for url in docs],
        "note": note, "volatile": item["volatile"], "contentDate": date.today().isoformat(),
    }  # fmt: skip


def check(item: dict[str, Any], objectives: dict[str, str], tiebreakers: dict[str, str]) -> list[str]:
    """Problems a reviewer should look at (empty when none)."""
    problems = []
    if tiebreakers and normalize(item["tiebreaker"]) not in tiebreakers:
        problems.append(f"tiebreaker {item['tiebreaker']!r} is not in the trainer")
    objective = item["objectives"][0]
    if objectives and objectives.get(objective) != item["domains"][0]:
        problems.append(f"objective {objective} does not belong to domain {item['domains'][0]}")
    exhibit = item["exhibit"]["body"] if item["exhibit"] else ""
    if re.search(r"\bknobs\b|quiet=|label=|labkit|\bcall\(", exhibit):
        problems.append("the exhibit still uses study-lab helpers")
    if re.search(r"(?m)^\s*(def |import |return |for )", item["stem"]):
        problems.append("the stem contains code; it belongs in the exhibit only")
    lengths = [len(o["text"]) for o in item["options"]]
    correct = "ABCD".index(item["correct"])
    if lengths[correct] == max(lengths) and lengths.count(max(lengths)) == 1:
        problems.append("the correct option is the longest")
    if any(SAMPLING.search(o["text"]) for o in item["options"]):
        problems.append("an option offers a sampling parameter, which current models reject")
    everything = " ".join(
        [item["stem"], exhibit, item["rationale"]]
        + [o["text"] + " " + o["explanation"] for o in item["options"]]
    )
    retired = sorted({m for m in MODEL_ID.findall(everything) if m not in CURRENT_MODELS})
    if retired:
        problems.append(f"names a model that is not current: {', '.join(retired)}")
    return problems


DUPLICATE_OVERLAP = 0.35


def answer_words(item: dict[str, Any]) -> set[str]:
    """Content words of the correct option, the part two items on the same point share."""
    text = next(o["text"] for o in item["options"] if o["key"] == item["correct"])
    return {w for w in re.findall(r"[a-z0-9_]+", text.lower()) if len(w) > 3}


def possible_duplicates(items: list[dict[str, Any]]) -> list[tuple[str, str, float]]:
    """Pairs whose correct options overlap enough to suggest they test the same point.

    Every drop in the first review was a duplicate: a notebook often teaches one
    point as both a decision and a fix exercise, so two drafts can share an answer
    in different words. Word overlap is only a hint: at 0.35 it listed 32 pairs
    from that export and found 8 of the 12 duplicates the reviewers caught. So
    the report lists the pairs for review and does not count them as flagged."""
    words = [answer_words(i) for i in items]
    pairs = []
    for a in range(len(items)):
        for b in range(a + 1, len(items)):
            if words[a] and words[b]:
                overlap = len(words[a] & words[b]) / min(len(words[a]), len(words[b]))
                if overlap >= DUPLICATE_OVERLAP:
                    pairs.append((items[a]["id"], items[b]["id"], overlap))
    return sorted(pairs, key=lambda p: -p[2])


def main() -> int:
    use_model = "--no-draft" not in sys.argv
    model = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--model=")), "claude-haiku-5-5")
    limit = int(next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--limit=")), "0"))  # 0 = all
    trainer_tbs = trainer_tiebreakers()
    trainer_objs = trainer_objectives()
    if not trainer_tbs:
        print(
            f"warning: trainer not found at {TRAINER}; tiebreakers and objectives are not validated",
            file=sys.stderr,
        )
    tb_names = sorted(trainer_tbs.values()) if trainer_tbs else []

    out_dir = ROOT / "exports"
    out_dir.mkdir(exist_ok=True)
    items: list[dict[str, Any]] = []
    report = [f"# Draft questions from the notebooks ({date.today().isoformat()})", ""]
    extracted = 0
    for path in list_notebooks(ROOT / "notebooks"):
        cells = read_notebook(path)["cells"]
        skills = [s for s in notebook_skills(cells) if not trainer_objs or s in trainer_objs]
        if not skills:
            continue
        number = path.name[:2]
        sources = [("decision", d) for d in extract_decisions(cells)] + [
            ("fix", f) for f in extract_fixes(cells)
        ]
        extracted += len(sources)
        report.append(f"## {path.name}: {len(sources)} source(s), skills {', '.join(skills)}")
        for n, (kind, src) in enumerate(sources, 1):
            qid = f"NBL-{number}-{n}"
            if kind == "decision":
                tb = trainer_tbs.get(normalize(src["tiebreaker"]), src["tiebreaker"])
                material = decision_material(src, tb)
                tiebreakers, exhibit, docs = [tb], None, src["docs"]
            else:
                material = fix_material(src)
                tiebreakers = tb_names or ["Root cause"]
                exhibit, docs = {"lang": "python", "title": "Code under review", "body": src["broken"]}, []
            if limit and len(items) >= limit:
                break
            if not use_model:
                report.append(f"- {qid} ({kind}): {(src.get('situation') or src['symptom'])[:100]}")
                continue
            drafted = draft(material, skills, tiebreakers, model)
            # For fix items, the plain-SDK rewrite replaces the lab's own code as the exhibit.
            if drafted is not None and exhibit is not None and drafted["exhibit_code"].strip():
                exhibit = {**exhibit, "body": drafted["exhibit_code"].strip()}
            if drafted is None:
                report.append(f"- {qid} ({kind}): **no draft** (model reply was not usable)")
                continue
            domain = DOMAIN_KEY[drafted["objective"].split("-")[1].split(".")[0]]
            item = assemble(
                drafted,
                qid=qid,
                position=len(items) % 4,
                exhibit=exhibit,
                docs=docs,
                note=f"Drafted from notebooks/{path.name} ({kind}); review before use.",
                domain=domain,
            )
            items.append(item)
            problems = check(item, trainer_objs, trainer_tbs)
            report.append(
                f"- {qid} ({kind}, {item['objectives'][0]}, {item['tiebreaker']}): "
                f"{'OK' if not problems else 'CHECK: ' + '; '.join(problems)}"
            )

    if use_model:
        pairs = possible_duplicates(items)
        report += [
            "",
            f"## Possible duplicates ({len(pairs)})",
            "",
            "Pairs whose correct options overlap; keep one of each pair that tests the same point.",
            "",
        ]
        report += [f"- {a} / {b} ({overlap:.2f})" for a, b, overlap in pairs]
        header = (
            "/* Draft CCDV-F Exam Simulation items generated by anthropic-notebook-lab's\n"
            " * scripts/export_questions.py from its notebooks' decisions and fix exercises.\n"
            " * DRAFTS: review every item by hand, then move the good ones into a trainer\n"
            " * data file and run `npm run check` there. See exports/report.md. */\n"
        )
        body = ",\n".join(json.dumps(i, ensure_ascii=False) for i in items)
        (out_dir / "notebook-lab-drafts.js").write_text(
            f"{header}SIM_QUESTIONS.push(\n{body}\n);\n", encoding="utf-8", newline="\n"
        )
    (out_dir / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8", newline="\n")
    flagged = sum(1 for line in report if "CHECK:" in line or "no draft" in line)
    print(
        f"{extracted} source(s) extracted from the notebooks; {len(items)} drafted; {flagged} flagged for review."
    )
    print(f"Wrote exports/report.md{' and exports/notebook-lab-drafts.js' if use_model else ''}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
