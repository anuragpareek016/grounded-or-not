"""Grounded or not: check whether an AI answer is supported by a reference.

Deterministic, Python standard library only, no API calls.

Idea in one line: split the answer into claim sentences, then for each claim
find the reference sentence that shares the most meaningful words with it.
High overlap -> supported, medium -> partly supported, low -> not supported.
Numbers and negations are checked separately because they flip meaning.
"""
import argparse
import json
import re
import sys
from typing import Optional, Sequence

SUPPORTED_AT = 0.65
PARTLY_AT = 0.35

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "in", "on", "at", "for", "and", "or", "but", "with",
    "by", "from", "as", "it", "its", "this", "that", "these", "those",
    "has", "have", "had", "will", "would", "can", "could", "may", "might",
    "than", "then", "so", "such", "into", "over", "under", "about",
    "there", "their", "they", "he", "she", "we", "you", "i",
}
NEGATIONS = {"not", "no", "never", "none", "cannot", "can't", "doesn't",
             "isn't", "aren't", "wasn't", "weren't", "without"}
# Small synonym map so simple paraphrases still match.
SYNONYMS = {
    "bought": "purchase", "buy": "purchase", "purchased": "purchase",
    "big": "large", "huge": "large", "quick": "fast", "rapid": "fast",
    "started": "begin", "began": "begin", "ended": "finish",
    "finished": "finish", "made": "make", "built": "build",
    "shows": "show", "showed": "show", "says": "say", "said": "say",
    "got": "get", "received": "get", "gave": "give", "given": "give",
    "approx": "approximately", "around": "approximately",
    "nearly": "approximately", "almost": "approximately",
}


def split_sentences(text: str) -> list[str]:
    """Split text into sentences on . ! ? keeping it simple."""
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def normalise(word: str) -> str:
    """Lowercase, map synonyms, strip a common suffix."""
    word = word.lower().strip(".,!?;:\"'()[]")
    word = SYNONYMS.get(word, word)
    # Very light stemming: drop common endings.
    for suffix in ("ing", "edly", "edly", "ed", "es", "s"):
        if len(word) > 4 and word.endswith(suffix):
            word = word[: -len(suffix)]
            break
    return word


def content_words(text: str) -> list[str]:
    """Meaningful words only: no stopwords, normalised."""
    words = re.findall(r"[A-Za-z']+", text)
    result = []
    for w in words:
        n = normalise(w)
        if n and n not in STOPWORDS:
            result.append(n)
    return result


def numbers_in(text: str) -> list[float]:
    """Return numbers as floats, handling commas and % signs."""
    found = re.findall(r"\d[\d,]*\.?\d*", text)
    out = []
    for f in found:
        try:
            out.append(float(f.replace(",", "")))
        except ValueError:
            pass
    return out


def has_negation(text: str) -> bool:
    """True if the sentence contains a negation word."""
    words = {w.lower().strip(".,!?;:") for w in text.split()}
    return bool(words & NEGATIONS)


def overlap_score(claim_words: Sequence[str], sentence_words: Sequence[str]) -> float:
    """Fraction of claim content words present in the sentence."""
    if not claim_words:
        return 0.0
    sentence_set = set(sentence_words)
    hits = sum(1 for w in claim_words if w in sentence_set)
    return hits / len(claim_words)


