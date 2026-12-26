# Grounded or not

Checks whether an AI answer is actually supported by a reference text,
claim by claim. Deterministic, Python standard library only, no API calls,
no cost. Built for the ID8NXT take-home.

## Run it

```bash
cd id8nxt-grounded-or-not

python3 grounded.py \
  --reference "The company was founded in 2019 in Bengaluru. In 2025 it had 120 employees." \
  --answer "The company was founded in 2019 in Bengaluru. It opened an office in London."
```

Output:

```
1. [SUPPORTED] score=1.0
   claim: The company was founded in 2019 in Bengaluru.
   reference: The company was founded in 2019 in Bengaluru.
2. [NOT SUPPORTED] score=0.0
   claim: It opened an office in London.
   reference: (none)
   note: no reference sentence covers this claim

Summary: 1 supported, 0 partly, 1 not supported
Grounded: NO
```

Options:
- `--reference @file.txt` and `--answer @file.txt` read from files.
- `--required "120 employees in 2025"` flags a required fact the answer
  omitted (repeatable).
- `--json` prints machine-readable output.
- Exit code 0 if fully grounded, 1 otherwise, so it can gate a pipeline.

As a library:

```python
from grounded import check_answer
report = check_answer(reference_text, answer_text)
for claim in report["claims"]:
    print(claim["verdict"], claim["claim"], claim["reference_excerpt"])
```

## Tests

```bash
python3 -m unittest test_grounded -v
```

Fourteen tests cover the five example cases in `examples/cases.py`
(supported, not supported, partly supported with a changed number,
contradiction by negation, off-topic), excerpt presence, omitted-fact
flagging, sentence splitting and empty input.

## Example cases

| Case | Answer claim | Verdict | Why |
|---|---|---|---|
| Supported | Founded in 2019 in Bengaluru | supported | exact reference match |
| Not supported | Opened offices in London and New York | not supported | no reference sentence covers it |
| Partly | Revenue of 90 crore rupees | partly supported | words match, number differs from 40 |
| Contradiction | Software supports cryptocurrency payments | not supported | reference says it does not |
| Off-topic | Weather in Bengaluru is pleasant | not supported | unrelated to reference |

## Architecture

```
reference text --+--> split_sentences --> normalise/content_words --+
                 |                                                    v
answer text -----+--> claim sentences ----------------------> check_claim
                                                                      |
                          number check + negation check --------------+
                                                                      v
                                              verdict + excerpt + notes
```

One module, `grounded.py`, standard library only. `examples/cases.py`
holds the five cases, `test_grounded.py` the tests.

## Design

1. Split the answer into claim sentences and the reference into sentences.
2. Normalise words: lowercase, small synonym map, light suffix stemming,
   stopwords removed.
3. For each claim, score every reference sentence by the fraction of the
   claim's content words it contains. Keep the best sentence as the excerpt.
4. Verdict from the best score: 0.65+ supported, 0.35+ partly supported,
   below that not supported.
5. Two meaning-flip checks on top of word overlap:
   - Numbers: a claim number absent from the excerpt downgrades supported
     to partly supported (right topic, wrong figure).
   - Negation: if claim and excerpt disagree on negation and clearly cover
     the same thing, the claim is not supported (contradiction).
6. Optional: required facts are checked against the whole answer and
   omissions are flagged.

Why deterministic word overlap instead of an LLM judge: it is free, instant,
repeatable, explainable line by line, and every verdict comes with the exact
reference excerpt as evidence. For a first filter in front of a human or a
model judge, that auditability matters more than nuance.

## Limitations (honest)

- Paraphrases with very different vocabulary score low and can be marked
  not supported even when true. The synonym map only covers common cases.
- One claim per sentence is assumed. A sentence mixing a true and a false
  fact gets one blended verdict.
- Word order and roles are ignored: "A acquired B" and "B acquired A" look
  identical.
- Numbers are matched exactly; "40 crore" vs "400 million" will mismatch.
- Negation detection is keyword based, so double negatives confuse it.
- It checks support against the given reference only. If the reference
  itself is wrong, a supported verdict just means faithful to a wrong source.

## What I would change with more time

- Embeddings (for example a small sentence-transformer) for semantic match,
  keeping the number and negation checks as hard rules on top.
- Claim splitting below sentence level using dependency parsing, so mixed
  sentences get separate verdicts.
- Number normalisation across units and formats (crore/million, dates).
- A labelled evaluation set of claim/reference pairs to tune the 0.65/0.35
  thresholds with precision/recall numbers instead of judgement.
- Optional LLM judge only for the partly-supported band, where nuance
  actually decides, keeping cost and variance low.
