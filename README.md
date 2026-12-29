# biomed-data-scout

An AI agent that scans open biomedical data repositories every day, tells you which new datasets are worth working on, and proposes studies for your research goal, with the literature behind them.

[Türkçe README](README.tr.md)

**No API key needed.** Open the project in [Claude Code](https://claude.com/claude-code) and it runs on your own Claude account.

## Getting started

You need a Claude plan that includes Claude Code, and Python 3.11+ (or [uv](https://docs.astral.sh/uv/)).

```bash
git clone https://github.com/Atakanisik/dataset-scout.git biomed-data-scout
cd biomed-data-scout
claude
```

Then state your goal:

```
/find-datasets I want to predict muscle fatigue from wearable EMG, independent of the subject
```

or scan your categories for new datasets:

```
/daily-scan
```

Already have a dataset in mind? Give its link, DOI or name:

| Command | What you get |
|---|---|
| `/check-usability PTB-XL` | Whether it exists, its quality measured from its files, what it can and cannot be used for |
| `/check-history PTB-XL` | When it was published and changed, who used it, what they asked and found |
| `/create-idea PTB-XL` | Novel research ideas for the gaps left in the literature, each tested against existing work |

You can add what you have in mind: `/check-usability PTB-XL for training an arrhythmia classifier`, `/create-idea PTB-XL at master's thesis level`.

Each of these takes about 5-15 minutes, because it reads the files and the papers.

Unedited reports from real runs: [usability of PTB-XL](examples/check-usability-PTB-XL.tr.md) (asked in Turkish), [history of BUS-BRA](examples/check-history-BUS-BRA.md), [ideas for a dementia EEG dataset](examples/create-idea-dementia-EEG.md).

You can also just ask in plain words. **Write in your own language and the report comes in that language.** Fixed headings are available in English and Turkish; for other languages the headings stay in English.

The required packages are installed into `.venv` on the first run. Reports are written to `reports/`.

It also works in the Claude desktop app and at [claude.ai/code](https://claude.ai/code). In the cloud you first need to open [network access](#network-access-in-the-cloud).

Usage counts toward your own Claude plan's limits. On busy days you can cap it with `/daily-scan at most 15 records`; the rest queues for the next run.

## What it does

**You state a goal, it does the research.** The report contains:
- Suitable datasets **published in the last 6 months** and, separately, **older but suitable** ones
- For each dataset: what it contains, how it fits the goal, strengths and limitations
- Study proposals: research question, hypothesis, method, validation plan, related work, risks
- References and the limits of the search

**It scans for what is new.** It finds new datasets in the categories of `config.yaml`, scores them out of 12, puts those worth working on first and arranges the rest by category. A dataset is reported only once.

**It examines a single dataset.**
- *Usability:* scores eight dimensions such as label quality, scale and leakage safety, and says for each whether it was seen in the files or only stated by the source. Missing values, duplicates, class counts, recordings per person and whether a supplied split keeps people apart are measured from the metadata tables; large archives are looked into without downloading them.
- *History:* versions, the studies that used it with their questions and findings, where results conflict, and what nobody seems to have asked.
- *Ideas:* works as an expert in biomedical and electrical engineering, signal and image processing and AI. Every idea comes with its mechanism, method, evaluation, closest work, risks and a first step. Ideas that turned out to exist already are listed too.

The Python program in this repository does the searching and checking; Claude does the reading and judging.

## Safeguards against made-up information

- Dataset names, dates, licenses, links and references are written **from the source's own record, not by the AI**.
- The record's date, not Claude, decides what falls in the last 6 months. The report says what each date means (first publication, new version, update).
- Claude must give a verbatim quote from the record for every dataset; if the quote is not in the record, the report is sent back.
- Only papers that were really found can be cited.
- In a dataset's history, every number given as a finding must appear in the text of that paper, and the report says whether the full text or only the abstract was read.
- An idea is accepted only if the searches listed for its novelty were really run and the closest papers were opened.
- Sources that could not be scanned are named in the report.

**Its limits:** `/find-datasets` and `/daily-scan` read descriptions and abstracts, not the data files. The three single-dataset commands also read file lists, tables and text files, but not the signals or images themselves. Files behind an access agreement and papers without open full text stay closed to it. "Novel" means that nothing was found in the searches listed, not that nothing exists. The checks prevent invented sources but do not guarantee that an interpretation is right. Check the dataset and the citations yourself before starting a study.

## Sources

| Source | Note |
|---|---|
| PhysioNet, OpenNeuro, Mendeley Data, Zenodo, Figshare, Hugging Face | No key needed |
| DataCite | No key needed. Covers repositories such as Dryad, Dataverse, OSF and university archives |
| Kaggle | Needs a free key. Gives only the date of the last update |
| Europe PMC, OpenAlex | For the literature search |

## Every day, automatically

With Claude's scheduled tasks in the cloud (in research preview, on Pro plans and above) it scans even when your computer is off:

1. **Fork** this repository to your own GitHub account. The reports are written there; in a public fork, everyone can see them.
2. Create a new task at [claude.ai/code/routines](https://claude.ai/code/routines), select your fork and set it to daily.
3. Use these instructions:

   > Run the daily-scan skill and write the report in English. When done, commit the new report and data/seen.json and push them directly to the main branch. Sum up the datasets worth working on.

4. Open the network access below in the cloud environment you select, and run the task once by hand to try it.

"Directly to the main branch" matters: otherwise Claude pushes to a separate branch, `data/seen.json` does not reach the main branch, and the same datasets are reported again the next day.

### Network access in the cloud

By default, cloud environments cannot reach the data repositories. In the environment's settings, with **Network access: Limited**, add these to **Allowed domains**:

```
physionet.org
openneuro.org
data.mendeley.com
zenodo.org
api.figshare.com
huggingface.co
api.datacite.org
www.kaggle.com
www.ebi.ac.uk
api.openalex.org
```

To let the single-dataset commands look into files, also add the servers that hold them:

```
physionet-open.s3.amazonaws.com
s3.amazonaws.com
prod-dcd-datasets-public-files-eu-west-1.s3.eu-west-1.amazonaws.com
ndownloader.figshare.com
44c1cec316ec56bca76dfd65d2882b20.r2.cloudflarestorage.com
us.aws.cdn.hf.co
```

Keep **Allow package managers** checked. None of this is needed on your own computer.

## Categories

| Category | Subdivision |
|---|---|
| EMG and movement, ECG and heart, EEG and brain signals, wearables and PPG | none |
| Radiology | Modality (X-ray, CT, MRI, ultrasound, mammography, nuclear medicine) → body region |
| Pathology | Tissue type |
| Other medical images (fundus, OCT, dermoscopy, endoscopy...) | none, one list |

The daily report nests its headings this way. Datasets with more than one modality, such as PET/CT, are grouped under "Modality: multiple". Claude does the classification; with `--no-llm` it is a rough one based on keywords.

PDF papers uploaded as "datasets", reviews, case reports and non-medical images (fossil CT, materials analysis) are filtered out beforehand. This is also why micro-CT is not in radiology.

### Adapting it to your field

Add or change categories in `config.yaml`:

```yaml
categories:
  respiratory:
    name: Respiratory sounds
    queries: ["lung sound", "respiratory sound"]          # searches sent to the sources
    keywords: ["lung sound", "respiratory sound", "wheez"] # phrases a result must contain
    context: ["patient", "clinical"]                      # optional: one of these must occur too
    exclude: ["canine"]                                   # drops the result
    axes:                                                 # optional: subheadings in the report
      - name: Disease
        values:
          Asthma: ["asthma"]
          COPD: ["copd"]
```

A dataset that fits several categories is shown under the one listed first, with the others named next to it.

## Without Claude

The search part works on its own, free of charge, without assessments or proposals:

```bash
python3 scout.py sources                           # do the sources work?
python3 scout.py search "surface EMG" --days 30
python3 scout.py scan --no-llm                     # list of new datasets by category
```

On Windows, type `python` instead of `python3`. For Kaggle, set the environment variable `KAGGLE_API_TOKEN` (or `KAGGLE_USERNAME` and `KAGGLE_KEY`). If you hit OpenAlex's limit, you can add `OPENALEX_API_KEY`.

### With an API key

Instead of Claude Code, it can also run with a [Claude Console](https://platform.claude.com) key, billed per token:

```bash
pip install -e ".[api]"
export ANTHROPIC_API_KEY=...
scout ask "your goal" --lang en
scout scan
```

If you add `ANTHROPIC_API_KEY` under **Settings → Secrets and variables → Actions**, `.github/workflows/daily.yml` scans every day at 04:17 UTC and opens a GitHub issue with the result, in the `language` set in `config.yaml`. Do not combine it with the scheduled task, or the work is done twice. Without the key it does nothing.

## Limits

- `scan.max_evaluate` sets how many datasets are assessed per day at most. The rest is not lost but left for the next day. The default categories yield about 40 new records a day on average (measured in December 2026, without Kaggle).
- The first scan looks back only 3 days; on later days the window grows to `scan.days`. For older datasets, state a goal.
- Your goal and the records found are sent to Claude. For confidential research ideas, consider your account's data retention settings.

## Development

```bash
pip install -e ".[dev]"
pytest
```

To add a source, derive from `Source` in `src/biomed_data_scout/sources/` and add it to the list in `sources/__init__.py`. To add a report language, add a table in `src/biomed_data_scout/i18n.py`.

## License

MIT. The datasets it finds have their own licenses; check them before use.
