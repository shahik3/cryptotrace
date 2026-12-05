"""
CryptoTrace - Bitcoin AML Results
A read-only desktop app for the Random Forest built in the Databricks pipeline.
It reads 3 CSV files exported from the Gold tables and lets a compliance analyst:
  - see how well the model did on the test time steps (35-49)
  - look up ANY transaction, including unknown ones, and see what the model says
  - get simple next steps when a transaction is, or looks, illicit

Run with:  python3 app.py
"""

import random
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import ttk, messagebox, filedialog

try:
    import pandas as pd
except ImportError:
    raise SystemExit("pandas is not installed. Run:  python3 -m pip install pandas")


# ---------------------------------------------------------------
# SETTINGS - change these if your CSV files use other names
# ---------------------------------------------------------------
DATA_FOLDER = Path(__file__).parent / "data"   # data/ next to app.py

METRICS_FILE = "model_metrics.csv"          # 1 row: accuracy, precision, recall, f1 (test set)
CONFUSION_FILE = "model_confusion.csv"      # 4 rows: real label, predicted label, count (test set)
PREDICTIONS_FILE = "model_predictions.csv"  # one row per transaction, labelled AND unknown

# Column names inside model_predictions.csv
COL_TXID = "txId"
COL_STEP = "time_step"
COL_LABEL = "label"              # illicit / licit / unknown (or 1 / 0 / blank)
COL_PREDICTION = "prediction"    # what the Random Forest said: 1 = illicit, 0 = licit
COL_PROBABILITY = "probability"  # optional: how sure the model is that it is illicit (0 to 1)

MAX_ROWS = 500        # rows drawn in the table (filters and export still use all rows)
FIRST_TEST_STEP = 35  # steps 1-34 trained the model; steps 35-49 tested it

# The Databricks pipeline, shown as a picture on the About page
PIPELINE_STEPS = [
    ("Bronze", "#A9713A", "Raw Elliptic CSVs, as loaded"),
    ("Silver", "#7D8A99", "Cleaned, checked and labelled"),
    ("Gold", "#B8961E", "Rule flags (R1–R3), model results, summaries"),
    ("Model", "#1F3A5F", "Train 1–34, test 35–49, score unknowns"),
    ("Outputs", "#118DFF", "Power BI and this app (CSV exports)"),
]

# Short project notes for the About page ({recall} is filled in from the data)
ABOUT_SECTIONS = [
    ("Project", "A secure, quality-assured pipeline that detects money-laundering patterns "
                "in Bitcoin transactions and scores unknown ones for review."),
    ("Data", "Elliptic Data Set (secondary data from Kaggle): 203,769 transactions; 46,564 "
             "labelled (about 2% illicit), the rest unknown. One step is about two weeks."),
    ("Limits", "Test recall is {recall:.2f}, so some illicit transactions are missed. Models "
               "struggle after a dark market closed at step 43 (Weber et al., 2019). R3 and "
               "aggregated features risk leakage."),
    ("Security", "Read-only and offline: no Databricks token is stored."),
]

# Colours (same idea as the Power BI report)
NAVY = "#1F3A5F"
NAVY_LIGHT = "#2E5283"
BLUE = "#118DFF"
RED = "#D64550"
GREEN = "#1A9E48"
AMBER = "#C98200"
ORANGE = "#E0662B"
SLATE = "#6E7C8C"
LIGHT_RED = "#FBE3E4"
LIGHT_GREEN = "#E2F5E8"
LIGHT_GREY = "#ECEFF3"
BG = "#F3F5F9"
BORDER = "#DCE2EA"
GREY = "#6B7785"
TEXT = "#1E2B3A"

# Text: one font for the whole app. A Mac draws text smaller, so add 2 points there.
IS_MAC = sys.platform == "darwin"
FONT = "Helvetica Neue" if IS_MAC else "Segoe UI"
FONT_BOOST = 2 if IS_MAC else 0
SHORTCUT = "⌘F" if IS_MAC else "Ctrl+F"


def font(size, weight="normal"):
    """All text in the app goes through here, so sizes stay consistent."""
    return (FONT, size + FONT_BOOST, weight)


TABLE_COLUMNS = ["txId", "Time step", "Real label", "Predicted", "Illicit score", "Result"]

# Labelled transactions: we know the truth, so the model can be right or wrong
LABELLED_RESULTS = ["Caught", "Missed", "False alarm", "Correct"]
# Unknown transactions: nobody knows the truth, so we only have the model's view
UNKNOWN_RESULTS = ["Suspicious", "Normal"]
RESULTS = LABELLED_RESULTS + UNKNOWN_RESULTS

RESULT_COLOURS = {"Caught": GREEN, "Missed": RED, "False alarm": AMBER, "Correct": GREEN,
                  "Suspicious": ORANGE, "Normal": SLATE}
RISK_COLOURS = {"HIGH RISK": RED, "NEEDS REVIEW": ORANGE, "LOW RISK": GREEN}
RESULT_CELL = {"Caught": ("illicit", "illicit"), "Missed": ("illicit", "licit"),
               "False alarm": ("licit", "illicit"), "Correct": ("licit", "licit")}

# The chart has two views: labelled results, and unknown transactions the model flags
CHART_VIEWS = {
    "Labelled": [("Caught", GREEN), ("Missed", RED), ("False alarm", AMBER)],
    "Unknown": [("Suspicious", ORANGE)],
}

# Score cards: title, what a click opens on the Transactions page, strip colour
CARD_LINKS = {
    "accuracy": ("Accuracy", set(LABELLED_RESULTS), BLUE),      # every labelled one
    "precision": ("Precision", {"Caught", "False alarm"}, BLUE),  # everything flagged
    "recall": ("Recall", {"Caught", "Missed"}, BLUE),             # every really illicit one
    "f1": ("F1", {"Missed", "False alarm"}, BLUE),                # the mistakes
    "unknown": ("Unknown", {"Suspicious"}, ORANGE),               # unknown ones flagged
}

# Plain-English meaning and next steps for each outcome (UK rules, no jargon)
OUTCOMES = {
    "Caught": {
        "risk": "HIGH RISK",
        "headline": "Illicit, and the model flagged it",
        "meaning": "The model did its job: this alert would reach an analyst.",
        "actions": [
            "Report it today to your firm's money-laundering officer (MLRO).",
            "Save the evidence: this transaction, linked wallets and nearby transactions.",
            "The officer decides whether to report it to the National Crime Agency.",
            "Do not warn the customer. Tipping them off is a crime.",
        ],
        "formal": True,
    },
    "Missed": {
        "risk": "HIGH RISK",
        "headline": "Illicit, but the model did not flag it",
        "meaning": "The model missed it, so no analyst would have seen it.",
        "actions": [
            "Report it today to your firm's money-laundering officer (MLRO).",
            "Save the evidence: this transaction, linked wallets and nearby transactions.",
            "The officer decides whether to report it to the National Crime Agency.",
            "Do not warn the customer, and tell the data team the model missed it.",
        ],
        "formal": True,
    },
    "False alarm": {
        "risk": "LOW RISK",
        "headline": "Licit, but the model flagged it",
        "meaning": "Extra work for an analyst, but not a crime.",
        "actions": [
            "Check the transaction and confirm it has a normal reason.",
            "Close the alert and write down why.",
            "No report is needed unless something new looks suspicious.",
            "Tell the data team, so the model raises fewer false alarms.",
        ],
        "formal": False,
    },
    "Correct": {
        "risk": "LOW RISK",
        "headline": "Licit, and the model left it alone",
        "meaning": "Normal activity, correctly left alone.",
        "actions": [
            "No action needed.",
            "Keep normal monitoring of the customer.",
        ],
        "formal": False,
    },
    "Suspicious": {
        "risk": "NEEDS REVIEW",
        "headline": "Unknown, but the model thinks it is illicit",
        "meaning": "Nobody knows the truth yet, so treat this alert as a lead, not proof.",
        "actions": [
            "Review it: look at the wallets and transactions linked to it.",
            "Check for warning signs, such as links to known illicit transactions.",
            "If it still looks suspicious, report it to your firm's money-laundering "
            "officer (MLRO).",
            "Do not warn the customer. Tipping them off is a crime.",
        ],
        "formal": True,
    },
    "Normal": {
        "risk": "LOW RISK",
        "headline": "Unknown, and the model thinks it is licit",
        "meaning": "Nobody knows the truth, but the model sees nothing suspicious.",
        "actions": [
            "No action needed.",
            "Keep normal monitoring of the customer.",
        ],
        "formal": False,
    },
}

