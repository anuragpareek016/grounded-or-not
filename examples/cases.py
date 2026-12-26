"""Example cases: supported, not supported, partly, contradiction, off-topic."""

REFERENCE = (
    "The company was founded in 2019 in Bengaluru. "
    "It sells accounting software to small businesses. "
    "In 2025 it had 120 employees and revenue of 40 crore rupees. "
    "The software does not support cryptocurrency payments."
)

CASES = [
    {
        "name": "1_supported",
        "answer": "The company was founded in 2019 in Bengaluru. "
                  "It sells accounting software to small businesses.",
        "expected": ["supported", "supported"],
    },
    {
        "name": "2_not_supported",
        "answer": "The company was founded in 2019 in Bengaluru. "
                  "It recently opened offices in London and New York.",
        "expected": ["supported", "not supported"],
    },
    {
        "name": "3_partly_supported_number_changed",
        "answer": "In 2025 the company had 120 employees and revenue of "
                  "90 crore rupees.",
        "expected": ["partly supported"],
    },
    {
        "name": "4_contradiction_negation",
        "answer": "The software supports cryptocurrency payments.",
        "expected": ["not supported"],
    },
    {
        "name": "5_off_topic",
        "answer": "The weather in Bengaluru is pleasant in December.",
        "expected": ["not supported"],
    },
]