def check_claim(claim: str, reference_sentences: Sequence[str]) -> dict:
    """Verdict for one claim against every reference sentence."""
    claim_words = content_words(claim)
    claim_numbers = numbers_in(claim)

    best_sentence, best_score = None, 0.0
    for sentence in reference_sentences:
        score = overlap_score(claim_words, content_words(sentence))
        if score > best_score:
            best_sentence, best_score = sentence, score

    notes = []
    # Number check: a claim number missing from the best sentence is a red flag.
    number_mismatch = False
    if claim_numbers and best_sentence:
        ref_numbers = numbers_in(best_sentence)
        for n in claim_numbers:
            if not any(abs(n - r) < 1e-9 for r in ref_numbers):
                number_mismatch = True
                notes.append(f"number {n:g} not found in reference excerpt")

    # Negation check: claim negates but reference does not (or vice versa).
    negation_mismatch = False
    if best_sentence and has_negation(claim) != has_negation(best_sentence):
        # Only meaningful when the sentences are clearly about the same thing.
        if best_score >= 0.5:
            negation_mismatch = True
            notes.append("negation differs from reference (possible contradiction)")

    if best_score >= SUPPORTED_AT and not number_mismatch and not negation_mismatch:
        verdict = "supported"
    elif best_score >= PARTLY_AT and not negation_mismatch:
        verdict = "partly supported"
        if number_mismatch:
            notes.append("words match but a number differs, so only partly")
    else:
        verdict = "not supported"
        if best_score < PARTLY_AT:
            notes.append("no reference sentence covers this claim")

    excerpt = best_sentence if best_score >= PARTLY_AT else None
    return {
        "claim": claim,
        "verdict": verdict,
        "score": round(best_score, 2),
        "reference_excerpt": excerpt,
        "notes": notes,
    }


def check_answer(reference: str, answer: str, required_facts: Optional[Sequence[str]] = None) -> dict:
    """Main function. Returns a dict with per-claim verdicts and a summary."""
    reference_sentences = split_sentences(reference)
    claims = split_sentences(answer)
    results = [check_claim(c, reference_sentences) for c in claims]

    # Optional stretch: flag required facts the answer omitted.
    omitted = []
    if required_facts:
        answer_words = set(content_words(answer))
        for fact in required_facts:
            fact_words = content_words(fact)
            if fact_words and overlap_score(fact_words, list(answer_words)) < 0.5:
                omitted.append(fact)

    counts = {"supported": 0, "partly supported": 0, "not supported": 0}
    for r in results:
        counts[r["verdict"]] += 1

    return {
        "claims": results,
        "summary": counts,
        "omitted_required_facts": omitted,
        "grounded": counts["not supported"] == 0 and counts["partly supported"] == 0,
    }


def print_report(report: dict) -> None:
    """Human readable report, one block per claim."""
    for i, r in enumerate(report["claims"], 1):
        print(f"{i}. [{r['verdict'].upper()}] score={r['score']}")
        print(f"   claim: {r['claim']}")
        print(f"   reference: {r['reference_excerpt'] or '(none)'}")
        for note in r["notes"]:
            print(f"   note: {note}")
    s = report["summary"]
    print(f"\nSummary: {s['supported']} supported, "
          f"{s['partly supported']} partly, {s['not supported']} not supported")
    if report["omitted_required_facts"]:
        print("Omitted required facts:")
        for fact in report["omitted_required_facts"]:
            print(f"  - {fact}")
    print("Grounded:", "YES" if report["grounded"] else "NO")


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point. Exit 0 grounded, 1 not, 2 usage error."""
    parser = argparse.ArgumentParser(
        description="Check if an AI answer is grounded in a reference text.")
    parser.add_argument("--reference", help="reference text, or @file to read it")
    parser.add_argument("--answer", help="AI answer text, or @file to read it")
    parser.add_argument("--required", action="append", default=[],
                        help="a required fact that must appear (repeatable)")
    parser.add_argument("--json", action="store_true", help="output JSON")
    args = parser.parse_args(argv)

    def load(value, label):
        if value is None:
            print(f"Missing --{label}", file=sys.stderr)
            sys.exit(2)
        if value.startswith("@"):
            with open(value[1:], encoding="utf-8") as f:
                return f.read()
        return value

    report = check_answer(load(args.reference, "reference"),
                          load(args.answer, "answer"),
                          required_facts=args.required or None)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_report(report)
    return 0 if report["grounded"] else 1


if __name__ == "__main__":
    sys.exit(main())
