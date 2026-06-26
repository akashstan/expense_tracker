"""
============================================================
  EXPENSE TRACKER — Tkinter + MySQL
============================================================
  Required packages:
      mysql-connector-python

  Install with:
      pip install mysql-connector-python

  ──────────────────────────────────────────────────────────
  STEP-BY-STEP SETUP & RUN INSTRUCTIONS
  ──────────────────────────────────────────────────────────
  1. Install MySQL Server (https://dev.mysql.com/downloads/)
     and make sure it is running.

  2. Install the Python dependency:
         pip install mysql-connector-python

  3. Edit the DB_CONFIG section below to match your MySQL
     credentials (host, user, password).  Leave `database`
     as-is — the app creates it automatically on first run.

  4. Run the application:
         python expense_tracker.py

  The app will:
    • Connect to MySQL with the credentials you provided.
    • Create the database `expense_tracker_db` if absent.
    • Create the `expenses` table if absent.
    • Open the GUI — you're ready to go!
============================================================
"""

# ─────────────────────────────────────────────────────────
#  DATABASE CONFIGURATION  ← edit this section only
# ─────────────────────────────────────────────────────────
DB_CONFIG = {
    "host":     "localhost",   # MySQL host
    "user":     "root",        # MySQL username
    "password": "Akash@2006#",  # MySQL password
    "database": "expense_tracker_db",  # auto-created if missing
}

# ─────────────────────────────────────────────────────────
#  IMPORTS
# ─────────────────────────────────────────────────────────
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, date
import re

try:
    import mysql.connector
    from mysql.connector import Error as MySQLError
except ImportError:
    import sys, subprocess
    print("mysql-connector-python not found. Installing…")
    subprocess.check_call([sys.executable, "-m", "pip", "install",
                           "mysql-connector-python"])
    import mysql.connector
    from mysql.connector import Error as MySQLError


# ─────────────────────────────────────────────────────────
#  CATEGORY LIST  (edit freely)
# ─────────────────────────────────────────────────────────
CATEGORIES = [
    "Food & Dining",
    "Transportation",
    "Shopping",
    "Entertainment",
    "Utilities",
    "Health & Medical",
    "Education",
    "Travel",
    "Housing",
    "Personal Care",
    "Insurance",
    "Others",
]


