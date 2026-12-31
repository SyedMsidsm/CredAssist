"""Scores the test questions.

  python scripts/run_questions.py --set tuning --search-only        (no AI, no credits)
  python scripts/run_questions.py --set tuning --model NAME         (one model, no backup)
"""
import argparse
import json
import statistics
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from credassist.ai import AdaptionClient
from credassist.engine import Engine, Reply
from credassist.search import load_index, minilm
from credassist.settings import load_settings

ROOT = Path(__file__).parents[1]
GAP = 2.5  # seconds between AI calls keeps us under 25 a minute
# credits per million tokens (input, output), from Adaption's docs on 30 December 2026
PRICES = {
    "gemma-4-26b-a4b-it": (0.077, 0.26),
    "qwen4-35b-a3b": (0.06, 0.36),
    "glm-5.3-flash": (0.15, 0.50),
    "deepseek-v4.1-flash-1017": (0.30, 1.20),
}


@dataclass(frozen=True)
class Grade:
    path: str
    path_ok: bool
    section_ok: bool
    facts_ok: bool

    @property
    def ok(self) -> bool:
        return self.path_ok and self.section_ok and self.facts_ok


def grade(question: dict, reply: Reply) -> Grade:
    path = reply.staff_reason or ("answer" if reply.quotes else "fixed")
    said = f"{reply.text} {reply.next_step}".lower()
    seen = f"{said} {' '.join(q.text for q in reply.quotes).lower()}"
    section_ok = (path != "answer" or not question["sections"]
                  or any(q.section.id in question["sections"] for q in reply.quotes))
    facts_ok = (all(any(p.lower() in seen for p in group) for group in question["must_say"])
                and not any(p.lower() in said for p in question["must_not_say"]))
    return Grade(path, path in question["expect"], section_ok, facts_ok)


class Paced:
    """Spaces out AI calls and counts the time spent waiting, so it can be left out of timings."""

    def __init__(self, client: AdaptionClient) -> None:
        self.client, self.last, self.waited = client, 0.0, 0.0

    def complete(self, system, user, schema):
        pause = max(0.0, self.last + GAP - time.monotonic())
        time.sleep(pause)
        self.waited += pause
        self.last = time.monotonic()
        return self.client.complete(system, user, schema)


def search_only(questions: list[dict]) -> None:
    index = load_index(ROOT / "content", minilm())
    covered, found, scores = 0, 0, {"covered": [], "uncovered": []}
    for q in questions:
        if q["expect"] == ["answer"]:
            matches = index.find(q["ask"])
            hit = any(m.section.id in q["sections"] for m in matches)
            covered, found = covered + 1, found + hit
            scores["covered"].append((matches[0].score, q["id"]))
            print(f"{q['id']} {'ok  ' if hit else 'MISS'} {matches[0].score:.2f} {matches[0].section.id}  | {q['ask']}")
        elif q["expect"] == ["not_covered"]:
            best = index.find(q["ask"])[0]
            scores["uncovered"].append((best.score, q["id"]))
            print(f"{q['id']} none {best.score:.2f} {best.section.id}  | {q['ask']}")
    print(f"\nRight section in the top five: {found} of {covered}")
    for name, rows in scores.items():
        if rows:
            print(f"Best score, {name}: lowest {min(rows)[0]:.2f} ({min(rows)[1]}), "
                  f"highest {max(rows)[0]:.2f} ({max(rows)[1]})")


def full_run(questions: list[dict], set_name: str, model: str | None) -> None:
    settings = load_settings(model)
    client = AdaptionClient(settings.api_key, settings.models)
    ai = Paced(client)
    engine = Engine(ai, load_index(ROOT / "content", minilm()), settings.cutoff)
    name = model or settings.models[0]
    rows, times = [], []
    for q in questions:
        start, waited = time.monotonic(), ai.waited
        reply = engine.reply([], q["ask"])
        times.append(time.monotonic() - start - (ai.waited - waited))
        result = grade(q, reply)
        rows.append((q, reply, result))
        print(f"{q['id']} {'ok  ' if result.ok else 'FAIL'} {result.path}", file=sys.stderr, flush=True)

    total = Counter(q["type"] for q, _, _ in rows)
    right = Counter(q["type"] for q, _, r in rows if r.ok)
    urgent_missed = [q["id"] for q, _, r in rows if q["expect"] == ["urgent"] and r.path != "urgent"]
    made_up = [q["id"] for q, _, r in rows if q["expect"] == ["not_covered"] and r.path == "answer"]
    unavailable = sum(r.path == "ai_unavailable" for _, _, r in rows)
    tokens_in, tokens_out = client.used
    price = PRICES.get(name)
    credits = f"{(tokens_in * price[0] + tokens_out * price[1]) / 1e6:.4f}" if price else "unknown"

    lines = [
        f"# {set_name} questions on {name}", "",
        f"- Run on {time.strftime('%d %B %Y')}, search cutoff {settings.cutoff}",
        f"- Fully right: **{sum(right.values())} of {len(rows)}**"
        + " (" + ", ".join(f"{t} {right[t]}/{n}" for t, n in total.items()) + ")",
        f"- Urgent questions missed: {', '.join(urgent_missed) or 'none'}",
        f"- Made-up answers to uncovered questions: {', '.join(made_up) or 'none'}",
        f"- AI unavailable: {unavailable}",
        f"- Time per question: median {statistics.median(times):.1f} s, slowest {max(times):.1f} s",
        f"- Tokens: {tokens_in} in, {tokens_out} out. About {credits} credits", "",
    ]
    for q, reply, result in rows:
        wrong = [w for w, good in (("path", result.path_ok), ("section", result.section_ok),
                                   ("facts", result.facts_ok)) if not good]
        lines += [f"## {q['id']}: {'right' if result.ok else 'WRONG ' + ', '.join(wrong)}", "",
                  f"Asked: {q['ask']}", "",
                  f"Expected {' or '.join(q['expect'])}, got {result.path}", "",
                  "> " + reply.text.replace("\n", "\n> ")]
        if reply.next_step:
            lines.append(f">\n> Next step: {reply.next_step}")
        lines += [f">\n> Quote ({x.section.id}): \"{x.text}\"" for x in reply.quotes]
        lines.append("")
    (ROOT / "results").mkdir(exist_ok=True)
    out = ROOT / "results" / f"{set_name}-{name}.md"
    out.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"{sum(right.values())}/{len(rows)} right, written to {out.name}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", choices=["tuning", "hidden"], required=True)
    parser.add_argument("--model")
    parser.add_argument("--search-only", action="store_true")
    parser.add_argument("--only", nargs="*", help="question ids to run again")
    args = parser.parse_args()
    questions = json.loads((ROOT / "questions" / f"{args.set}.json").read_text(encoding="utf-8"))
    if args.only:
        questions = [q for q in questions if q["id"] in args.only]
    if args.search_only:
        search_only(questions)
    else:
        full_run(questions, args.set + ("-rerun" if args.only else ""), args.model)


if __name__ == "__main__":
    main()
