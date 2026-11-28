"""Synthetic corpus: 3 types × 4 length classes × 10 documents = 120 (Ch3 Table 3.9). Seeded, so identical every run."""

from __future__ import annotations

import random
from dataclasses import dataclass

from faker import Faker
from jinja2 import Template

TYPES = ("memorandum", "internal report", "contract")
LENGTHS = (200, 500, 1500, 5000)

_TEMPLATES = {
    "memorandum": Template(
        "MEMORANDUM (FICTIONAL)\n\nTo: {{ to }}\nFrom: {{ sender }}\nDate: {{ date }}\nSubject: {{ subject }}"
        "{% for h, p in sections %}\n\n{{ h }}\n{{ p }}{% endfor %}"),
    "internal report": Template(
        "INTERNAL REPORT (FICTIONAL): {{ subject }}\nPrepared by {{ sender }} on {{ date }}"
        "{% for h, p in sections %}\n\n{{ loop.index }}. {{ h }}\n{{ p }}{% endfor %}"),
    "contract": Template(
        "AGREEMENT (FICTIONAL)\n\nThis agreement is made on {{ date }} between {{ to }} and {{ sender }}."
        "{% for h, p in sections %}\n\nClause {{ loop.index }}: {{ h }}\n{{ p }}{% endfor %}"),
}


_FIGURE_PHRASES = ("at a cost of", "with a budget of", "estimated at", "totalling", "worth about",
                   "for no more than", "up to", "rising to")


@dataclass(frozen=True)
class Doc:
    id: str
    type: str
    length: int
    text: str


def _paragraph(fake: Faker, rng: random.Random, words_left: int) -> str:
    sentences, count = [], 0
    target = min(words_left, rng.randint(50, 110))
    while count < target:
        s = fake.sentence(nb_words=rng.randint(8, 20))
        if rng.random() < 0.12:  # figures, phrased several ways so no phrase dominates the keyword feature
            phrase = rng.choice(_FIGURE_PHRASES)
            s = s[:-1] + f" {phrase} ${rng.randint(1, 99)}.{rng.randint(0, 9)}m."
        sentences.append(s)
        count += len(s.split())
    return " ".join(sentences)


def make_doc(doc_type: str, length: int, n: int, seed: int) -> Doc:
    rng = random.Random(f"{seed}:{doc_type}:{length}:{n}")
    fake = Faker("en_GB")
    fake.seed_instance(rng.randint(0, 2**31))
    sections, words = [], 30
    while words < length:
        head = fake.catch_phrase().capitalize()
        para = _paragraph(fake, rng, length - words)
        sections.append((head, para))
        words += len(para.split()) + len(head.split())
    text = _TEMPLATES[doc_type].render(
        to=f"{fake.company()} Committee", sender=fake.name(), date=fake.date_this_decade().strftime("%d %B %Y"),
        subject=fake.bs().capitalize(), sections=sections)
    return Doc(f"{doc_type[:3]}-{length}-{n:02d}", doc_type, length, text)


def generate(seed: int, per_cell: int = 10, types=TYPES, lengths=LENGTHS) -> list[Doc]:
    return [make_doc(t, n_words, i, seed) for t in types for n_words in lengths for i in range(per_cell)]


def split(docs: list[Doc], seed: int, tune_fraction: float = 0.30) -> tuple[set[str], set[str]]:
    """Stratified by type and length so both splits cover every cell."""
    rng = random.Random(f"{seed}:split")
    tune: set[str] = set()
    cells: dict[tuple[str, int], list[Doc]] = {}
    for d in docs:
        cells.setdefault((d.type, d.length), []).append(d)
    for cell in cells.values():
        ids = sorted(d.id for d in cell)
        rng.shuffle(ids)
        tune.update(ids[: max(1, round(len(ids) * tune_fraction))] if len(ids) > 1 else [])
    test = {d.id for d in docs} - tune
    return tune, test