# What the Elliptic label, the model's answer and the data set mean, in plain words
LABEL_TEXT = {
    "illicit": "Made by a criminal group, e.g. a scam, ransomware or a Ponzi scheme.",
    "licit": "Made by a legitimate business, e.g. an exchange or wallet provider.",
    "unknown": "Elliptic could not link it to a known business or criminal group.",
}
MODEL_TEXT = {
    "illicit": "Looks suspicious, so it raises an alert.",
    "licit": "Looks normal, so no alert is raised.",
}
DATA_SET_TEXT = {
    "train": "training data (the model learned from it)",
    "test": "test data (the model never saw it)",
    "unknown": "unlabelled (nobody knows the truth)",
}
FORMAL_TERMS = ("Formal terms: Suspicious Activity Report (SAR) to the NCA; tipping off "
                "is an offence (Proceeds of Crime Act 2002, s.333A).")
GUIDANCE_NOTE = ("Guidance only, based on UK rules. Always follow your firm's AML policy "
                 "and the MLRO's decision.")
GUIDANCE_SHORT = "Simple steps · follow your firm's policy"


class DataError(Exception):
    """Raised when a CSV file is missing or not in the expected shape."""


# ---------------------------------------------------------------
# Data helpers (no tkinter here, easy to test)
# ---------------------------------------------------------------
def to_label(value):
    """Turn 1 / 0 / 2 / 'illicit' / 'licit' / blank into 'illicit', 'licit' or 'unknown'."""
    text = str(value).strip().lower()
    if text in ("1", "1.0", "illicit", "true"):
        return "illicit"
    if text in ("0", "0.0", "2", "2.0", "licit", "false"):  # Elliptic uses 2 for licit
        return "licit"
    return "unknown"


def get_result(real, predicted):
    """Sort one transaction into one of the six results."""
    if real == "unknown":
        return "Suspicious" if predicted == "illicit" else "Normal"
    if real == "illicit" and predicted == "illicit":
        return "Caught"
    if real == "illicit":
        return "Missed"
    if predicted == "illicit":
        return "False alarm"
    return "Correct"


def data_set_of(real, step):
    """Was this transaction used to train the model, to test it, or is it unknown?"""
    if real == "unknown":
        return "unknown"
    return "train" if step < FIRST_TEST_STEP else "test"


def summarise(rows):
    """Count the six results in some rows and work out the four scores (labelled rows only)."""
    found = rows["Result"].value_counts()
    counts = {name: int(found.get(name, 0)) for name in RESULTS}
    tp, fn = counts["Caught"], counts["Missed"]
    fp, tn = counts["False alarm"], counts["Correct"]
    labelled = tp + fn + fp + tn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "counts": counts,
        "labelled": labelled,
        "unknown": counts["Suspicious"] + counts["Normal"],
        "accuracy": (tp + tn) / labelled if labelled else 0.0,
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
    }


def results_by_step(rows):
    """Count every result for every time step."""
    table = rows.groupby(["Time step", "Result"]).size().unstack(fill_value=0)
    for name in RESULTS:
        if name not in table.columns:
            table[name] = 0
    return table


def read_metrics(df):
    """Turn the 1-row metrics table into a dict, e.g. {'accuracy': 0.98, ...}."""
    if df.empty:
        raise DataError(f"{METRICS_FILE} has no rows")
    df.columns = [str(c).strip().lower() for c in df.columns]
    metrics = {}
    for key in ("accuracy", "precision", "recall", "f1"):
        matches = [c for c in df.columns if key in c]
        if not matches:
            raise DataError(f"{METRICS_FILE} has no '{key}' column")
        value = pd.to_numeric(df[matches[0]].iloc[0], errors="coerce")
        if pd.isna(value):
            raise DataError(f"{METRICS_FILE} has an empty value for '{key}'")
        metrics[key] = float(value)
    return metrics


def read_confusion(df):
    """Turn the 4-row table into {('licit', 'licit'): 15580, ...}.
    The first 3 columns must be: real label, predicted label, count."""
    if len(df.columns) < 3:
        raise DataError(f"{CONFUSION_FILE} needs 3 columns: real label, predicted label, count")
    df = df.iloc[:, :3].copy()
    df.columns = ["real", "predicted", "count"]
    df["count"] = pd.to_numeric(df["count"], errors="coerce").fillna(0).astype(int)
    confusion = {}
    for real, predicted, count in df.itertuples(index=False):
        key = (to_label(real), to_label(predicted))
        confusion[key] = confusion.get(key, 0) + count
    return confusion


def clean_predictions(df):
    """Keep the columns we need, give them friendly names and add Result and Data set.
    Returns the clean table and how many rows were skipped."""
    needed = [COL_TXID, COL_STEP, COL_LABEL, COL_PREDICTION]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise DataError(
            f"{PREDICTIONS_FILE} is missing: {', '.join(missing)}\n"
            f"Columns found: {', '.join(map(str, df.columns))}\n"
            "Fix the COL_ names at the top of app.py."
        )
    has_score = COL_PROBABILITY in df.columns
    df = df[needed + ([COL_PROBABILITY] if has_score else [])].copy()
    df.columns = ["txId", "Time step", "Real label", "Predicted"] + (
        ["Illicit score"] if has_score else [])
    if not has_score:
        df["Illicit score"] = float("nan")  # the app still works without scores

    df["txId"] = pd.to_numeric(df["txId"], errors="coerce")
    df["Time step"] = pd.to_numeric(df["Time step"], errors="coerce")
    df["Illicit score"] = pd.to_numeric(df["Illicit score"], errors="coerce")
    df["Real label"] = df["Real label"].fillna("unknown").apply(to_label)
    df["Predicted"] = df["Predicted"].apply(to_label)

    before = len(df)
    # a row needs an ID, a time step and a clear model answer, otherwise skip it
    df = df.dropna(subset=["txId", "Time step"])
    df = df[df["Predicted"] != "unknown"]
    if df.empty:
        raise DataError(f"{PREDICTIONS_FILE} has no usable rows")
    df["txId"] = df["txId"].astype("int64")
    df["Time step"] = df["Time step"].astype(int)
    df["Result"] = [get_result(r, p) for r, p in zip(df["Real label"], df["Predicted"])]
    df["Data set"] = [data_set_of(r, s) for r, s in zip(df["Real label"], df["Time step"])]
    return df.reset_index(drop=True), before - len(df)


def load_real_data():
    """Read the 3 CSV files. Raises DataError with a clear message if anything is wrong."""
    for name in (METRICS_FILE, CONFUSION_FILE, PREDICTIONS_FILE):
        if not (DATA_FOLDER / name).exists():
            raise DataError(f"{name} not found in the data folder")
    try:
        metrics = read_metrics(pd.read_csv(DATA_FOLDER / METRICS_FILE))
        confusion = read_confusion(pd.read_csv(DATA_FOLDER / CONFUSION_FILE))
        predictions, dropped = clean_predictions(pd.read_csv(DATA_FOLDER / PREDICTIONS_FILE))
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as error:
        raise DataError(f"A CSV file could not be read: {error}")
    return metrics, confusion, predictions, dropped


def make_demo_data(rows=120):
    """Make fake transactions (labelled and unknown) so the screens can be tested
    without the real CSVs."""
    rng = random.Random(42)
    records = []
    for _ in range(rows):
        roll = rng.random()
        real = "unknown" if roll < 0.4 else ("illicit" if roll < 0.55 else "licit")
        chance = {"illicit": 0.7, "licit": 0.03, "unknown": 0.08}[real]
        predicted = "illicit" if rng.random() < chance else "licit"
        score = rng.uniform(0.5, 1) if predicted == "illicit" else rng.uniform(0, 0.5)
        step = rng.randint(1, 49)
        records.append({
            "txId": rng.randint(1_000_000, 300_000_000),
            "Time step": step,
            "Real label": real,
            "Predicted": predicted,
            "Illicit score": round(score, 2),
            "Result": get_result(real, predicted),
            "Data set": data_set_of(real, step),
        })
    return pd.DataFrame(records)


def all_parts(widget):
    """A widget plus everything inside it (used to make whole cards clickable)."""
    parts = [widget]
    for child in widget.winfo_children():
        parts += all_parts(child)
    return parts


