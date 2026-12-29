"""First assessment of the new datasets found by the daily scan."""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from .config import Category, Config
from .llm import EVIDENCE_RULES, FALLBACK, ModelError, Usage, check_stop, is_verbatim
from .models import Dataset

BATCH = 8
MAX_DESCRIPTION = 5000

SYSTEM = f"""\
You are an experienced researcher in biomedical signal processing and medical image analysis. You screen newly published open \
datasets for a research group: which ones are worth their time, and which are not?

Score each dataset from 0 to 3 on four criteria:
- documentation: how clearly are the acquisition protocol, devices and variables described?
- label_quality: is there a reference measurement, expert label or clinical diagnosis, and how was it obtained?
- scale: are the numbers of participants and recordings sufficient for the purpose? What counts is independent subjects, not recordings.
- originality: is it primary (newly collected) data? It is worth more if few other open datasets fill the same gap.
For image datasets also check: is the number of patients given separately from the number of images, slices or patches; where do \
the labels come from (extracted from reports, a single reader, expert consensus, confirmed by pathology); how many centres, \
devices or scanners; raw format (DICOM, NIfTI, WSI) or compressed JPEG/PNG; is any ready-made train/test split at patient level; \
in pathology, are staining and magnification stated.
If the information is missing, give 0 for that criterion and say "not specified" in the rationale.

Verdict:
- "worthwhile": good enough to support an original, publishable question, and the record shows it.
- "watch": promising, but critical information is missing or access is restricted.
- "reject": a re-upload or derivative of a known dataset, synthetic or toy data, an undocumented upload, only a paper supplement, \
or unrelated to the category.
Be selective: most daily uploads should be "reject". Put any suspicion of a re-upload (e.g. a copy of MIT-BIH, PTB-XL, BraTS, LIDC-IDRI, TCGA or a Kaggle collection) in the warnings.

{EVIDENCE_RULES}

Write every text field except quote in the given report language, short and concrete. No empty phrases such as "holds great potential"."""


class Label(BaseModel):
    axis: str
    values: list[str]


class Evaluation(BaseModel):
    key: str
    documentation: Literal[0, 1, 2, 3]
    label_quality: Literal[0, 1, 2, 3]
    scale: Literal[0, 1, 2, 3]
    originality: Literal[0, 1, 2, 3]
    verdict: Literal["worthwhile", "watch", "reject"]
    content: str = Field(description="What the dataset contains: 1-2 sentences, only from the record")
    rationale: str = Field(description="Reason for the verdict: 1-3 sentences")
    study_idea: str = Field(
        description="For 'worthwhile' and 'watch': a testable research question and how to test it, 1-2 sentences. Empty for 'reject'."
    )
    warnings: list[str] = Field(description="Problems such as leakage, re-upload, small sample, license, ethics")
    quote: str = Field(description="Exact copy from the record of the sentence that best supports the verdict; empty if there is no description")

    classification: list[Label] = Field(
        description="For each axis defined for the record's category, the matching values from the given ones. Empty list if there are no axes."
    )

    @property
    def labels(self) -> dict[str, list[str]]:
        return {x.axis: x.values for x in self.classification}

    @property
    def score(self) -> int:
        return self.documentation + self.label_quality + self.scale + self.originality


class Batch(BaseModel):
    evaluations: list[Evaluation]


def evaluate(client, cfg: Config, datasets: list[Dataset], categories: dict[str, list[str]], usage: Usage) -> dict[str, Evaluation]:
    out: dict[str, Evaluation] = {}
    for start in range(0, len(datasets), BATCH):
        chunk = datasets[start : start + BATCH]
        for _ in range(2):  # if records are skipped, ask once more for just those
            missing = [d for d in chunk if d.key not in out]
            if missing:
                out |= _evaluate_batch(client, cfg, missing, categories, usage)
    return out


def _evaluate_batch(client, cfg: Config, chunk: list[Dataset], categories: dict[str, list[str]], usage: Usage) -> dict[str, Evaluation]:
    prompt = describe(cfg, chunk, categories, MAX_DESCRIPTION)
    try:
        response = client.beta.messages.parse(
            model=cfg.model.triage,
            max_tokens=16000,
            system=SYSTEM,
            output_config={"effort": cfg.model.triage_effort},
            output_format=Batch,
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            **FALLBACK,
        )
    except ValidationError as e:
        raise ModelError("The model returned an incomplete assessment.") from e
    usage.add(response)
    check_stop(response, "end_turn")
    if response.parsed_output is None:
        raise ModelError("The model returned an empty assessment.")
    out = {}
    for ev in response.parsed_output.evaluations:
        d = next((d for d in chunk if d.key == ev.key), None)
        if d is None:
            continue
        if quote_is_invented(ev, d):
            ev.quote = ""
            ev.warnings.append("The quote given by the model is not in the record and was removed; verify this assessment at the source.")
        out[ev.key] = keep_known_labels(ev, cfg.categories[categories[d.key][0]])
    return out


def describe(cfg: Config, chunk: list[Dataset], categories: dict[str, list[str]], max_description: int) -> str:
    """Writes out the records to assess, the allowed class names and the instructions."""
    first = {d.key: cfg.categories[categories[d.key][0]] for d in chunk}
    records = json.dumps(
        [d.as_dict(max_description) | {"category": first[d.key].name} for d in chunk], ensure_ascii=False, indent=1
    )
    axes = {c.name: {a.name: list(a.values) for a in c.axes} for c in first.values() if c.axes}
    return (
        f"<records>\n{records}\n</records>\n\n<axes>\n{json.dumps(axes, ensure_ascii=False)}\n</axes>\n\n"
        f"Report language: {cfg.language}\n\n"
        "Write one assessment per record and copy its key exactly. In classification use only the axis and value names of "
        "that record's category, exactly as given. Classify by the images the dataset really contains, not by every organ or "
        "method its description mentions; leave the values empty if none fits."
    )


def quote_is_invented(ev: Evaluation, d: Dataset) -> bool:
    return bool(ev.quote) and not is_verbatim(ev.quote, f"{d.title} {d.description}")


def keep_known_labels(ev: Evaluation, category: Category) -> Evaluation:
    allowed = {a.name: a.values for a in category.axes}
    ev.classification = [
        Label(axis=x.axis, values=[v for v in dict.fromkeys(x.values) if v in allowed[x.axis]])
        for x in ev.classification
        if x.axis in allowed
    ]
    return ev
