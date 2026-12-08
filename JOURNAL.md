# CryptoTrace: Project Journal

A short diary of what I built, what went wrong, and what I learned.

| Date | What I did | Done |
|---|---|---|
| 6 Nov | Set up the GitHub repo and a safety file (`.gitignore`) | ✅ |
| 7 Nov | Connected Databricks to GitHub | ✅ |
| 17 Nov | Uploaded the raw data | ✅ |
| 18 Nov | Built the Bronze layer (raw data) | ✅ |
| 19 Nov | Cleaned the data (Silver layer) | ✅ |
| 20 Nov | Built summaries (Gold layer) and simple SQL rules | ✅ |
| 23 Nov | Trained a Random Forest model | ✅ |
| 29 Nov | Made the Power BI dashboard | ✅ |
| 5 Dec | Made a desktop app | ✅ |
| 7–8 Dec | Tidied the README, screenshots and data safety | ✅ |

---

## 6 Nov: Setup
- **What I did:** Made the repo, folders and a secret-scanning check.
- **What went wrong:** I cloned the repo into itself by mistake. My Git name wasn't set, and `.gitignore` was empty.
- **Fix:** Deleted the extra copies, set my name and email, and filled in `.gitignore` so data and secrets stay off GitHub.
- **Lesson:** An empty `.gitignore` can leak private files.

## 7 Nov: Databricks link
- **What I did:** Linked Databricks to the repo and tested it with a small notebook.
- **Lesson:** The Elliptic data can't be shared, so the CSV files stay off GitHub.

## 17 Nov: Uploading the data
- **What I did:** Created the `bronze`, `silver` and `gold` schemas and uploaded the three CSV files.
- **What went wrong:** The features file was 657 MB, much bigger than I expected.
- **Fix:** I checked the maths. About 204,000 rows with 167 columns makes a file that size.
- **Lesson:** Check real file sizes before guessing.

## 18 Nov: Bronze layer
- **What I did:** Loaded the three files into tables and named the 167 feature columns. I also wrote ADR-001, which explains why I chose Databricks and the Bronze → Silver → Gold design.
- **What went wrong:** A few errors: a cell with only a file name, a table that wasn't saved yet, a Git change that blocked `git pull`, and a terminal that wouldn't start.
- **Fix:** Fixed the code, ran the save cell first, discarded the local change, and restarted the compute.
- **Result:** 203,769 transactions and 234,355 links, which matches the dataset description. No data files were uploaded to GitHub.

## 19 Nov: Cleaning the data (Silver layer)
- **What I did:** Checked the data, fixed the column types, and joined the labels.
- **Checks passed:** No duplicate IDs, no missing values, all 49 time steps present, and no rows lost in the join.
- **What went wrong:** I saved a notebook without the `.ipynb` ending, so GitHub couldn't open it.
- **Fix:** Deleted the wrong file and saved it again correctly.
- **Lesson:** Check file names before committing.

## 20 Nov: Summaries (Gold layer) and SQL rules
- **What I did:** Made summary tables: 4,545 illicit, 42,019 licit and 157,205 unknown transactions. I also wrote three SQL rules that give each transaction a risk score from 0 to 100:
  - Sends to 10 or more wallets: 30 points
  - Receives from 10 or more wallets: 30 points
  - Linked to a known illicit transaction: 40 points
- **What went wrong:** A notebook name had two dots in it, so I renamed it.
- **Lesson:** The rules are easy to explain, but they only caught about 15% of illicit transactions on the test data. I needed a better method.

## 23 Nov: Random Forest model
- **What I did:** Trained a Random Forest (100 trees) on the earlier time steps and tested it on the later ones, so the test was fair.
- **Result:** Precision 0.99 and recall 0.69. It caught 746 illicit transactions, missed 337, and raised only 7 false alarms.
- **What I found:** Recall was 81% in the first test period but only 2% later, after a dark market closed. The model struggles when behaviour changes.
- **Lesson:** Splitting by time gives an honest result. A random split would hide this drop.

## 29 Nov: Power BI dashboard
- **What I did:** Built three pages: Overview, Suspicious Transactions and Model Results.

## 5 Dec: Desktop app
- **What I did:** Built a simple offline app with four pages: Dashboard, Transactions, Search and About.
- **What went wrong:** On my Mac, the app opened as a blank window when I used the built-in Python.
- **Fix:** I run it with the Python 3.13 from python.org instead.

## 7–8 Dec: Tidy-up
- **What I did:** Rewrote the README in plain English with my own screenshots. Fixed the Power BI time order and two broken badges.
- **Data safety:** Removed the file with every transaction ID and label from GitHub. It stays on my laptop for the app. I also hid my email in a screenshot.
- **Lesson:** Check everything before it goes public: data, emails and file names.

---

### AI use
I used an AI assistant to help me understand concepts and to shape the wording and layout of the README and this journal. The pipeline, results, screenshots and diagram are my own work.

### Next
- Finish the GitHub About box and pin the repo.