# ---------------------------------------------------------------
# The app window
# ---------------------------------------------------------------
class CryptoExplorerApp:
    PAGES = ["Dashboard", "Transactions", "Search", "About"]

    def __init__(self, root):
        self.root = root
        root.title("CryptoTrace – Bitcoin AML Results")
        # Open big, but never bigger than the screen
        width = min(1280, root.winfo_screenwidth() - 60)
        height = min(860, root.winfo_screenheight() - 90)
        root.geometry(f"{width}x{height}")
        root.minsize(1000 + FONT_BOOST * 40, 720 + FONT_BOOST * 40)
        root.configure(bg=BG)
        root.columnconfigure(1, weight=1)  # the page area grows sideways
        root.rowconfigure(1, weight=1)     # ...and downwards

        self.load_data()
        self.filtered = self.predictions   # rows currently in the Transactions table
        self.result_filter = set()         # empty set = every result
        self.sort_column = None
        self.sort_ascending = True
        self.current_page = "Dashboard"
        self.current_tx = None             # the transaction open on the Search page
        self.chart_view = "Labelled"
        self.slot = 0                      # width of one bar slot in the chart

        self.setup_style()
        self.build_sidebar()
        self.build_banner()
        self.build_footer()
        self.build_pages()
        self.refresh_dashboard()
        self.apply_filters()
        self.show_page("Dashboard")

        # Keyboard shortcut to jump to Search
        root.bind("<Command-f>" if IS_MAC else "<Control-f>", lambda e: self.focus_search())

        if self.error_message:
            # Show the pop-up after the window has appeared
            root.after(300, lambda: messagebox.showerror("Data problem", self.error_message))

    # ===========================================================
    # Data
    # ===========================================================
    def load_data(self):
        """Load the real CSVs, or fall back to demo data if something is wrong."""
        self.error_message = ""
        self.demo = False
        try:
            self.file_metrics, self.file_confusion, self.predictions, self.dropped = \
                load_real_data()
        except DataError as error:
            self.error_message = str(error)
            self.demo = True
            self.predictions, self.dropped = make_demo_data(), 0
            self.file_metrics = self.file_confusion = None
        self.steps = sorted(int(s) for s in self.predictions["Time step"].unique())
        test_steps = [s for s in self.steps if s >= FIRST_TEST_STEP]
        self.test_start = test_steps[0] if test_steps else self.steps[0]
        # Honest scores come from the labelled TEST rows only
        self.overall = summarise(self.predictions[self.predictions["Data set"] == "test"])

    def data_checks(self):
        """Quality checks shown on the About page. Returns (passed, message) pairs."""
        p = self.predictions
        everything = summarise(p)
        checks = []
        if self.demo:
            checks.append((False, "Demo data is shown: the real CSV files could not be loaded"))
        else:
            checks.append((True, "3 CSV files read"))
        checks.append((True, f"{len(p):,} rows, steps {self.steps[0]}–{self.steps[-1]}"))
        checks.append((everything["unknown"] > 0,
                       f"{everything['unknown']:,} unknown rows scored" if everything["unknown"]
                       else "No unknown rows yet: export gold.all_predictions"))
        dupes = int(p["txId"].duplicated().sum())
        checks.append((dupes == 0, "No duplicate txIds" if dupes == 0
                       else f"{dupes:,} duplicate txIds found"))
        checks.append((self.dropped == 0, "No missing values" if self.dropped == 0
                       else f"{self.dropped:,} rows with missing values skipped"))
        if not self.demo and self.overall["labelled"]:
            o = self.overall
            same = all(abs(o[k] - self.file_metrics[k]) < 0.005
                       for k in ("accuracy", "precision", "recall", "f1"))
            checks.append((same, "Scores match metrics file" if same
                           else "Scores differ from metrics file"))
            same = all(self.file_confusion.get(RESULT_CELL[r], 0) == o["counts"][r]
                       for r in LABELLED_RESULTS)
            checks.append((same, "Counts match confusion file" if same
                           else "Counts differ from confusion file"))
        return checks

    # ===========================================================
    # Window frame: style, sidebar, banner, footer, pages
    # ===========================================================
    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", font=font(11))
        style.configure("TButton", padding=(12, 6))
        style.configure("Small.TButton", padding=(6, 4))
        style.configure("Accent.TButton", background=BLUE, foreground="white", bordercolor=BLUE)
        style.map("Accent.TButton", background=[("pressed", "#0A5CB3"), ("active", "#0A6FD6")])
        style.configure("Card.TCheckbutton", background="white")
        style.map("Card.TCheckbutton", background=[("active", "white")])
        style.configure("TCombobox", padding=4)
        style.map("TCombobox", fieldbackground=[("readonly", "white")],
                  selectbackground=[("readonly", "white")],
                  selectforeground=[("readonly", TEXT)])
        self.root.option_add("*TCombobox*Listbox.font", font(11))
        style.configure("Treeview", rowheight=28 + FONT_BOOST * 3, font=font(11),
                        background="white", fieldbackground="white", bordercolor=BORDER)
        style.map("Treeview", background=[("selected", "#CFE3FF")],
                  foreground=[("selected", TEXT)])
        style.configure("Treeview.Heading", background=NAVY, foreground="white",
                        font=font(11, "bold"), padding=6)
        style.map("Treeview.Heading", background=[("active", NAVY_LIGHT)])

    def build_sidebar(self):
        bar = tk.Frame(self.root, bg=NAVY, width=240 + FONT_BOOST * 12)
        bar.grid(row=0, column=0, rowspan=3, sticky="ns")
        bar.pack_propagate(False)  # keep the sidebar a fixed width

        tk.Label(bar, text="CryptoTrace", bg=NAVY, fg="white",
                 font=font(21, "bold")).pack(anchor="w", padx=22, pady=(24, 0))
        tk.Label(bar, text="Bitcoin AML Results", bg=NAVY, fg="#C9D6E8",
                 font=font(13)).pack(anchor="w", padx=22)
        tk.Label(bar, text="Random Forest: trained on steps 1–34, tested on 35–49, "
                           "scores unknown transactions",
                 bg=NAVY, fg="#A9BBD3", font=font(11), wraplength=195 + FONT_BOOST * 10,
                 justify="left").pack(anchor="w", padx=22, pady=(6, 28))

        # Menu items
        self.nav_buttons = {}
        for name in self.PAGES:
            item = tk.Label(bar, text=name, bg=NAVY, fg="#C9D6E8", font=font(14),
                            anchor="w", padx=22, pady=12, cursor="hand2")
            item.pack(fill="x")
            item.bind("<Button-1>", lambda e, n=name: self.show_page(n))
            item.bind("<Enter>", lambda e, i=item: i.config(bg=NAVY_LIGHT))
            item.bind("<Leave>", lambda e, n=name, i=item:
                      i.config(bg=NAVY_LIGHT if n == self.current_page else NAVY))
            self.nav_buttons[name] = item

        tk.Label(bar, text=f"Data: Databricks Gold tables\nRead-only · no token stored\n"
                           f"Search: {SHORTCUT}",
                 bg=NAVY, fg="#A9BBD3", font=font(10), justify="left").pack(
            side="bottom", anchor="w", padx=22, pady=18)

    def show_page(self, name):
        """Bring one page to the front and highlight its menu item."""
        self.pages[name].tkraise()
        self.current_page = name
        for page_name, item in self.nav_buttons.items():
            active = page_name == name
            item.config(bg=NAVY_LIGHT if active else NAVY,
                        fg="white" if active else "#C9D6E8",
                        font=font(14, "bold" if active else "normal"))

    def build_banner(self):
        if self.error_message:
            # Warning bar so nobody mistakes demo numbers for real results
            tk.Label(self.root, bg=LIGHT_RED, fg=RED, font=font(10, "bold"), anchor="w",
                     padx=24, pady=8,
                     text=f"⚠ DEMO DATA ONLY – {self.error_message.splitlines()[0]}. "
                          "Put the 3 CSV files in the data folder and restart."
                     ).grid(row=0, column=1, sticky="ew")

    def build_footer(self):
        footer = tk.Frame(self.root, bg="#E4E8EE")
        footer.grid(row=2, column=1, sticky="ew")
        self.status = tk.Label(footer, bg="#E4E8EE", fg=TEXT, anchor="w", font=font(10))
        self.status.pack(side="left", padx=24, pady=6)
        ttk.Button(footer, text="Export filtered CSV",
                   command=self.export_csv).pack(side="right", padx=16, pady=4)

        # Data-check badge: click it to see the details on the About page
        passed = all(ok for ok, _ in self.data_checks())
        badge = tk.Label(footer, bg="#E4E8EE", cursor="hand2", font=font(10, "bold"),
                         fg=GREEN if passed else AMBER,
                         text="✓ Data checks passed" if passed else "⚠ See data checks")
        badge.pack(side="right", padx=8)
        badge.bind("<Button-1>", lambda e: self.show_page("About"))

    def build_pages(self):
        """All pages sit on top of each other; show_page() raises one to the front."""
        holder = tk.Frame(self.root, bg=BG)
        holder.grid(row=1, column=1, sticky="nsew")
        holder.rowconfigure(0, weight=1)
        holder.columnconfigure(0, weight=1)
        self.pages = {}
        for name in self.PAGES:
            page = tk.Frame(holder, bg=BG, padx=24, pady=18)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[name] = page
        self.build_dashboard(self.pages["Dashboard"])
        self.build_transactions(self.pages["Transactions"])
        self.build_search(self.pages["Search"])
        self.build_about(self.pages["About"])

    # ---------- small reusable pieces ----------
    def page_title(self, page, title, subtitle):
        tk.Label(page, text=title, bg=BG, fg=TEXT, font=font(20, "bold")).pack(anchor="w")
        tk.Label(page, text=subtitle, bg=BG, fg=GREY, font=font(11)).pack(anchor="w",
                                                                         pady=(0, 14))

    def make_card(self, parent, title, subtitle=""):
        """A white box with a title. Returns (card, body): put content in body."""
        card = tk.Frame(parent, bg="white", highlightbackground=BORDER, highlightthickness=1)
        tk.Label(card, text=title, bg="white", fg=TEXT,
                 font=font(13, "bold")).pack(anchor="w", padx=16, pady=(12, 0))
        if subtitle:
            tk.Label(card, text=subtitle, bg="white", fg=GREY,
                     font=font(10)).pack(anchor="w", padx=16)
        body = tk.Frame(card, bg="white")
        body.pack(fill="both", expand=True, padx=16, pady=(8, 14))
        return card, body

    def make_clickable(self, widget, command, normal_border, hover_border):
        """Make a widget and everything inside it act like one button,
        with a coloured border while the mouse is over it."""
        for part in all_parts(widget):
            part.config(cursor="hand2")
            part.bind("<Button-1>", lambda e: command())
            part.bind("<Enter>", lambda e: widget.config(highlightbackground=hover_border))
            part.bind("<Leave>", lambda e: widget.config(highlightbackground=normal_border))

    def make_chip(self, parent, text, command):
        """A small clickable label used as a toggle button."""
        chip = tk.Label(parent, text=text, font=font(10), padx=10, pady=3, cursor="hand2",
                        highlightthickness=1, highlightbackground=BORDER)
        chip.bind("<Button-1>", lambda e: command())
        return chip

    # ===========================================================
    # Page 1: Dashboard
    # ===========================================================
    def build_dashboard(self, page):
        # Title on the left, time-step range on the right
        top = tk.Frame(page, bg=BG)
        top.pack(fill="x", pady=(0, 14))
        range_box = tk.Frame(top, bg="white", highlightbackground=BORDER, highlightthickness=1,
                             padx=12, pady=8)
        range_box.pack(side="right", anchor="n")
        tk.Label(range_box, text="Time steps", bg="white", fg=TEXT,
                 font=font(11, "bold")).pack(side="left")
        self.dash_from = ttk.Combobox(range_box, state="readonly", width=4,
                                      values=self.steps, font=font(11))
        self.dash_from.pack(side="left", padx=(8, 4))
        tk.Label(range_box, text="to", bg="white", fg=GREY, font=font(11)).pack(side="left")
        self.dash_to = ttk.Combobox(range_box, state="readonly", width=4,
                                    values=self.steps, font=font(11))
        self.dash_to.pack(side="left", padx=(4, 10))
        ttk.Button(range_box, text="Test", width=5, style="Small.TButton",
                   command=lambda: self.dash_set_range(self.test_start, self.steps[-1])
                   ).pack(side="left", padx=(0, 6))
        ttk.Button(range_box, text="All", width=4, style="Small.TButton",
                   command=lambda: self.dash_set_range(self.steps[0], self.steps[-1])
                   ).pack(side="left")
        self.dash_from.set(self.test_start)   # start on the test steps: honest scores
        self.dash_to.set(self.steps[-1])
        self.dash_from.bind("<<ComboboxSelected>>", lambda e: self.dash_range_changed("from"))
        self.dash_to.bind("<<ComboboxSelected>>", lambda e: self.dash_range_changed("to"))

        titles = tk.Frame(top, bg=BG)
        titles.pack(side="left", fill="x", expand=True)
        tk.Label(titles, text="Dashboard", bg=BG, fg=TEXT, font=font(20, "bold")).pack(anchor="w")
        self.dash_subtitle = tk.Label(titles, bg=BG, fg=GREY, font=font(11), anchor="w")
        self.dash_subtitle.pack(anchor="w", fill="x")

        self.build_score_cards(page)

        # Key finding is packed at the bottom first, so it never gets squeezed out
        card, body = self.make_card(page, "Key finding")
        card.pack(side="bottom", fill="x")
        self.finding = tk.Label(body, bg="white", fg=TEXT, font=font(12), justify="left",
                                anchor="w")
        self.finding.pack(fill="x")
        body.bind("<Configure>", lambda e: self.finding.config(wraplength=e.width - 10))

        # Middle row: confusion grid on the left, chart on the right
        middle = tk.Frame(page, bg=BG)
        middle.pack(fill="both", expand=True, pady=12)
        middle.columnconfigure(1, weight=1)
        middle.rowconfigure(0, weight=1)
        self.build_confusion(middle).grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        self.build_chart(middle).grid(row=0, column=1, sticky="nsew")

    def build_score_cards(self, page):
        row = tk.Frame(page, bg=BG)
        row.pack(fill="x")
        self.kpi_values, self.kpi_meanings = {}, {}
        for i, key in enumerate(CARD_LINKS):
            title, results, colour = CARD_LINKS[key]
            row.columnconfigure(i, weight=1, uniform="cards")
            card = tk.Frame(row, bg="white", highlightbackground=BORDER, highlightthickness=1)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 12, 0))
            tk.Frame(card, bg=colour, height=4).pack(fill="x")  # coloured strip on top
            head = tk.Frame(card, bg="white")
            head.pack(fill="x", padx=16, pady=(10, 0))
            tk.Label(head, text=title.upper(), bg="white", fg=GREY,
                     font=font(10, "bold")).pack(side="left")
            tk.Label(head, text="→", bg="white", fg=colour,
                     font=font(12, "bold")).pack(side="right")  # "click me" arrow
            value = tk.Label(card, bg="white", fg=TEXT, font=font(26, "bold"))
            value.pack(anchor="w", padx=16)
            meaning = tk.Label(card, bg="white", fg=GREY, font=font(10), justify="left")
            meaning.pack(anchor="w", padx=16, pady=(0, 12))
            # Wrap the text to the card's width, even after a resize
            card.bind("<Configure>", lambda e, m=meaning: m.config(wraplength=e.width - 34))
            self.make_clickable(card, lambda r=results: self.open_from_dashboard(results=r),
                                BORDER, colour)
            self.kpi_values[key] = value
            self.kpi_meanings[key] = meaning

    def build_confusion(self, parent):
        """2x2 grid of labelled results. Green = right, red = mistakes. Click to drill down."""
        card, body = self.make_card(parent, "Right and wrong answers",
                                    "Labelled transactions · click a box")
        tk.Label(body, text="Predicted licit", bg="white", fg=GREY,
                 font=font(10, "bold")).grid(row=0, column=1)
        tk.Label(body, text="Predicted illicit", bg="white", fg=GREY,
                 font=font(10, "bold")).grid(row=0, column=2)

        self.conf_labels = {}
        for r, real in enumerate(("licit", "illicit"), start=1):
            tk.Label(body, text=f"Real\n{real}", bg="white", fg=GREY, font=font(10, "bold"),
                     justify="right").grid(row=r, column=0, sticky="e", padx=(0, 8))
            for c, predicted in enumerate(("licit", "illicit"), start=1):
                result = get_result(real, predicted)
                right = real == predicted
                colour = GREEN if right else RED
                light = LIGHT_GREEN if right else LIGHT_RED
                box = tk.Frame(body, bg=light, width=150, height=68 + FONT_BOOST * 5,
                               highlightthickness=2, highlightbackground=light)
                box.grid(row=r, column=c, padx=4, pady=3)
                box.pack_propagate(False)  # keep every box the same size
                count = tk.Label(box, bg=light, fg=colour, font=font(20, "bold"))
                count.pack(pady=(7, 0))
                tk.Label(box, text=result, bg=light, fg=colour, font=font(10)).pack()
                self.make_clickable(box, lambda res=result: self.open_from_dashboard({res}),
                                    light, colour)
                self.conf_labels[result] = count
        return card

    def build_chart(self, parent):
        """Stacked bar chart drawn on a Canvas: one bar per time step, two views."""
        card, body = self.make_card(parent, "Results by time step",
                                    "Hover for numbers · click a bar to open it")
        top = tk.Frame(body, bg="white")
        top.pack(fill="x")
        self.legend = tk.Frame(top, bg="white")
        self.legend.pack(side="left")
        switch = tk.Frame(top, bg="white")
        switch.pack(side="right")
        self.view_chips = {}
        for view in CHART_VIEWS:
            chip = self.make_chip(switch, view, lambda v=view: self.set_chart_view(v))
            chip.pack(side="left", padx=(4, 0))
            self.view_chips[view] = chip

        self.chart = tk.Canvas(body, bg="white", height=140, highlightthickness=0)
        self.chart.pack(fill="both", expand=True, pady=(4, 0))
        self.chart_info = tk.Label(body, bg="white", fg=GREY, font=font(10, "bold"), anchor="w")
        self.chart_info.pack(fill="x")
        self.set_chart_view("Labelled", redraw=False)

        self.chart.bind("<Configure>", lambda e: self.draw_chart())  # redraw on resize
        self.chart.bind("<Motion>", self.chart_hover)
        self.chart.bind("<Leave>", lambda e: self.chart_leave())
        self.chart.bind("<Button-1>", self.chart_click)
        return card

    def set_chart_view(self, view, redraw=True):
        """Switch between labelled results and unknown transactions."""
        self.chart_view = view
        for name, chip in self.view_chips.items():
            active = name == view
            chip.config(bg=NAVY if active else "white", fg="white" if active else NAVY)
        for widget in self.legend.winfo_children():
            widget.destroy()
        for name, colour in CHART_VIEWS[view]:
            tk.Label(self.legend, text="■", bg="white", fg=colour,
                     font=font(12)).pack(side="left")
            label = name if view == "Labelled" else "Suspicious (model says illicit)"
            tk.Label(self.legend, text=label, bg="white", fg=GREY,
                     font=font(10)).pack(side="left", padx=(2, 12))
        if redraw:
            self.draw_chart()
            self.chart_leave()

    def dash_range_changed(self, which):
        """Keep 'from' before 'to', then redraw the whole dashboard."""
        start, end = int(self.dash_from.get()), int(self.dash_to.get())
        if start > end:
            if which == "from":
                self.dash_to.set(start)
            else:
                self.dash_from.set(end)
        self.refresh_dashboard()

    def dash_set_range(self, start, end):
        self.dash_from.set(start)
        self.dash_to.set(end)
        self.refresh_dashboard()

    def refresh_dashboard(self):
        """Recalculate every number on the dashboard for the chosen time steps."""
        start, end = int(self.dash_from.get()), int(self.dash_to.get())
        rows = self.predictions[self.predictions["Time step"].between(start, end)]
        s = summarise(rows)
        c = s["counts"]
        self.by_step = results_by_step(rows)
        self.dash_summary = s

        if start < FIRST_TEST_STEP and s["labelled"]:
            # warn: these steps include the data the model learned from
            self.dash_subtitle.config(fg=AMBER, font=font(11, "bold"),
                                      text="⚠ Includes training steps: scores look too good")
        else:
            self.dash_subtitle.config(
                fg=GREY, font=font(11),
                text=f"{s['labelled']:,} labelled · {s['unknown']:,} unknown transactions")

        illicit = c["Caught"] + c["Missed"]
        flagged = c["Caught"] + c["False alarm"]
        meanings = {
            "accuracy": f"{s['accuracy']:.0%} of predictions right",
            "precision": (f"{s['precision']:.0%} of flags correct" if flagged
                          else "Nothing was flagged"),
            "recall": (f"Caught {c['Caught']:,} of {illicit:,}" if illicit
                       else "No illicit transactions"),
            "f1": "Precision–recall balance",
            "unknown": (f"of {s['unknown']:,} unknown flagged" if s["unknown"]
                        else "None in this export"),
        }
        for key in ("accuracy", "precision", "recall", "f1"):
            self.kpi_values[key].config(text=f"{s[key]:.2f}" if s["labelled"] else "–")
        self.kpi_values["unknown"].config(text=f"{c['Suspicious']:,}")
        for key, label in self.kpi_meanings.items():
            label.config(text=meanings[key])
        for result, label in self.conf_labels.items():
            label.config(text=f"{c[result]:,}")
        self.finding.config(text=self.key_finding())
        self.draw_chart()

    def key_finding(self):
        """Two or three short plain-English sentences for the analyst."""
        s, c = self.dash_summary, self.dash_summary["counts"]
        illicit = c["Caught"] + c["Missed"]
        text = ""
        if int(self.dash_from.get()) < FIRST_TEST_STEP and s["labelled"]:
            text += "Includes training steps, so these scores look better than they are. "
        if illicit:
            text += (f"The model catches {c['Caught']:,} of {illicit:,} illicit transactions "
                     f"(misses about {round((1 - s['recall']) * 10)} in 10). ")
        steps = self.by_step[(self.by_step["Caught"] + self.by_step["Missed"]) > 0]
        if len(steps) > 1:
            step_recall = steps["Caught"] / (steps["Caught"] + steps["Missed"])
            worst = step_recall.idxmin()
            text += f"Hardest step: {worst} ({step_recall[worst]:.0%} caught). "
        if s["unknown"]:
            text += (f"It flags {c['Suspicious']:,} of {s['unknown']:,} unknown transactions "
                     f"({c['Suspicious'] / s['unknown']:.1%}) for review.")
        return text.strip() or "There are no transactions in these time steps."

    def draw_chart(self):
        c = self.chart
        c.delete("all")
        width, height = c.winfo_width(), c.winfo_height()
        steps = self.by_step
        parts = CHART_VIEWS[self.chart_view]
        self.slot = 0
        if width < 100 or steps.empty:
            return
        totals = sum(steps[name] for name, _ in parts)
        if totals.max() == 0:
            c.create_text(width / 2, height / 2, fill=GREY, font=font(11),
                          text="Nothing to show for these time steps")
            return
        self.chart_left, right_margin, top = 44, 12, 10
        self.chart_bottom = height - 22
        plot_height = self.chart_bottom - top
        self.slot = (width - self.chart_left - right_margin) / len(steps)
        biggest = int(totals.max())
        scale = plot_height / biggest

        # Light box behind the bar under the mouse (moved by chart_hover)
        c.create_rectangle(0, 0, 0, 0, fill="#EEF2F7", outline="", tags="highlight")

        # Three grid lines: 0, half and the biggest bar
        for fraction in (0, 0.5, 1):
            y = self.chart_bottom - fraction * plot_height
            c.create_line(self.chart_left, y, width - right_margin, y, fill="#E6EAF0")
            c.create_text(self.chart_left - 6, y, text=f"{int(biggest * fraction):,}",
                          anchor="e", fill=GREY, font=font(9))

        # One stacked bar per time step
        bar_width = min(self.slot * 0.6, 48)
        label_every = max(1, int(26 // self.slot) + 1) if self.slot < 26 else 1
        for i, (step, row) in enumerate(steps.iterrows()):
            centre = self.chart_left + (i + 0.5) * self.slot
            x0, x1 = centre - bar_width / 2, centre + bar_width / 2
            y = self.chart_bottom
            for name, colour in parts:
                h = row[name] * scale
                if h > 0:
                    c.create_rectangle(x0, y - h, x1, y, fill=colour, outline="")
                    y -= h
            if i % label_every == 0:
                c.create_text(centre, self.chart_bottom + 11, text=str(step),
                              fill=GREY, font=font(9))

    def chart_index(self, x):
        """Which bar is under the mouse? Returns its position, or None."""
        if self.slot == 0:
            return None
        i = int((x - self.chart_left) // self.slot)
        return i if 0 <= i < len(self.by_step) else None

    def chart_hover(self, event):
        i = self.chart_index(event.x)
        if i is None:
            self.chart_leave()
            return
        step = self.by_step.index[i]
        row = self.by_step.iloc[i]
        if self.chart_view == "Labelled":
            illicit = row["Caught"] + row["Missed"]
            recall = f"{row['Caught'] / illicit:.0%}" if illicit else "n/a"
            text = (f"Step {step}:  {row['Caught']} caught  ·  {row['Missed']} missed  ·  "
                    f"{row['False alarm']} false alarms  ·  recall {recall}")
        else:
            unknown = row["Suspicious"] + row["Normal"]
            share = f"{row['Suspicious'] / unknown:.1%}" if unknown else "n/a"
            text = (f"Step {step}:  {row['Suspicious']:,} suspicious of {unknown:,} "
                    f"unknown ({share})")
        x0 = self.chart_left + i * self.slot
        self.chart.coords("highlight", x0, 0, x0 + self.slot, self.chart_bottom)
        self.chart.config(cursor="hand2")
        self.chart_info.config(fg=NAVY, text=text)

    def chart_leave(self):
        self.chart.coords("highlight", 0, 0, 0, 0)
        self.chart.config(cursor="")
        self.chart_info.config(fg=GREY, text="Point at a bar to see its numbers")

    def chart_click(self, event):
        i = self.chart_index(event.x)
        if i is not None:
            results = set(LABELLED_RESULTS) if self.chart_view == "Labelled" else {"Suspicious"}
            self.open_from_dashboard(results=results, step=int(self.by_step.index[i]))

    def open_from_dashboard(self, results=(), step=None):
        """Open Transactions using the dashboard's time steps (or one clicked bar)."""
        if step is None:
            self.open_transactions(self.dash_from.get(), self.dash_to.get(), results)
        else:
            self.open_transactions(step, step, results)

    # ===========================================================
    # Page 2: Transactions
    # ===========================================================
    def build_transactions(self, page):
        self.page_title(page, "Transactions",
                        "Filter labelled and unknown transactions. Double-click a row for "
                        "full details.")

        # Filter bar
        bar = tk.Frame(page, bg="white", highlightbackground=BORDER, highlightthickness=1,
                       padx=14, pady=10)
        bar.pack(fill="x")
        tk.Label(bar, text="Time steps", bg="white", fg=TEXT,
                 font=font(11, "bold")).pack(side="left")
        self.from_box = ttk.Combobox(bar, state="readonly", width=4, values=self.steps,
                                     font=font(11))
        self.from_box.pack(side="left", padx=(8, 4))
        tk.Label(bar, text="to", bg="white", fg=GREY, font=font(11)).pack(side="left")
        self.to_box = ttk.Combobox(bar, state="readonly", width=4, values=self.steps,
                                   font=font(11))
        self.to_box.pack(side="left", padx=(4, 20))
        self.from_box.bind("<<ComboboxSelected>>", lambda e: self.range_changed("from"))
        self.to_box.bind("<<ComboboxSelected>>", lambda e: self.range_changed("to"))
        self.only_illicit = tk.BooleanVar()
        ttk.Checkbutton(bar, text="Only predicted illicit", variable=self.only_illicit,
                        style="Card.TCheckbutton", command=self.filter_changed).pack(side="left")
        ttk.Button(bar, text="Reset", command=self.reset_filters).pack(side="right")
        ttk.Button(bar, text="Show", style="Accent.TButton",
                   command=self.show_clicked).pack(side="right", padx=8)

        # Result "chips": click one to show only that outcome
        chip_row = tk.Frame(page, bg=BG)
        chip_row.pack(fill="x", pady=(12, 4))
        self.chips = {}
        for name in ["All"] + RESULTS:
            if name == "Suspicious":  # thin divider before the two unknown results
                tk.Frame(chip_row, bg=BORDER, width=2, height=24).pack(side="left", padx=6)
            chip = tk.Label(chip_row, text=name, font=font(10), padx=7, pady=4,
                            cursor="hand2", highlightthickness=1, highlightbackground=BORDER)
            chip.pack(side="left", padx=3)
            chip.bind("<Button-1>", lambda e, n=name: self.set_result_filter(n))
            self.chips[name] = chip
        self.count_label = tk.Label(page, bg=BG, fg=GREY, font=font(10), anchor="w")
        self.count_label.pack(fill="x", pady=(0, 6))

        # Table with two scrollbars
        table_frame = tk.Frame(page, bg=BG)
        table_frame.pack(fill="both", expand=True)
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        self.table = ttk.Treeview(table_frame, columns=TABLE_COLUMNS, show="headings")
        for col in TABLE_COLUMNS:
            self.table.heading(col, text=col, command=lambda c=col: self.sort_by(c))
            self.table.column(col, width=130, anchor="center")
        y_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        x_scroll = ttk.Scrollbar(table_frame, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        self.table.bind("<Double-1>", self.row_double_click)

        # Zebra stripes + coloured text for the outcomes that matter
        self.table.tag_configure("even", background="white")
        self.table.tag_configure("odd", background="#F1F4F8")
        for result in RESULTS:
            if result != "Correct":
                self.table.tag_configure(result.replace(" ", "_"),
                                         foreground=RESULT_COLOURS[result])

    def show_clicked(self):
        if self.from_box.get() == "" or self.to_box.get() == "":
            messagebox.showwarning("No time step", "Choose a time step first")
            return
        self.apply_filters()

    def range_changed(self, which):
        """A time-step box changed: fill in the other one if needed and keep them in order."""
        start, end = self.from_box.get(), self.to_box.get()
        if which == "from" and (end == "" or int(start) > int(end)):
            self.to_box.set(start)
        if which == "to" and (start == "" or int(end) < int(start)):
            self.from_box.set(end)
        self.apply_filters()

    def filter_changed(self):
        """Tick box or chip changed: update the table straight away."""
        if self.from_box.get() == "" or self.to_box.get() == "":
            self.from_box.set(self.steps[0])
            self.to_box.set(self.steps[-1])
        self.apply_filters()

    def set_result_filter(self, name):
        self.result_filter = set() if name == "All" else {name}
        self.filter_changed()

    def reset_filters(self):
        self.from_box.set("")
        self.to_box.set("")
        self.only_illicit.set(False)
        self.result_filter = set()
        self.apply_filters()

    def open_transactions(self, start, end, results=()):
        """Used by the dashboard: jump to Transactions with filters already set."""
        self.from_box.set(str(start))
        self.to_box.set(str(end))
        self.only_illicit.set(False)
        self.result_filter = set(results)
        self.apply_filters()
        self.show_page("Transactions")

    def apply_filters(self):
        data = self.predictions
        start, end = self.from_box.get(), self.to_box.get()
        if start and end:
            data = data[data["Time step"].between(int(start), int(end))]
        if self.only_illicit.get():
            data = data[data["Predicted"] == "illicit"]
        self.update_chips(data)  # chip counts before the result filter
        if self.result_filter:
            data = data[data["Result"].isin(self.result_filter)]
        self.filtered = data
        self.sort_column = None
        self.show_table()

    def update_chips(self, data):
        counts = data["Result"].value_counts()
        for name, chip in self.chips.items():
            count = len(data) if name == "All" else counts.get(name, 0)
            colour = NAVY if name == "All" else RESULT_COLOURS[name]
            active = (name in self.result_filter) or (name == "All" and not self.result_filter)
            chip.config(text=f"{name}  {count:,}",
                        bg=colour if active else "white",
                        fg="white" if active else colour)

    def sort_by(self, column):
        """Click a heading once for A-Z, again for Z-A."""
        if self.sort_column == column:
            self.sort_ascending = not self.sort_ascending
        else:
            self.sort_column = column
            self.sort_ascending = True
        self.filtered = self.filtered.sort_values(column, ascending=self.sort_ascending)
        self.show_table()

    def show_table(self):
        """Redraw the table, row count and status bar from self.filtered."""
        self.table.delete(*self.table.get_children())
        rows = self.filtered.head(MAX_ROWS)[TABLE_COLUMNS]
        for i, (tx, step, real, predicted, score, result) in enumerate(
                rows.itertuples(index=False)):
            score_text = "–" if pd.isna(score) else f"{score:.0%}"
            stripe = "even" if i % 2 == 0 else "odd"
            self.table.insert("", "end",
                              values=[tx, step, real, predicted, score_text, f"● {result}"],
                              tags=(stripe, result.replace(" ", "_")))

        # Arrow on the sorted column
        for col in TABLE_COLUMNS:
            arrow = ""
            if col == self.sort_column:
                arrow = " ▲" if self.sort_ascending else " ▼"
            self.table.heading(col, text=col + arrow)

        total = len(self.filtered)
        text = f"Showing {total:,} rows"
        if total > MAX_ROWS:
            text += f" (first {MAX_ROWS} in the table; export gives all of them)"
        self.count_label.config(text=text)

        all_rows = len(self.predictions)
        if total == all_rows:
            self.status.config(text=f"Loaded {all_rows:,} transactions")
        else:
            self.status.config(text=f"Showing {total:,} of {all_rows:,} transactions")

    def row_double_click(self, event):
        item = self.table.identify_row(event.y) if event else self.table.focus()
        if item:
            self.open_search(self.table.item(item, "values")[0])

    def export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            initialfile="cryptotrace_filtered.csv",
                                            filetypes=[("CSV files", "*.csv")])
        if not path:
            return  # user pressed Cancel
        try:
            self.filtered.to_csv(path, index=False)
        except OSError as error:  # e.g. the file is open in Excel
            messagebox.showerror("Export failed", str(error))
            return
        messagebox.showinfo("Export complete", f"Saved {len(self.filtered):,} rows to:\n{path}")

    # ===========================================================
    # Page 3: Search (one transaction in detail)
    # ===========================================================
    def build_search(self, page):
        self.page_title(page, "Search",
                        "Look up any transaction, labelled or unknown, and see what the "
                        "model says.")

        bar = tk.Frame(page, bg="white", highlightbackground=BORDER, highlightthickness=1,
                       padx=14, pady=12)
        bar.pack(fill="x")
        tk.Label(bar, text="Enter txId", bg="white", fg=TEXT,
                 font=font(11, "bold")).pack(side="left")
        self.search_entry = ttk.Entry(bar, width=14, font=font(12))
        self.search_entry.pack(side="left", padx=10, ipady=3)
        self.search_entry.bind("<Return>", lambda e: self.search())
        ttk.Button(bar, text="Search", style="Accent.TButton",
                   command=self.search).pack(side="left")

        # Example links on the right: open a random transaction of that kind
        examples = tk.Frame(bar, bg="white")
        examples.pack(side="right")
        tk.Label(examples, text="Try:", bg="white", fg=GREY, font=font(10)).pack(side="left")
        for result in ["Caught", "Missed", "Suspicious"]:
            link = tk.Label(examples, text=result, bg="white", fg=BLUE, cursor="hand2",
                            font=font(10, "underline"))
            link.pack(side="left", padx=(8, 0))
            link.bind("<Button-1>", lambda e, r=result: self.show_example(r))

        # Everything below the search bar is redrawn for each transaction
        self.detail_area = tk.Frame(page, bg=BG)
        self.detail_area.pack(fill="both", expand=True, pady=(12, 0))
        self.clear_search()

    def clear_detail_area(self):
        for widget in self.detail_area.winfo_children():
            widget.destroy()

    def clear_search(self):
        """Show the empty 'nothing selected yet' message."""
        self.current_tx = None
        self.clear_detail_area()
        card, body = self.make_card(self.detail_area, "No transaction selected")
        card.pack(fill="x")
        tk.Label(body, text="Type any txId above and press Search, double-click a row on the "
                            "Transactions page, or try one of the examples.",
                 bg="white", fg=GREY, font=font(11)).pack(anchor="w")

    def search(self):
        text = self.search_entry.get().strip()
        if not text.isdigit():
            self.clear_search()
            messagebox.showwarning("Invalid txId", "Please type a number")
            return
        match = self.predictions[self.predictions["txId"] == int(text)]
        if match.empty:
            self.clear_search()
            messagebox.showinfo("Not found", "This txId is not in the data")
            return
        self.show_search_result(match.iloc[0])

    def show_search_result(self, row):
        """Draw the details page for one transaction."""
        self.current_tx = row
        self.clear_detail_area()
        result = row["Result"]
        info = OUTCOMES[result]
        colour = RESULT_COLOURS[result]

        # 1. Coloured banner: outcome and risk level on the left, case buttons on the right
        banner = tk.Frame(self.detail_area, bg=colour)
        banner.pack(fill="x")
        tk.Label(banner, text=result.upper(), bg=colour, fg="white",
                 font=font(20, "bold")).pack(side="left", padx=(18, 12), pady=10)
        tk.Label(banner, text=f" {info['risk']} ", bg="white", fg=RISK_COLOURS[info["risk"]],
                 font=font(10, "bold")).pack(side="left")
        ttk.Button(banner, text="Copy txId", command=self.copy_txid).pack(side="right",
                                                                         padx=(8, 14))
        ttk.Button(banner, text="Save case note",
                   command=self.save_case_note).pack(side="right")

        # 2. Two equal cards side by side
        columns = tk.Frame(self.detail_area, bg=BG)
        columns.pack(fill="both", expand=True, pady=(10, 0))
        columns.columnconfigure(0, weight=1, uniform="detail")
        columns.columnconfigure(1, weight=1, uniform="detail")
        columns.rowconfigure(0, weight=1)
        left_card, left = self.make_card(columns, "What happened", info["headline"])
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        right_card, right = self.make_card(columns, "What compliance should do", GUIDANCE_SHORT)
        right_card.grid(row=0, column=1, sticky="nsew")
        self.fill_what_happened(left, row, info)
        self.fill_actions(right, info)

    def fill_what_happened(self, body, row, info):
        """Two tiles (Elliptic label vs the model), one plain sentence, then the key facts."""
        real, predicted, score = row["Real label"], row["Predicted"], row["Illicit score"]
        model_text = MODEL_TEXT[predicted]
        if not pd.isna(score):
            model_text += f" Illicit score: {score:.0%}."
        tiles = tk.Frame(body, bg="white")
        tiles.pack(fill="x")
        tile_colours = {"illicit": (LIGHT_RED, RED), "licit": (LIGHT_GREEN, GREEN),
                        "unknown": (LIGHT_GREY, SLATE)}
        for col, (title, value, text) in enumerate([
                ("Elliptic label", real, LABEL_TEXT[real]),
                ("Random Forest", predicted, model_text)]):
            light, strong = tile_colours[value]
            tiles.columnconfigure(col, weight=1, uniform="tiles")
            tile = tk.Frame(tiles, bg=light)
            tile.grid(row=0, column=col, sticky="nsew", padx=(0, 10) if col == 0 else 0)
            tk.Label(tile, text=title, bg=light, fg=GREY,
                     font=font(10, "bold")).pack(anchor="w", padx=12, pady=(8, 0))
            tk.Label(tile, text=value.capitalize(), bg=light, fg=strong,
                     font=font(18, "bold")).pack(anchor="w", padx=12)
            description = tk.Label(tile, text=text, bg=light, fg=TEXT, font=font(10),
                                   justify="left", anchor="w")
            description.pack(fill="x", padx=12, pady=(2, 10))
            tile.bind("<Configure>", lambda e, d=description: d.config(wraplength=e.width - 26))

        meaning = tk.Label(body, text=info["meaning"], bg="white", fg=TEXT,
                           font=font(12, "bold"), justify="left", anchor="w")
        meaning.pack(fill="x", pady=(10, 6))

        # Facts, including how the model did in the same time step
        step = int(row["Time step"])
        same = summarise(self.predictions[self.predictions["Time step"] == step])
        if real == "unknown":
            unknown = same["unknown"]
            flagged = same["counts"]["Suspicious"]
            context = f"The model flags {flagged:,} of {unknown:,} unknown ({flagged / unknown:.1%})."
        else:
            caught = same["counts"]["Caught"]
            illicit_total = caught + same["counts"]["Missed"]
            context = (f"Caught {caught} of {illicit_total} illicit ({caught / illicit_total:.0%})."
                       if illicit_total else "No illicit transactions in this step.")
        facts = tk.Frame(body, bg="white")
        facts.pack(fill="x")
        facts.columnconfigure(1, weight=1)
        values = []
        for r, (name, value) in enumerate([
                ("Transaction ID", str(row["txId"])),
                ("Time step", f"{step} · {DATA_SET_TEXT[row['Data set']]}"),
                ("Same time step", context)]):
            tk.Label(facts, text=name, bg="white", fg=GREY, font=font(10), anchor="nw",
                     width=13).grid(row=r, column=0, sticky="nw", pady=2)
            label = tk.Label(facts, text=value, bg="white", fg=TEXT, font=font(11),
                             justify="left", anchor="w")
            label.grid(row=r, column=1, sticky="w", pady=2)
            values.append(label)

        def rewrap(event):
            meaning.config(wraplength=event.width - 10)
            for label in values:
                label.config(wraplength=event.width - 140 - FONT_BOOST * 10)
        body.bind("<Configure>", rewrap)

    def fill_actions(self, body, info):
        """Numbered next steps in plain words."""
        wrap = []  # labels that should wrap to the card width
        for n, action in enumerate(info["actions"], start=1):
            line = tk.Frame(body, bg="white")
            line.pack(fill="x", pady=5)
            tk.Label(line, text=str(n), bg=NAVY, fg="white", width=2,
                     font=font(11, "bold")).pack(side="left", anchor="n", pady=1)
            label = tk.Label(line, text=action, bg="white", fg=TEXT, font=font(12),
                             justify="left", anchor="w")
            label.pack(side="left", fill="x", padx=(12, 0))
            wrap.append(label)
        if info["formal"]:
            terms = tk.Label(body, text=FORMAL_TERMS, bg="white", fg=GREY, font=font(9),
                             justify="left", anchor="w")
            terms.pack(fill="x", pady=(12, 0))
            wrap.append(terms)
        body.bind("<Configure>", lambda e: [w.config(wraplength=e.width - 50) for w in wrap])

    def open_search(self, tx_id):
        """Used by the table: jump to Search and look up this txId."""
        self.show_page("Search")
        self.search_entry.delete(0, "end")
        self.search_entry.insert(0, str(tx_id))
        self.search()

    def focus_search(self):
        self.show_page("Search")
        self.search_entry.focus_set()

    def show_example(self, result):
        """Pick a random transaction with this result (handy for the demo)."""
        rows = self.predictions[self.predictions["Result"] == result]
        if rows.empty:
            messagebox.showinfo("No examples", f"There are no {result.lower()} transactions "
                                               "in this export.")
            return
        self.open_search(rows.sample(1).iloc[0]["txId"])

    def copy_txid(self):
        if self.current_tx is None:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(str(self.current_tx["txId"]))
        self.status.config(text=f"Copied txId {self.current_tx['txId']} to the clipboard")

    def save_case_note(self):
        """Save a short text file an analyst can attach to a case."""
        row = self.current_tx
        if row is None:
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt",
                                            initialfile=f"case_note_{row['txId']}.txt",
                                            filetypes=[("Text files", "*.txt")])
        if not path:
            return  # user pressed Cancel
        info = OUTCOMES[row["Result"]]
        score = "not available" if pd.isna(row["Illicit score"]) else f"{row['Illicit score']:.0%}"
        lines = [
            "CryptoTrace – case note",
            f"Created: {datetime.now():%d %B %Y, %H:%M}",
            "",
            f"Transaction ID : {row['txId']}",
            f"Time step      : {row['Time step']} – {DATA_SET_TEXT[row['Data set']]}",
            f"Elliptic label : {row['Real label']} ({LABEL_TEXT[row['Real label']]})",
            f"Random Forest  : {row['Predicted']} ({MODEL_TEXT[row['Predicted']]})",
            f"Illicit score  : {score}",
            f"Result         : {row['Result']} ({info['risk'].lower()})",
            "",
            "What it means:",
            info["meaning"],
            "",
            "Next steps:",
        ]
        lines += [f"{n}. {action}" for n, action in enumerate(info["actions"], start=1)]
        if info["formal"]:
            lines += ["", FORMAL_TERMS]
        lines += ["", GUIDANCE_NOTE, "", "Analyst notes:", "", ""]
        try:
            Path(path).write_text("\n".join(lines), encoding="utf-8")
        except OSError as error:
            messagebox.showerror("Save failed", str(error))
            return
        messagebox.showinfo("Case note saved", f"Saved to:\n{path}")

    # ===========================================================
    # Page 4: About
    # ===========================================================
    def build_about(self, page):
        self.page_title(page, "About",
                        "The project, the data and how far to trust the results.")
        self.build_pipeline_picture(page)

        # Notes (left) and data checks (right), side by side
        row = tk.Frame(page, bg=BG)
        row.pack(fill="x", pady=(14, 0))
        row.columnconfigure(0, weight=2, uniform="about")
        row.columnconfigure(1, weight=1, uniform="about")

        card, body = self.make_card(row, "Project notes")
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        body.columnconfigure(1, weight=1)
        texts = []
        for r, (heading, text) in enumerate(ABOUT_SECTIONS):
            tk.Label(body, text=heading, bg="white", fg=NAVY, font=font(11, "bold"),
                     anchor="nw", width=9).grid(row=r, column=0, sticky="nw", pady=4)
            label = tk.Label(body, text=text.format(recall=self.overall["recall"]),
                             bg="white", fg=TEXT, font=font(11), justify="left", anchor="w")
            label.grid(row=r, column=1, sticky="w", pady=4)
            texts.append(label)
        body.bind("<Configure>", lambda e: [t.config(wraplength=e.width - 110 - FONT_BOOST * 12)
                                            for t in texts])

        card, body = self.make_card(row, "Data checks", "Run every time the app opens")
        card.grid(row=0, column=1, sticky="nsew")
        body.columnconfigure(1, weight=1)
        messages = []
        for i, (passed, message) in enumerate(self.data_checks()):
            tk.Label(body, text="✓" if passed else "⚠", bg="white", fg=GREEN if passed else AMBER,
                     font=font(12, "bold")).grid(row=i, column=0, sticky="nw", pady=3)
            label = tk.Label(body, text=message, bg="white", fg=TEXT, font=font(11),
                             justify="left", anchor="w")
            label.grid(row=i, column=1, sticky="w", padx=(8, 0), pady=3)
            messages.append(label)
        body.bind("<Configure>", lambda e: [m.config(wraplength=e.width - 40) for m in messages])

    def build_pipeline_picture(self, page):
        """Five coloured boxes with arrows: Bronze → Silver → Gold → Model → Outputs."""
        card, body = self.make_card(page, "The CryptoTrace pipeline in Databricks")
        card.pack(fill="x")
        for i, (name, colour, text) in enumerate(PIPELINE_STEPS):
            body.columnconfigure(i * 2, weight=1, uniform="stages")
            box = tk.Frame(body, bg="white", highlightbackground=BORDER, highlightthickness=1)
            box.grid(row=0, column=i * 2, sticky="nsew")
            tk.Label(box, text=name, bg=colour, fg="white",
                     font=font(12, "bold"), pady=6).pack(fill="x")
            label = tk.Label(box, text=text, bg="white", fg=TEXT, font=font(10),
                             justify="left", anchor="nw")
            label.pack(fill="both", expand=True, padx=10, pady=8)
            box.bind("<Configure>", lambda e, d=label: d.config(wraplength=e.width - 22))
            if i < len(PIPELINE_STEPS) - 1:
                tk.Label(body, text="→", bg="white", fg=GREY,
                         font=font(16, "bold")).grid(row=0, column=i * 2 + 1, padx=6)


if __name__ == "__main__":
    # Apple's built-in Python uses an old Tk (8.5) that shows a blank window on new macOS
    if tk.TkVersion < 8.6:
        raise SystemExit(
            f"This Python ({sys.executable}) uses Tk {tk.TkVersion}, which shows a blank "
            "window on macOS.\nRun the app with the python.org Python instead:\n"
            "  /Library/Frameworks/Python.framework/Versions/3.13/bin/python3 app.py")
    root = tk.Tk()
    try:
        CryptoExplorerApp(root)
    except Exception as error:  # show start-up errors instead of a blank window
        messagebox.showerror("CryptoTrace could not start", f"{type(error).__name__}: {error}")
        raise
    root.mainloop()
