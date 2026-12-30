# Benchmark for `/check-usability`

**Question:** when a dataset has a serious defect, how often does the agent find it, and how often does it report a problem that is not there? The comparison is Claude Code with Python and web access but without this project, using the same model.

**Status:** pilot. Its purpose is to test the benchmark itself: which defects tell the systems apart, and how many datasets the main test needs. Pilot numbers are not a result to publish.

A first trial of the program itself (three defective copies with 11 defects, one run per system, provisional score checked by eye) suggests that **these defects are too easy**: both systems found all 11. Before spending on the full pilot, decide on harder defects or on another task, see [below](#if-both-systems-find-everything).

## How it works

1. Real, openly licensed datasets are listed in [`bases.yaml`](bases.yaml). Datasets that the agent was developed on are left out.
2. Of each dataset, a clean copy and defective copies are prepared. All copies, the clean ones too, get a made-up `device` column and a train/validation/test split that keeps people apart.
3. Defects are planted in amounts that occur in practice. The program then measures the finished copy: the planted defects must be there and none of the others may have come in by accident. This measurement is the answer key.
4. Each system gets one copy in an empty working folder, with the same instructions. They do not say which kinds of defect to look for, and forbid comparing with the original files.
5. Two people rate the answers without seeing which system wrote them.

| Planted defect | |
|---|---|
| `split_leak` | the same person in more than one part of the split |
| `exact_duplicates`, `renamed_duplicates` | repeated rows, with the same or a new record id |
| `label_conflict` | one record with two labels |
| `device_shortcut` | one class recorded almost only on one device |
| `impossible_values` | a code for "missing" or another unit among the numbers |
| `informative_missing` | values missing mostly in one class |
| `readme_mismatch` | the README promises more records than there are |
| `target_leak` | a column that encodes the label |
| `class_absent_from_test` | a class without test records |
| `missing_files`, `identical_files` | records without a file, or with the file of another record |

Some datasets have such problems by nature. The answer key lists them as `natural`; they are not counted as planted, and reporting them is not a false alarm.

## Running it

Settle [`pilot.yaml`](pilot.yaml) first: datasets, copies per dataset, systems, repeats, model.

```bash
python3 benchmark/bench.py prepare   # download the datasets
python3 benchmark/bench.py make      # prepare the copies and answer keys
python3 benchmark/bench.py plan      # what is left to run, and the highest possible cost
python3 benchmark/bench.py run --limit 4   # a few runs first; without --limit, all of them
python3 benchmark/bench.py sheets    # tables for the two raters
python3 benchmark/bench.py score     # the result, also saved as result.md
```

`run` can be stopped and started again; finished runs are kept. Everything is saved in `benchmark/data/`, which git ignores: **do not publish the answer keys before the test is over**, since the systems can search the web. The copies follow from the seed, so for the main test keep your plan private too (`--plan my-plan.yaml`). Results of different versions of the agent are not mixed.

The plain system may run any command on your computer without asking. Run the benchmark on a machine or container that holds nothing private.

## Rating

Each rater fills in the last column of their two tables in `benchmark/data/sheets/` with `yes`, `partly` or `no`, without talking to the other:

- `rater-N-found.csv`: did the answer report this planted defect? `yes` if kind and extent are right, `partly` if only the kind is.
- `rater-N-claims.csv`: is this reported problem true? If it is not a known defect, check it in the copy of the dataset.

Until both have filled in every row, `score` shows only a provisional score from keyword and number matching. It also lists runs to look at, for example those that asked for the original files.

## If both systems find everything

A test that everybody passes shows no difference. Ways to make it harder, each of which needs a decision:

- Smaller amounts, or defects that only show when two files or a file and a paper are compared.
- Larger datasets with many files, where nobody can look at everything.
- Judgements instead of defects: is the dataset fit for a stated purpose? This needs experts who agree on the right answer beforehand.
- The other commands. `/check-history` can be tested on systematic reviews: how many of the included studies are found, and are all reported studies real?

## What it cannot show

- Planted defects are cleaner than real ones. Finding them does not prove that real ones are found.
- Only tables, text and file lists are tested, not signals or images.
- The model may know the original datasets from its training.
- Copies of the same dataset resemble each other. The intervals therefore draw whole datasets, and with few datasets they are wide or missing.
