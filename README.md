<div align="center">

# 🔍 CryptoTrace

### Finding money laundering in Bitcoin with a data pipeline and machine learning

[![CI](https://github.com/shahik3/cryptotrace/actions/workflows/ci.yml/badge.svg)](https://github.com/shahik3/cryptotrace/actions/workflows/ci.yml)
![Databricks](https://img.shields.io/badge/Databricks-Free%20Edition-FF3621)
![Python](https://img.shields.io/badge/Python-PySpark%20%7C%20scikit--learn-3776AB
![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-F2C811?logo=powerbi&logoColor=black)
)
![Tkinter](https://img.shields.io/badge/Tkinter-Desktop%20App-2E6DA4)
![License: MIT](https://img.shields.io/badge/License-MIT-green)

<img src="docs/images/app-dashboard.png" alt="CryptoTrace desktop app dashboard" width="90%">

</div>

## ⚡ In 30 seconds

Criminals use Bitcoin to hide where their money comes from. CryptoTrace takes **203,769 real Bitcoin transactions**, cleans them, and flags the ones that look like money laundering. A compliance analyst can then check the alerts on a dashboard.

| 📥 203,769 | ✅ 6 out of 6 | 🎯 99% | 🔍 69% |
|:---:|:---:|:---:|:---:|
| transactions processed | data checks passed | of the model's alerts were right | of criminal transactions found |

## 🗺️ How it works

<img src="docs/images/architecture.png" alt="How CryptoTrace works: raw data to Bronze, Silver and Gold, then rules, model and dashboards" width="100%">

All the data work runs in **Databricks**, a cloud data platform. Each layer is saved as a table, so any step can be re-run and checked. [Why I chose this design →](docs/decisions/ADR-001-databricks-medallion.md)

<table>
<tr>
<td width="50%"><img src="docs/images/databricks-catalog.png" alt="Bronze, Silver and Gold tables in Databricks Unity Catalog"></td>
<td width="50%"><img src="docs/images/databricks-lineage.png" alt="Databricks lineage graph"></td>
</tr>
<tr>
<td align="center"><b>🗂️ Bronze, Silver and Gold tables</b><br/>in Databricks Unity Catalog</td>
<td align="center"><b>🔗 Lineage</b><br/>how each table is built from the one before</td>
</tr>
</table>

<details>
<summary>📖 <b>New to these words? Click here</b></summary>

| Word | In plain English |
|---|---|
| Pipeline | A set of steps that moves data from raw to ready, in order |
| Bronze → Silver → Gold | Raw copy → cleaned copy → final tables ready for reports |
| Illicit / licit | Criminal / normal transaction |
| SQL rule | A simple "if this, then flag it" check, e.g. *sends money to 10 or more addresses* |
| Random Forest | A machine learning model: 100 decision trees that vote |
| Precision | Of the alerts raised, how many were really criminal |
| Recall | Of all criminal transactions, how many were caught |

</details>

## 📊 What's in the data

<img src="docs/images/powerbi-overview.png" alt="Power BI overview page showing the labels in the data" width="100%">

Most transactions have **no label at all**, and only about **1 in 10 labelled ones is criminal**. That makes criminal transactions hard to find.

## 🏆 Results

The model learns from **time steps 1–34**, then is tested on **steps 35–49**, which it has never seen. It's like studying past papers, then sitting a new exam.

| | 🎯 Alerts that were right | 🔍 Criminal transactions found |
|---|---|---|
| 🚩 **SQL rules** | 🟥🟥⬜⬜⬜⬜⬜⬜⬜⬜ 17% | 🟥🟥⬜⬜⬜⬜⬜⬜⬜⬜ 15% |
| 🌲 **Random Forest** | 🟩🟩🟩🟩🟩🟩🟩🟩🟩🟩 99% | 🟩🟩🟩🟩🟩🟩🟩⬜⬜⬜ 69% |

👉 The model caught **746 of 1,083** criminal transactions with only **7 false alarms**. The simple rules missed most of them.

### ⚠️ Where it struggles

At time step 43, a large dark market closed and the patterns changed (Weber et al., 2019). The model, trained on older data, stopped finding them:

| Time steps | 🔍 Criminal transactions found |
|---|---|
| 35–42 (before) | 🟩🟩🟩🟩🟩🟩🟩🟩⬜⬜ 81% |
| 43–49 (after) | ⬜⬜⬜⬜⬜⬜⬜⬜⬜⬜ 2% |

**Lesson:** a real bank would need to retrain a model like this regularly.

## 📸 Screenshots

<table>
<tr>
<td width="50%"><img src="docs/images/app-search.png" alt="Desktop app search page"></td>
<td width="50%"><img src="docs/images/powerbi-model-results.png" alt="Power BI model results page"></td>
</tr>
<tr>
<td align="center"><b>🖥️ Desktop app</b><br/>Look up any transaction and get next steps</td>
<td align="center"><b>📊 Power BI</b><br/>Model scores and caught vs missed</td>
</tr>
</table>

## 🧰 Tools used

| Area | Tools |
|---|---|
| ☁️ Platform | Databricks Free Edition, Unity Catalog, Delta Lake |
| 🛠️ Data work | PySpark, SQL |
| 🤖 Machine learning | scikit-learn (Random Forest) |
| 📊 Dashboards | Power BI, Python Tkinter app |
| 🔒 Safety | Git, GitHub Actions, Gitleaks secret scan |

<details>
<summary>✅ <b>Data quality checks (all 6 passed)</b></summary>

| Check | Layer | What it checks | Result |
|---|---|---|---|
| DQ1 | 🥉 Bronze | Row counts of the three files | 203,769 transactions, 234,355 links |
| DQ2 | 🥈 Silver | No duplicate transaction IDs | 0 duplicates |
| DQ3 | 🥈 Silver | No missing IDs, time steps or features | 0 missing |
| DQ4 | 🥈 Silver | Time step 1–49; label is illicit, licit or unknown | 100% valid |
| DQ5 | 🥈 Silver | No rows lost when tables are joined | 203,769 rows |
| DQ6 | 🥇 Gold | Risk score 0–100; every test row scored | 16,670 rows |

</details>

<details>
<summary>📁 <b>What's in this repo</b></summary>

```text
cryptotrace/
├── pipeline/                     Databricks notebooks, run in order
│   ├── 01_bronze_ingest.ipynb    load the three raw files
│   ├── 02_bronze_profile.ipynb   profile the raw data
│   ├── 03_silver_clean.ipynb     clean, join labels, quality checks
│   ├── 04_gold_summary.ipynb     summary tables for Power BI
│   ├── 05_rules_flags.ipynb      SQL rules and risk score
│   └── 06_model.ipynb            Random Forest with a time-based split
├── dashboards/cryptotrace_app/   Tkinter desktop app (app.py)
├── docs/
│   ├── decisions/                why I made each design choice
│   └── images/                   screenshots used in this README
├── .github/workflows/ci.yml      secret scan on every push
└── JOURNAL.md                    dated log of progress and problems
```

</details>

<details>
<summary>▶️ <b>How to run it</b></summary>

**Pipeline (Databricks Free Edition)**

1. Download the Elliptic dataset from [Kaggle](https://www.kaggle.com/datasets/ellipticco/elliptic-data-set).
2. In Databricks, create the schemas `bronze`, `silver` and `gold`, and a volume `workspace.bronze.raw`. Upload the three CSV files to the volume.
3. Add this repo as a Git folder and run the notebooks in `pipeline/` from 01 to 06.

**Desktop app**

1. Export `gold.model_metrics`, `gold.model_confusion` and `gold.model_predictions` as CSV files into `dashboards/cryptotrace_app/data/`.
2. Run:

```bash
pip install pandas
cd dashboards/cryptotrace_app
python3 app.py
```

</details>

<details>
<summary>🔒 <b>How the data is kept safe</b></summary>

- No transaction-level data is stored in this repo. `.gitignore` blocks data files, Databricks settings and `.pbix` files.
- A Gitleaks scan runs on every push to catch leaked passwords or keys.
- The app is read-only and stores no tokens or passwords.

</details>

## 🧠 What I learned

- **Test on the future, not the past.** Splitting by time showed the drop after step 43. A random split would have hidden it.
- **Simple rules are easy to explain, but they miss a lot.** The model did far better, but it still needs watching.
- **Small checks at every step save time.** Bugs were easy to find. See my [project journal](JOURNAL.md).

## 👋 About me

**Krishana** · BSc Computer Science, Coventry University London<br>
Looking for **data analyst** and **data engineer** roles in London.

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-0A66C2?logo=linkedin&logoColor=white)](https://www.linkedin.com/in/krishana-bikram-shahi-38535231b)

---

<sub>📚 Data: [Elliptic Data Set](https://www.kaggle.com/datasets/ellipticco/elliptic-data-set) (Weber et al., 2019) · [Paper](https://arxiv.org/abs/1908.02591) · [MIT License](LICENSE)</sub>