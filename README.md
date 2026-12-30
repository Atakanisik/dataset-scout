# biomed-data-scout

[Türkçe README](README.tr.md)

## Purpose

Finding the right open dataset for a biomedical study takes days: it means searching many repositories by hand, working out what the files really contain, and reading who has already done what with them. **biomed-data-scout is an AI agent that does this groundwork for you.** It is made for researchers and students working with biomedical signals and images (ECG, EEG, EMG, wearables, radiology, pathology).

It answers five questions:

| Your question | Command |
|---|---|
| Which open datasets fit my research goal, and what could I study with them? | `/find-datasets` |
| What new datasets came out, and which are worth working on? | `/daily-scan` |
| Is this dataset good enough, and what can it not be used for? | `/check-usability` |
| Who has used this dataset, and what did they ask and find? | `/check-history` |
| What new research could be done with it? | `/create-idea` |

Each answer is a written report with its sources, saved in `reports/`. Examples from real runs, unedited: [usability of PTB-XL](examples/check-usability-PTB-XL.tr.md) (in Turkish), [history of BUS-BRA](examples/check-history-BUS-BRA.md), [the last 5 years of MIT-BIH Arrhythmia](examples/check-history-MIT-BIH-last-5-years.tr.md) (in Turkish), [ideas for a dementia EEG dataset](examples/create-idea-dementia-EEG.md).

**How it is built.** Claude is the brain: it decides what to search, reads, and judges. The Python program in this repository gives it its tools and checks its work: it searches the sources, measures the files, and sends a report back if a quote or number in it is not in the source. The skill files in `.claude/skills/` only describe each task. **It runs in [Claude Code](https://claude.com/claude-code) on your own Claude account; no API key is needed.**

## Installation

You need:
- A Claude plan that includes Claude Code (Pro or higher; the free plan does not include it)
- [Python](https://www.python.org/downloads/) 3.11 or newer
- [Git](https://git-scm.com/downloads)

**1. Install Claude Code**, if you do not have it:

```bash
curl -fsSL https://claude.ai/install.sh | bash      # macOS, Linux, WSL
irm https://claude.ai/install.ps1 | iex             # Windows PowerShell
```

**2. Download this project:**

```bash
git clone https://github.com/Atakanisik/dataset-scout.git biomed-data-scout
cd biomed-data-scout
```

**3. Install the packages and check the sources:**

```bash
python3 scout.py sources        # on Windows: python scout.py sources
```

The first run installs everything the project needs (`httpx`, `pydantic`, `PyYAML`, `openpyxl`) into the `.venv` folder of the project; you do not install any library yourself. Then a ✓ is shown for every source that works. `✗ kaggle` is normal without a [Kaggle key](#without-claude); the others work without it.

**4. Start Claude Code in this folder** and sign in with your Claude account when asked:

```bash
claude
```

To update later: `git pull`. It also works in the Claude desktop app and at [claude.ai/code](https://claude.ai/code); in the cloud you first need to open [network access](#network-access-in-the-cloud).

## Usage

Type a command in Claude Code. Give a dataset by its link, DOI or name.

### `/find-datasets`: datasets for a goal

```
/find-datasets I want to predict muscle fatigue from wearable EMG, independent of the subject
```

Lists suitable datasets of the last 6 months first, then older ones, and proposes studies.

### `/daily-scan`: what is new

```
/daily-scan
/daily-scan at most 15 records
```

Scans the [categories](#categories) for new datasets and scores them. What does not fit in the limit waits for the next run. It can also run [every day by itself](#every-day-automatically).

### `/check-usability`: is this dataset good enough?

```
/check-usability PTB-XL
/check-usability PTB-XL for training an arrhythmia classifier
/check-usability "/home/me/my-ecg-study"
```

Says whether the dataset exists, measures its quality, and lists what it can and cannot be used for.

It also takes a folder on your computer, for example your own data before you publish it. The parts of tables and text files that the agent reads are sent to Claude, so use only de-identified data that you are allowed to share.

### `/check-history`: what has been done with it?

```
/check-history PTB-XL
/check-history PTB-XL last 5 years
/check-history https://physionet.org/content/mitdb/1.0.0/ last 10 years
```

Tells when the dataset was published and changed, which studies used it, what they asked and what they found. **With a period such as "last 5 years" or "last 10 years" only studies from that period are covered;** any number of years works. Without one, all years are covered. The paper that introduced the dataset is always included, and a question is called unasked only after older studies were searched too.

### `/create-idea`: what could be done next?

```
/create-idea PTB-XL
/create-idea PTB-XL at master's thesis level
```

Proposes novel research ideas for the gaps in the literature, each tested against existing work.

### Good to know

- **Language:** write in your own language and the report comes in that language. Fixed headings exist in English and Turkish; for other languages they stay in English.
- **Plain words work too:** "who has used the BUS-BRA dataset in the last 5 years?"
- **Time:** the three commands for a single dataset take about 5-15 minutes each, because they read files and papers.
- **Cost:** usage counts toward your own Claude plan's limits.

## What the reports contain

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

## How well does it work?

This is not known yet. [`benchmark/`](benchmark/README.md) holds a test for `/check-usability`: defects are planted in copies of real datasets, and it is counted how many the agent finds, compared with Claude Code without this project.

## Development

```bash
pip install -e ".[dev]"
pytest
```

To add a source, derive from `Source` in `src/biomed_data_scout/sources/` and add it to the list in `sources/__init__.py`. To add a report language, add a table in `src/biomed_data_scout/i18n.py`.

## License

MIT. The datasets it finds have their own licenses; check them before use.