# ══════════════════════════════════════════════════════════
#  DATABASE LAYER
# ══════════════════════════════════════════════════════════
class Database:
    """Handles all MySQL operations for the expense tracker."""

    def __init__(self):
        self.connection = None
        self._connect()
        self._initialise()

    # ── connection ────────────────────────────────────────
    def _connect(self):
        """Create the database (if needed) then open connection."""
        try:
            # Connect without specifying a database first
            bootstrap = mysql.connector.connect(
                host=DB_CONFIG["host"],
                user=DB_CONFIG["user"],
                password=DB_CONFIG["password"],
            )
            cursor = bootstrap.cursor()
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{DB_CONFIG['database']}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            bootstrap.commit()
            cursor.close()
            bootstrap.close()

            # Now connect to the target database
            self.connection = mysql.connector.connect(**DB_CONFIG)
        except MySQLError as e:
            messagebox.showerror(
                "Database Connection Error",
                f"Cannot connect to MySQL.\n\n{e}\n\n"
                "Please check DB_CONFIG at the top of expense_tracker.py."
            )
            raise SystemExit(1)

    def _initialise(self):
        """Create the expenses table if it does not exist."""
        sql = """
        CREATE TABLE IF NOT EXISTS expenses (
            id          INT AUTO_INCREMENT PRIMARY KEY,
            date        DATE         NOT NULL,
            category    VARCHAR(50)  NOT NULL,
            description VARCHAR(255) NOT NULL,
            amount      DECIMAL(10,2) NOT NULL,
            created_at  TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
            updated_at  TIMESTAMP    DEFAULT CURRENT_TIMESTAMP
                                      ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """
        self._execute(sql)

    # ── internal helpers ──────────────────────────────────
    def _execute(self, sql, params=None, fetch=False):
        """Run a query; reconnect once if the connection dropped."""
        try:
            if not self.connection.is_connected():
                self.connection.reconnect(attempts=3, delay=1)
            cursor = self.connection.cursor()
            cursor.execute(sql, params or ())
            if fetch:
                rows = cursor.fetchall()
                cursor.close()
                return rows
            self.connection.commit()
            last_id = cursor.lastrowid
            cursor.close()
            return last_id
        except MySQLError as e:
            raise e

    # ── CRUD operations ───────────────────────────────────
    def add_expense(self, date_val, category, description, amount):
        sql = """INSERT INTO expenses (date, category, description, amount)
                 VALUES (%s, %s, %s, %s)"""
        return self._execute(sql, (date_val, category, description, amount))

    def update_expense(self, expense_id, date_val, category, description, amount):
        sql = """UPDATE expenses
                 SET date=%s, category=%s, description=%s, amount=%s
                 WHERE id=%s"""
        self._execute(sql, (date_val, category, description, amount, expense_id))

    def delete_expense(self, expense_id):
        self._execute("DELETE FROM expenses WHERE id=%s", (expense_id,))

    def get_all_expenses(self):
        return self._execute(
            "SELECT id, date, category, description, amount FROM expenses "
            "ORDER BY date DESC, id DESC",
            fetch=True,
        )

    def search_expenses(self, category=None, start_date=None, end_date=None,
                        keyword=None):
        """Filter expenses; every parameter is optional."""
        conditions, params = [], []

        if category and category != "All Categories":
            conditions.append("category = %s")
            params.append(category)
        if start_date:
            conditions.append("date >= %s")
            params.append(start_date)
        if end_date:
            conditions.append("date <= %s")
            params.append(end_date)
        if keyword:
            conditions.append("description LIKE %s")
            params.append(f"%{keyword}%")

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        sql = (f"SELECT id, date, category, description, amount "
               f"FROM expenses {where} ORDER BY date DESC, id DESC")
        return self._execute(sql, params, fetch=True)

    def get_total(self):
        row = self._execute(
            "SELECT COALESCE(SUM(amount), 0) FROM expenses", fetch=True
        )
        return float(row[0][0])

    def get_category_summary(self):
        return self._execute(
            "SELECT category, COALESCE(SUM(amount), 0) AS total "
            "FROM expenses GROUP BY category ORDER BY total DESC",
            fetch=True,
        )

    def close(self):
        if self.connection and self.connection.is_connected():
            self.connection.close()


# ══════════════════════════════════════════════════════════
#  GUI APPLICATION
# ══════════════════════════════════════════════════════════
class ExpenseTrackerApp:
    """Main Tkinter application window."""

    # ── palette & fonts ───────────────────────────────────
    COLORS = {
        "bg":          "#F0F4F8",
        "sidebar":     "#1E293B",
        "sidebar_btn": "#334155",
        "accent":      "#3B82F6",
        "accent_dark": "#2563EB",
        "success":     "#10B981",
        "danger":      "#EF4444",
        "warning":     "#F59E0B",
        "card":        "#FFFFFF",
        "text":        "#1E293B",
        "text_light":  "#64748B",
        "border":      "#CBD5E1",
        "header_bg":   "#1E293B",
        "header_fg":   "#FFFFFF",
        "row_even":    "#F8FAFC",
        "row_odd":     "#FFFFFF",
        "select":      "#BFDBFE",
    }

    def __init__(self, root):
        self.root = root
        self.root.title("Expense Tracker")
        self.root.geometry("1280x780")
        self.root.minsize(1100, 680)
        self.root.configure(bg=self.COLORS["bg"])

        # Database
        self.db = Database()

        # State
        self.selected_id = None          # currently selected row id
        self.edit_mode   = False         # are we editing an existing record?

        self._build_styles()
        self._build_ui()
        self.load_expenses()
        self.update_summary()

    # ─────────────────────────────────────────────────────
    #  TTK STYLES
    # ─────────────────────────────────────────────────────
    def _build_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")

        c = self.COLORS

        # Treeview
        style.configure("Treeview",
                        background=c["card"],
                        foreground=c["text"],
                        fieldbackground=c["card"],
                        borderwidth=0,
                        rowheight=32,
                        font=("Segoe UI", 10))
        style.configure("Treeview.Heading",
                        background=c["header_bg"],
                        foreground=c["header_fg"],
                        font=("Segoe UI", 10, "bold"),
                        relief="flat",
                        padding=(8, 6))
        style.map("Treeview",
                  background=[("selected", c["select"])],
                  foreground=[("selected", c["text"])])
        style.map("Treeview.Heading",
                  background=[("active", c["accent"])])

        # Buttons
        style.configure("Accent.TButton",
                        background=c["accent"],
                        foreground="white",
                        font=("Segoe UI", 10, "bold"),
                        padding=(14, 8),
                        relief="flat",
                        borderwidth=0)
        style.map("Accent.TButton",
                  background=[("active", c["accent_dark"]),
                               ("pressed", c["accent_dark"])])

        style.configure("Success.TButton",
                        background=c["success"],
                        foreground="white",
                        font=("Segoe UI", 10, "bold"),
                        padding=(14, 8),
                        relief="flat",
                        borderwidth=0)
        style.map("Success.TButton",
                  background=[("active", "#059669"), ("pressed", "#059669")])

        style.configure("Danger.TButton",
                        background=c["danger"],
                        foreground="white",
                        font=("Segoe UI", 10, "bold"),
                        padding=(14, 8),
                        relief="flat",
                        borderwidth=0)
        style.map("Danger.TButton",
                  background=[("active", "#DC2626"), ("pressed", "#DC2626")])

        style.configure("Warning.TButton",
                        background=c["warning"],
                        foreground="white",
                        font=("Segoe UI", 10, "bold"),
                        padding=(14, 8),
                        relief="flat",
                        borderwidth=0)
        style.map("Warning.TButton",
                  background=[("active", "#D97706"), ("pressed", "#D97706")])

        style.configure("Ghost.TButton",
                        background=c["bg"],
                        foreground=c["text_light"],
                        font=("Segoe UI", 9),
                        padding=(10, 6),
                        relief="flat",
                        borderwidth=1)

        # Combobox
        style.configure("TCombobox",
                        fieldbackground=c["card"],
                        background=c["card"],
                        foreground=c["text"],
                        padding=(6, 4))

        # Entry
        style.configure("TEntry",
                        fieldbackground=c["card"],
                        foreground=c["text"],
                        padding=(6, 4))

        # Separator
        style.configure("TSeparator", background=c["border"])

    # ─────────────────────────────────────────────────────
    #  MAIN UI LAYOUT
    # ─────────────────────────────────────────────────────
    def _build_ui(self):
        c = self.COLORS

        # ── Top header bar ────────────────────────────────
        header = tk.Frame(self.root, bg=c["header_bg"], height=60)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        tk.Label(header, text="💰  Expense Tracker",
                 bg=c["header_bg"], fg="white",
                 font=("Segoe UI", 18, "bold")).pack(side="left", padx=20,
                                                     pady=10)

        self.lbl_total_header = tk.Label(
            header, text="Total: ₹0.00",
            bg=c["header_bg"], fg="#93C5FD",
            font=("Segoe UI", 13, "bold")
        )
        self.lbl_total_header.pack(side="right", padx=24)

        # ── Main content area ─────────────────────────────
        content = tk.Frame(self.root, bg=c["bg"])
        content.pack(fill="both", expand=True)

        # Left panel — form + summary
        left = tk.Frame(content, bg=c["bg"], width=370)
        left.pack(side="left", fill="y", padx=(16, 8), pady=16)
        left.pack_propagate(False)

        # Right panel — search + table
        right = tk.Frame(content, bg=c["bg"])
        right.pack(side="left", fill="both", expand=True, padx=(0, 16), pady=16)

        self._build_form(left)
        self._build_summary(left)
        self._build_search(right)
        self._build_table(right)
        self._build_action_bar(right)

    # ─────────────────────────────────────────────────────
    #  FORM PANEL
    # ─────────────────────────────────────────────────────
    def _build_form(self, parent):
        c = self.COLORS

        card = tk.Frame(parent, bg=c["card"],
                        relief="flat", bd=1,
                        highlightthickness=1,
                        highlightbackground=c["border"])
        card.pack(fill="x", pady=(0, 12))

        # Card header
        hdr = tk.Frame(card, bg=c["accent"])
        hdr.pack(fill="x")
        self.form_title_var = tk.StringVar(value="➕  Add New Expense")
        tk.Label(hdr, textvariable=self.form_title_var,
                 bg=c["accent"], fg="white",
                 font=("Segoe UI", 11, "bold")).pack(side="left", padx=14, pady=10)

        body = tk.Frame(card, bg=c["card"], padx=14, pady=12)
        body.pack(fill="x")

        def labeled(frame, text, row):
            tk.Label(frame, text=text, bg=c["card"], fg=c["text_light"],
                     font=("Segoe UI", 9)).grid(row=row, column=0,
                                                 sticky="w", pady=(6, 2))

        # Date
        labeled(body, "Date (YYYY-MM-DD) *", 0)
        self.entry_date = tk.Entry(body, font=("Segoe UI", 10),
                                   bg=c["card"], fg=c["text"],
                                   relief="solid", bd=1,
                                   highlightthickness=1,
                                   highlightbackground=c["border"])
        self.entry_date.grid(row=1, column=0, sticky="ew", ipady=6)
        self.entry_date.insert(0, str(date.today()))

        # Category
        labeled(body, "Category *", 2)
        self.combo_cat = ttk.Combobox(body, values=CATEGORIES,
                                      state="readonly",
                                      font=("Segoe UI", 10))
        self.combo_cat.grid(row=3, column=0, sticky="ew", ipady=4)
        self.combo_cat.set(CATEGORIES[0])

        # Description
        labeled(body, "Description *", 4)
        self.entry_desc = tk.Entry(body, font=("Segoe UI", 10),
                                   bg=c["card"], fg=c["text"],
                                   relief="solid", bd=1,
                                   highlightthickness=1,
                                   highlightbackground=c["border"])
        self.entry_desc.grid(row=5, column=0, sticky="ew", ipady=6)

        # Amount
        labeled(body, "Amount (₹) *", 6)
        self.entry_amount = tk.Entry(body, font=("Segoe UI", 10),
                                     bg=c["card"], fg=c["text"],
                                     relief="solid", bd=1,
                                     highlightthickness=1,
                                     highlightbackground=c["border"])
        self.entry_amount.grid(row=7, column=0, sticky="ew", ipady=6)

        body.columnconfigure(0, weight=1)

        # Buttons row
        btn_frame = tk.Frame(card, bg=c["card"], padx=14, pady=10)
        btn_frame.pack(fill="x")

        self.btn_save = ttk.Button(btn_frame, text="💾  Save Expense",
                                   style="Accent.TButton",
                                   command=self.save_expense)
        self.btn_save.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.btn_cancel = ttk.Button(btn_frame, text="✕ Cancel",
                                     style="Ghost.TButton",
                                     command=self.clear_form)
        self.btn_cancel.pack(side="left")

    # ─────────────────────────────────────────────────────
    #  CATEGORY SUMMARY PANEL
    # ─────────────────────────────────────────────────────
    def _build_summary(self, parent):
        c = self.COLORS

        card = tk.Frame(parent, bg=c["card"],
                        relief="flat", bd=1,
                        highlightthickness=1,
                        highlightbackground=c["border"])
        card.pack(fill="both", expand=True)

        hdr = tk.Frame(card, bg=c["sidebar"])
        hdr.pack(fill="x")
        tk.Label(hdr, text="📊  Category Summary",
                 bg=c["sidebar"], fg="white",
                 font=("Segoe UI", 11, "bold")).pack(side="left", padx=14, pady=10)

        # Summary treeview
        cols = ("category", "total")
        self.summary_tree = ttk.Treeview(card, columns=cols,
                                          show="headings", height=10)
        self.summary_tree.heading("category", text="Category")
        self.summary_tree.heading("total",    text="Total (₹)")
        self.summary_tree.column("category", width=190, anchor="w")
        self.summary_tree.column("total",    width=110, anchor="e")

        sb = ttk.Scrollbar(card, orient="vertical",
                           command=self.summary_tree.yview)
        self.summary_tree.configure(yscrollcommand=sb.set)

        self.summary_tree.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=8)
        sb.pack(side="right", fill="y", pady=8)

        # Grand total
        self.lbl_grand_total = tk.Label(card, text="Grand Total: ₹0.00",
                                         bg=c["card"], fg=c["accent"],
                                         font=("Segoe UI", 11, "bold"))
        self.lbl_grand_total.pack(pady=(0, 10))

    # ─────────────────────────────────────────────────────
    #  SEARCH / FILTER BAR
    # ─────────────────────────────────────────────────────
    def _build_search(self, parent):
        c = self.COLORS

        bar = tk.Frame(parent, bg=c["card"],
                       relief="flat", bd=1,
                       highlightthickness=1,
                       highlightbackground=c["border"],
                       padx=12, pady=10)
        bar.pack(fill="x", pady=(0, 10))

        # Category filter
        tk.Label(bar, text="Category:", bg=c["card"], fg=c["text_light"],
                 font=("Segoe UI", 9)).grid(row=0, column=0, sticky="w", padx=(0, 4))
        self.filter_cat = ttk.Combobox(bar,
                                        values=["All Categories"] + CATEGORIES,
                                        state="readonly",
                                        width=18,
                                        font=("Segoe UI", 9))
        self.filter_cat.set("All Categories")
        self.filter_cat.grid(row=0, column=1, sticky="w", padx=(0, 12))

        # Date range
        tk.Label(bar, text="From:", bg=c["card"], fg=c["text_light"],
                 font=("Segoe UI", 9)).grid(row=0, column=2, sticky="w", padx=(0, 4))
        self.filter_from = tk.Entry(bar, width=12, font=("Segoe UI", 9),
                                    relief="solid", bd=1,
                                    highlightthickness=1,
                                    highlightbackground=c["border"])
        self.filter_from.grid(row=0, column=3, ipady=4, padx=(0, 8))

        tk.Label(bar, text="To:", bg=c["card"], fg=c["text_light"],
                 font=("Segoe UI", 9)).grid(row=0, column=4, sticky="w", padx=(0, 4))
        self.filter_to = tk.Entry(bar, width=12, font=("Segoe UI", 9),
                                  relief="solid", bd=1,
                                  highlightthickness=1,
                                  highlightbackground=c["border"])
        self.filter_to.grid(row=0, column=5, ipady=4, padx=(0, 12))

        # Keyword
        tk.Label(bar, text="Keyword:", bg=c["card"], fg=c["text_light"],
                 font=("Segoe UI", 9)).grid(row=0, column=6, sticky="w", padx=(0, 4))
        self.filter_kw = tk.Entry(bar, width=16, font=("Segoe UI", 9),
                                   relief="solid", bd=1,
                                   highlightthickness=1,
                                   highlightbackground=c["border"])
        self.filter_kw.grid(row=0, column=7, ipady=4, padx=(0, 10))

        ttk.Button(bar, text="🔍 Search", style="Accent.TButton",
                   command=self.search_expenses).grid(row=0, column=8, padx=(0, 6))
        ttk.Button(bar, text="↺ Reset", style="Ghost.TButton",
                   command=self.reset_search).grid(row=0, column=9)

    # ─────────────────────────────────────────────────────
    #  EXPENSES TABLE
    # ─────────────────────────────────────────────────────
    def _build_table(self, parent):
        c = self.COLORS

        frame = tk.Frame(parent, bg=c["bg"])
        frame.pack(fill="both", expand=True)

        cols = ("id", "date", "category", "description", "amount")
        self.tree = ttk.Treeview(frame, columns=cols,
                                  show="headings", selectmode="browse")

        headers = {
            "id":          ("#",          50,  "center"),
            "date":        ("Date",       110, "center"),
            "category":    ("Category",   150, "w"),
            "description": ("Description",320, "w"),
            "amount":      ("Amount (₹)", 120, "e"),
        }
        for col, (text, width, anchor) in headers.items():
            self.tree.heading(col, text=text,
                              command=lambda c_=col: self._sort_column(c_))
            self.tree.column(col, width=width, anchor=anchor, minwidth=40)

        # Alternating row colours
        self.tree.tag_configure("even", background=c["row_even"])
        self.tree.tag_configure("odd",  background=c["row_odd"])

        # Scrollbars
        vsb = ttk.Scrollbar(frame, orient="vertical",   command=self.tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>",          self._on_double_click)

        # Row count label
        self.lbl_count = tk.Label(parent, text="0 records",
                                   bg=self.COLORS["bg"],
                                   fg=self.COLORS["text_light"],
                                   font=("Segoe UI", 9))
        self.lbl_count.pack(anchor="w", pady=(4, 0))

    # ─────────────────────────────────────────────────────
    #  ACTION BUTTONS (edit / delete)
    # ─────────────────────────────────────────────────────
    def _build_action_bar(self, parent):
        bar = tk.Frame(parent, bg=self.COLORS["bg"])
        bar.pack(fill="x", pady=(6, 0))

        self.btn_edit = ttk.Button(bar, text="✏️  Edit Selected",
                                    style="Warning.TButton",
                                    command=self.load_for_edit)
        self.btn_edit.pack(side="left", padx=(0, 8))

        self.btn_delete = ttk.Button(bar, text="🗑  Delete Selected",
                                      style="Danger.TButton",
                                      command=self.delete_expense)
        self.btn_delete.pack(side="left")

        ttk.Button(bar, text="🔄 Refresh",
                   style="Ghost.TButton",
                   command=self.load_expenses).pack(side="right")

    # ══════════════════════════════════════════════════════
    #  DATA OPERATIONS
    # ══════════════════════════════════════════════════════

    def _populate_tree(self, rows):
        """Clear and refill the treeview with given rows."""
        self.tree.delete(*self.tree.get_children())
        for i, row in enumerate(rows):
            id_, date_val, cat, desc, amount = row
            tag = "even" if i % 2 == 0 else "odd"
            self.tree.insert("", "end",
                             values=(id_, str(date_val), cat, desc,
                                     f"₹{float(amount):,.2f}"),
                             tags=(tag,))
        self.lbl_count.config(text=f"{len(rows)} record{'s' if len(rows) != 1 else ''}")

    def load_expenses(self):
        """Fetch all expenses and display them."""
        try:
            rows = self.db.get_all_expenses()
            self._populate_tree(rows)
            self.update_summary()
        except MySQLError as e:
            messagebox.showerror("DB Error", str(e))

    def update_summary(self):
        """Refresh the category summary panel and totals."""
        try:
            total = self.db.get_total()
            self.lbl_grand_total.config(text=f"Grand Total: ₹{total:,.2f}")
            self.lbl_total_header.config(text=f"Total: ₹{total:,.2f}")

            self.summary_tree.delete(*self.summary_tree.get_children())
            for cat, amt in self.db.get_category_summary():
                self.summary_tree.insert("", "end",
                                          values=(cat, f"₹{float(amt):,.2f}"))
        except MySQLError as e:
            messagebox.showerror("DB Error", str(e))

    # ─────────────────────────────────────────────────────
    #  SAVE (add or update)
    # ─────────────────────────────────────────────────────
    def save_expense(self):
        data = self._get_form_data()
        if data is None:
            return

        date_val, category, description, amount = data

        try:
            if self.edit_mode and self.selected_id:
                self.db.update_expense(self.selected_id,
                                       date_val, category,
                                       description, amount)
                messagebox.showinfo("Success", "Expense updated successfully.")
            else:
                self.db.add_expense(date_val, category, description, amount)
                messagebox.showinfo("Success", "Expense added successfully.")
        except MySQLError as e:
            messagebox.showerror("DB Error", f"Could not save expense:\n{e}")
            return

        self.clear_form()
        self.load_expenses()

    # ─────────────────────────────────────────────────────
    #  DELETE
    # ─────────────────────────────────────────────────────
    def delete_expense(self):
        if not self.selected_id:
            messagebox.showwarning("No Selection", "Please select a row to delete.")
            return
        if not messagebox.askyesno("Confirm Delete",
                                    f"Delete expense ID {self.selected_id}?"):
            return
        try:
            self.db.delete_expense(self.selected_id)
        except MySQLError as e:
            messagebox.showerror("DB Error", str(e))
            return
        self.selected_id = None
        self.clear_form()
        self.load_expenses()

    # ─────────────────────────────────────────────────────
    #  EDIT
    # ─────────────────────────────────────────────────────
    def load_for_edit(self):
        """Populate the form with the selected row for editing."""
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a row to edit.")
            return

        values = self.tree.item(selection[0], "values")
        # values: (id, date, category, description, amount_str)
        self.selected_id = int(values[0])
        self.edit_mode   = True

        self.form_title_var.set("✏️  Edit Expense")

        self.entry_date.delete(0, tk.END)
        self.entry_date.insert(0, values[1])

        self.combo_cat.set(values[2])

        self.entry_desc.delete(0, tk.END)
        self.entry_desc.insert(0, values[3])

        # Strip currency symbol / commas before inserting
        amt = values[4].replace("₹", "").replace(",", "").strip()
        self.entry_amount.delete(0, tk.END)
        self.entry_amount.insert(0, amt)

        self.btn_save.config(text="💾  Update Expense")

    # ─────────────────────────────────────────────────────
    #  SEARCH
    # ─────────────────────────────────────────────────────
    def search_expenses(self):
        cat   = self.filter_cat.get()
        start = self.filter_from.get().strip() or None
        end   = self.filter_to.get().strip()   or None
        kw    = self.filter_kw.get().strip()   or None

        # Validate date inputs
        for label, val in (("From date", start), ("To date", end)):
            if val and not self._valid_date(val):
                messagebox.showerror("Invalid Date",
                                      f"{label} must be YYYY-MM-DD.")
                return

        try:
            rows = self.db.search_expenses(
                category=cat, start_date=start, end_date=end, keyword=kw
            )
            self._populate_tree(rows)
        except MySQLError as e:
            messagebox.showerror("DB Error", str(e))

    def reset_search(self):
        self.filter_cat.set("All Categories")
        self.filter_from.delete(0, tk.END)
        self.filter_to.delete(0, tk.END)
        self.filter_kw.delete(0, tk.END)
        self.load_expenses()

    # ─────────────────────────────────────────────────────
    #  FORM HELPERS
    # ─────────────────────────────────────────────────────
    def clear_form(self):
        """Reset the form to its default (add) state."""
        self.edit_mode   = False
        self.selected_id = None
        self.form_title_var.set("➕  Add New Expense")
        self.btn_save.config(text="💾  Save Expense")
        self.entry_date.delete(0, tk.END)
        self.entry_date.insert(0, str(date.today()))
        self.combo_cat.set(CATEGORIES[0])
        self.entry_desc.delete(0, tk.END)
        self.entry_amount.delete(0, tk.END)
        self.tree.selection_remove(self.tree.selection())

    def _get_form_data(self):
        """Validate and return form data, or None on error."""
        date_str    = self.entry_date.get().strip()
        category    = self.combo_cat.get().strip()
        description = self.entry_desc.get().strip()
        amount_str  = self.entry_amount.get().strip()

        # Required fields
        if not all([date_str, category, description, amount_str]):
            messagebox.showerror("Validation Error", "All fields are required.")
            return None

        # Date format
        if not self._valid_date(date_str):
            messagebox.showerror("Validation Error",
                                  "Date must be in YYYY-MM-DD format.")
            return None
        try:
            date_val = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            messagebox.showerror("Validation Error", "Invalid date value.")
            return None

        # Amount
        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Validation Error",
                                  "Amount must be a positive number.")
            return None

        # Description length
        if len(description) > 255:
            messagebox.showerror("Validation Error",
                                  "Description must be 255 characters or less.")
            return None

        return date_val, category, description, round(amount, 2)

    @staticmethod
    def _valid_date(s):
        return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", s))

    # ─────────────────────────────────────────────────────
    #  TREE EVENTS
    # ─────────────────────────────────────────────────────
    def _on_select(self, _event=None):
        selection = self.tree.selection()
        if selection:
            values = self.tree.item(selection[0], "values")
            self.selected_id = int(values[0]) if values else None

    def _on_double_click(self, _event=None):
        """Double-click a row to load it for editing."""
        self.load_for_edit()

    # ─────────────────────────────────────────────────────
    #  COLUMN SORT
    # ─────────────────────────────────────────────────────
    _sort_reverse = {}

    def _sort_column(self, col):
        rev = self._sort_reverse.get(col, False)
        items = [(self.tree.set(k, col), k)
                 for k in self.tree.get_children("")]
        try:
            items.sort(key=lambda t: float(
                t[0].replace("₹", "").replace(",", "")
            ), reverse=rev)
        except ValueError:
            items.sort(reverse=rev)

        for index, (_, k) in enumerate(items):
            self.tree.move(k, "", index)
            tag = "even" if index % 2 == 0 else "odd"
            self.tree.item(k, tags=(tag,))

        self._sort_reverse[col] = not rev

    # ─────────────────────────────────────────────────────
    #  CLEANUP
    # ─────────────────────────────────────────────────────
    def on_close(self):
        self.db.close()
        self.root.destroy()


# ══════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════
def main():
    root = tk.Tk()
    app = ExpenseTrackerApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
