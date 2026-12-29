"""Tiered starter Category & Auto-Rule packs for LifeLedger (Clean / Basic / Advanced / Max).

Used by the Start Fresh setup wizard and Settings → Workspace → Categories.
Zero external dependencies.
"""

from __future__ import annotations

from typing import Any

# Category tuple: (name, icon, color_hex, cat_group, is_fixed)
# Rule tuple:     (pattern, category, tx_type, is_tax_deductible, priority)

CLEAN_CATS = [
    ("Income", "💵", "#00c805", "income", 0),
    ("General", "🏷", "#64748b", "spending", 0),
    ("Transfer", "⇄", "#475569", "transfer", 0),
    ("Savings", "◎", "#22c55e", "savings", 0),
]

BASIC_CATS = [
    ("Groceries", "🛒", "#00c805", "spending", 0),
    ("Dining & Fast Food", "🍔", "#ff5000", "spending", 0),
    ("Gas & Fuel", "⛽", "#f5b942", "spending", 0),
    ("Rent & Housing", "🏠", "#ef4444", "bills", 1),
    ("Utilities & Internet", "💡", "#14b8a6", "bills", 1),
    ("Phone & Subscriptions", "📱", "#ec4899", "bills", 1),
    ("Shopping & Retail", "🛍", "#a78bfa", "spending", 0),
    ("Auto & Maintenance", "🚗", "#f59e0b", "bills", 1),
    ("Credit Card Payment", "💳", "#3b82f6", "debt", 1),
    ("Cash Advance", "💳", "#a855f7", "transfer", 0),
    ("Cash Advance Fees & Interest", "🏦", "#64748b", "bills", 0),
    ("Loan Payment", "🏦", "#6366f1", "debt", 1),
    ("Health & Medical", "♥", "#10b981", "bills", 1),
    ("Entertainment", "🎬", "#c084fc", "spending", 0),
    ("Savings", "◎", "#22c55e", "savings", 0),
    ("Investment", "↗", "#00c805", "savings", 0),
    ("Transfer", "⇄", "#64748b", "transfer", 0),
    ("Paycheck / Income", "💵", "#00c805", "income", 0),
    ("Other", "🏷", "#656f78", "other", 0),
    ("Coffee & Drinks", "☕", "#a16207", "spending", 0),
    ("Pets", "🐾", "#f472b6", "spending", 0),
]

BASIC_RULES = [
    ("walmart", "Groceries", "expense", 0, 80),
    ("kroger", "Groceries", "expense", 0, 85),
    ("aldi", "Groceries", "expense", 0, 85),
    ("costco", "Groceries", "expense", 0, 82),
    ("trader joe", "Groceries", "expense", 0, 85),
    ("safeway", "Groceries", "expense", 0, 85),
    ("mcdonald", "Dining & Fast Food", "expense", 0, 75),
    ("chipotle", "Dining & Fast Food", "expense", 0, 80),
    ("starbucks", "Dining & Fast Food", "expense", 0, 80),
    ("chick-fil-a", "Dining & Fast Food", "expense", 0, 80),
    ("shell", "Gas & Fuel", "expense", 1, 90),
    ("chevron", "Gas & Fuel", "expense", 1, 90),
    ("exxon", "Gas & Fuel", "expense", 1, 90),
    ("maverik", "Gas & Fuel", "expense", 1, 90),
    ("costco gas", "Gas & Fuel", "expense", 1, 92),
    ("love's", "Gas & Fuel", "expense", 1, 90),
    ("circle k", "Gas & Fuel", "expense", 1, 88),
    ("amazon", "Shopping & Retail", "expense", 0, 75),
    ("target", "Shopping & Retail", "expense", 0, 75),
    ("spotify", "Phone & Subscriptions", "expense", 0, 85),
    ("netflix", "Phone & Subscriptions", "expense", 0, 85),
    ("hulu", "Phone & Subscriptions", "expense", 0, 85),
    ("apple.com", "Phone & Subscriptions", "expense", 0, 80),
    ("t-mobile", "Phone & Subscriptions", "expense", 0, 85),
    ("verizon", "Phone & Subscriptions", "expense", 0, 85),
    ("at&t", "Phone & Subscriptions", "expense", 0, 85),
    ("autozone", "Auto & Maintenance", "expense", 1, 88),
    ("o'reilly", "Auto & Maintenance", "expense", 1, 88),
    ("jiffy lube", "Auto & Maintenance", "expense", 1, 88),
    ("comcast", "Utilities & Internet", "expense", 0, 86),
    ("xfinity", "Utilities & Internet", "expense", 0, 86),
    ("spectrum", "Utilities & Internet", "expense", 0, 86),
    ("robinhood", "Investment", "investment", 0, 85),
    ("fidelity", "Investment", "investment", 0, 85),
    ("vanguard", "Investment", "investment", 0, 85),
    ("schwab", "Investment", "investment", 0, 85),
    ("direct dep", "Paycheck / Income", "income", 0, 92),
    ("payroll", "Paycheck / Income", "income", 0, 92),
    ("dunkin", "Coffee & Drinks", "expense", 0, 82),
    ("panera", "Dining & Fast Food", "expense", 0, 80),
    ("petsmart", "Pets", "expense", 0, 85),
    ("chewy", "Pets", "expense", 0, 85),
]

ADVANCED_EXTRA_CATS = [
    ("Pay in 4 Installment", "◔", "#f97316", "debt", 1),
    ("Student Loan", "🎓", "#60a5fa", "debt", 1),
    ("Car Payment", "🚙", "#eab308", "debt", 1),
    ("Insurance", "🛡", "#0ea5e9", "bills", 1),
    ("Education", "📚", "#38bdf8", "bills", 1),
    ("401(k) & Retirement", "🏛", "#16a34a", "savings", 0),
    ("Spark Expense", "⚡", "#f59e0b", "spending", 0),
    ("Taxes & Fees", "§", "#94a3b8", "bills", 1),
    ("Walmart Spark", "⚡", "#22c55e", "income", 0),
    ("McDonald's Paycheck", "💵", "#00c805", "income", 0),
    ("Deposit", "↓", "#10b981", "income", 0),
    ("Refund", "↩", "#14b8a6", "income", 0),
    ("Other Income", "＋", "#84cc16", "income", 0),
    ("Coffee & Cafes", "☕", "#d97706", "spending", 0),
    ("Fitness & Gym", "🏋", "#10b981", "bills", 1),
]

ADVANCED_EXTRA_RULES = [
    ("spark", "Walmart Spark", "income", 0, 95),
    ("doordash", "Other Income", "income", 0, 82),
    ("uber eats", "Dining & Fast Food", "expense", 0, 82),
    ("klarna", "Pay in 4 Installment", "payment", 0, 95),
    ("afterpay", "Pay in 4 Installment", "payment", 0, 95),
    ("affirm", "Pay in 4 Installment", "payment", 0, 95),
    ("paypal pay in 4", "Pay in 4 Installment", "payment", 0, 95),
    ("zip ", "Pay in 4 Installment", "payment", 0, 90),
    ("sezzle", "Pay in 4 Installment", "payment", 0, 95),
    ("401k", "401(k) & Retirement", "investment", 0, 95),
    ("401(k)", "401(k) & Retirement", "investment", 0, 95),
    ("empower", "401(k) & Retirement", "investment", 0, 88),
    ("principal", "401(k) & Retirement", "investment", 0, 85),
    ("roth ira", "401(k) & Retirement", "investment", 0, 95),
    ("coinbase", "Investment", "investment", 0, 86),
    ("webull", "Investment", "investment", 0, 86),
    ("geico", "Insurance", "expense", 0, 92),
    ("state farm", "Insurance", "expense", 0, 92),
    ("progressive", "Insurance", "expense", 0, 92),
    ("allstate", "Insurance", "expense", 0, 92),
    ("usaa", "Insurance", "expense", 0, 90),
    ("lemonade", "Insurance", "expense", 0, 88),
    ("tuition", "Education", "expense", 1, 92),
    ("bursar", "Education", "expense", 1, 92),
    ("pearson", "Education", "expense", 1, 90),
    ("chegg", "Education", "expense", 1, 90),
    ("bookstore", "Education", "expense", 1, 86),
    ("nelnet", "Student Loan", "payment", 0, 94),
    ("mohela", "Student Loan", "payment", 0, 94),
    ("aidvantage", "Student Loan", "payment", 0, 94),
    ("sofi", "Student Loan", "payment", 0, 85),
    ("irs ", "Taxes & Fees", "expense", 0, 92),
    ("turbotax", "Taxes & Fees", "expense", 1, 88),
    ("freetaxusa", "Taxes & Fees", "expense", 1, 88),
    ("planet fitness", "Fitness & Gym", "expense", 0, 90),
    ("la fitness", "Fitness & Gym", "expense", 0, 90),
    ("anytime fitness", "Fitness & Gym", "expense", 0, 90),
    ("dutch bros", "Coffee & Cafes", "expense", 0, 88),
    ("dunkin", "Coffee & Cafes", "expense", 0, 86),
    ("caribou", "Coffee & Cafes", "expense", 0, 86),
    ("peet's", "Coffee & Cafes", "expense", 0, 86),
    ("cvs", "Health & Medical", "expense", 1, 86),
    ("walgreens", "Health & Medical", "expense", 1, 86),
    ("rite aid", "Health & Medical", "expense", 1, 86),
    ("mint mobile", "Phone & Subscriptions", "expense", 0, 88),
    ("disney+", "Phone & Subscriptions", "expense", 0, 86),
    ("max.com", "Phone & Subscriptions", "expense", 0, 86),
    ("youtube premium", "Phone & Subscriptions", "expense", 0, 86),
    ("icloud", "Phone & Subscriptions", "expense", 0, 84),
    ("google one", "Phone & Subscriptions", "expense", 0, 84),
    ("napa auto", "Auto & Maintenance", "expense", 1, 88),
    ("advance auto", "Auto & Maintenance", "expense", 1, 88),
    ("discount tire", "Auto & Maintenance", "expense", 1, 88),
    ("valvoline", "Auto & Maintenance", "expense", 1, 88),
    ("sam's club", "Groceries", "expense", 0, 84),
    ("winco", "Groceries", "expense", 0, 86),
    ("meijer", "Groceries", "expense", 0, 86),
    ("publix", "Groceries", "expense", 0, 86),
    ("heb ", "Groceries", "expense", 0, 86),
    ("whole foods", "Groceries", "expense", 0, 86),
    ("sprouts", "Groceries", "expense", 0, 86),
    ("best buy", "Shopping & Retail", "expense", 0, 82),
    ("home depot", "Shopping & Retail", "expense", 0, 80),
    ("lowe's", "Shopping & Retail", "expense", 0, 80),
    ("ikea", "Shopping & Retail", "expense", 0, 80),
    ("refund", "Refund", "income", 0, 88),
    ("cashback", "Refund", "income", 0, 88),
    ("dividend", "Other Income", "income", 0, 88),
    ("interest paid", "Other Income", "income", 0, 88),
    ("zelle", "Transfer", "transfer", 0, 75),
    ("venmo", "Transfer", "transfer", 0, 72),
]

MAX_EXTRA_CATS = [
    ("Fast Food", "🍟", "#f97316", "spending", 0),
    ("Restaurants & Bars", "🍽", "#ef4444", "spending", 0),
    ("Delivery & Takeout", "🥡", "#fb923c", "spending", 0),
    ("Electric & Power", "⚡", "#facc15", "bills", 1),
    ("Water & Trash", "💧", "#38bdf8", "bills", 1),
    ("Internet & Wi-Fi", "📶", "#06b6d4", "bills", 1),
    ("Streaming & TV", "📺", "#a855f7", "bills", 1),
    ("Software & Cloud", "☁", "#60a5fa", "bills", 1),
    ("Gaming & Digital", "🎮", "#8b5cf6", "spending", 0),
    ("Books & News", "📖", "#14b8a6", "spending", 0),
    ("Rideshare & Transit", "🚕", "#f59e0b", "spending", 0),
    ("Parking & Tolls", "🅿", "#94a3b8", "spending", 0),
    ("Car Wash & Detailing", "🚿", "#38bdf8", "spending", 0),
    ("Pharmacy & Rx", "💊", "#10b981", "bills", 1),
    ("Dental & Vision", "🦷", "#2dd4bf", "bills", 1),
    ("Home Supplies & Cleaning", "🧽", "#84cc16", "spending", 0),
    ("Clothing & Shoes", "👟", "#ec4899", "spending", 0),
    ("Personal Care & Hair", "✂", "#f472b6", "spending", 0),
    ("Pets & Vet", "🐾", "#f59e0b", "spending", 0),
    ("Gifts & Charity", "🎁", "#fb7185", "spending", 0),
    ("Travel & Lodging", "✈", "#0ea5e9", "spending", 0),
    ("Hobbies & Disc Golf", "◎", "#22c55e", "spending", 0),
    ("Crypto", "₿", "#f59e0b", "savings", 0),
    ("Bank Fees & Interest", "🏦", "#64748b", "bills", 1),
]

MAX_EXTRA_RULES = [
    ("taco bell", "Fast Food", "expense", 0, 86),
    ("wendy's", "Fast Food", "expense", 0, 86),
    ("burger king", "Fast Food", "expense", 0, 86),
    ("subway", "Fast Food", "expense", 0, 86),
    ("panda express", "Fast Food", "expense", 0, 86),
    ("in-n-out", "Fast Food", "expense", 0, 86),
    ("raising cane", "Fast Food", "expense", 0, 86),
    ("sonic drive", "Fast Food", "expense", 0, 86),
    ("popeyes", "Fast Food", "expense", 0, 86),
    ("kfc", "Fast Food", "expense", 0, 86),
    ("olive garden", "Restaurants & Bars", "expense", 0, 84),
    ("applebee", "Restaurants & Bars", "expense", 0, 84),
    ("chili's", "Restaurants & Bars", "expense", 0, 84),
    ("texas roadhouse", "Restaurants & Bars", "expense", 0, 84),
    ("buffalo wild", "Restaurants & Bars", "expense", 0, 84),
    ("grubhub", "Delivery & Takeout", "expense", 0, 88),
    ("instacart", "Delivery & Takeout", "expense", 0, 88),
    ("dominos", "Delivery & Takeout", "expense", 0, 86),
    ("domino's", "Delivery & Takeout", "expense", 0, 86),
    ("pizza hut", "Delivery & Takeout", "expense", 0, 86),
    ("steam", "Gaming & Digital", "expense", 0, 88),
    ("playstation", "Gaming & Digital", "expense", 0, 88),
    ("xbox", "Gaming & Digital", "expense", 0, 88),
    ("nintendo", "Gaming & Digital", "expense", 0, 88),
    ("epic games", "Gaming & Digital", "expense", 0, 88),
    ("github", "Software & Cloud", "expense", 1, 90),
    ("openai", "Software & Cloud", "expense", 1, 90),
    ("adobe", "Software & Cloud", "expense", 1, 90),
    ("microsoft", "Software & Cloud", "expense", 0, 84),
    ("cloudflare", "Software & Cloud", "expense", 1, 90),
    ("dropbox", "Software & Cloud", "expense", 0, 86),
    ("1password", "Software & Cloud", "expense", 0, 88),
    ("bitwarden", "Software & Cloud", "expense", 0, 88),
    ("peacock", "Streaming & TV", "expense", 0, 88),
    ("paramount+", "Streaming & TV", "expense", 0, 88),
    ("crunchyroll", "Streaming & TV", "expense", 0, 88),
    ("audible", "Books & News", "expense", 0, 88),
    ("barnes & noble", "Books & News", "expense", 0, 86),
    ("kindle", "Books & News", "expense", 0, 86),
    ("uber trip", "Rideshare & Transit", "expense", 0, 88),
    ("lyft", "Rideshare & Transit", "expense", 0, 88),
    ("parking", "Parking & Tolls", "expense", 0, 82),
    ("parkmobile", "Parking & Tolls", "expense", 0, 88),
    ("ezpass", "Parking & Tolls", "expense", 0, 88),
    ("car wash", "Car Wash & Detailing", "expense", 1, 86),
    ("mister car", "Car Wash & Detailing", "expense", 1, 86),
    ("club car wash", "Car Wash & Detailing", "expense", 1, 86),
    ("petco", "Pets & Vet", "expense", 0, 88),
    ("petsmart", "Pets & Vet", "expense", 0, 88),
    ("chewy", "Pets & Vet", "expense", 0, 88),
    ("airbnb", "Travel & Lodging", "expense", 0, 88),
    ("marriott", "Travel & Lodging", "expense", 0, 88),
    ("hilton", "Travel & Lodging", "expense", 0, 88),
    ("delta air", "Travel & Lodging", "expense", 0, 88),
    ("southwest air", "Travel & Lodging", "expense", 0, 88),
    ("united air", "Travel & Lodging", "expense", 0, 88),
    ("infinite discs", "Hobbies & Disc Golf", "expense", 0, 92),
    ("innova", "Hobbies & Disc Golf", "expense", 0, 90),
    ("discraft", "Hobbies & Disc Golf", "expense", 0, 90),
    ("otb discs", "Hobbies & Disc Golf", "expense", 0, 92),
    ("udisc", "Hobbies & Disc Golf", "expense", 0, 92),
    ("rei ", "Hobbies & Disc Golf", "expense", 0, 82),
    ("nike", "Clothing & Shoes", "expense", 0, 84),
    ("old navy", "Clothing & Shoes", "expense", 0, 84),
    ("tj maxx", "Clothing & Shoes", "expense", 0, 84),
    ("ross ", "Clothing & Shoes", "expense", 0, 84),
    ("great clips", "Personal Care & Hair", "expense", 0, 86),
    ("sephora", "Personal Care & Hair", "expense", 0, 86),
    ("ulta", "Personal Care & Hair", "expense", 0, 86),
    ("kraken", "Crypto", "investment", 0, 88),
    ("gemini", "Crypto", "investment", 0, 84),
    ("electric", "Electric & Power", "expense", 0, 84),
    ("xcel energy", "Electric & Power", "expense", 0, 88),
    ("duke energy", "Electric & Power", "expense", 0, 88),
    ("black hills", "Electric & Power", "expense", 0, 88),
    ("water dept", "Water & Trash", "expense", 0, 88),
    ("waste management", "Water & Trash", "expense", 0, 88),
    ("dental", "Dental & Vision", "expense", 1, 86),
    ("optometry", "Dental & Vision", "expense", 1, 86),
    ("warby parker", "Dental & Vision", "expense", 1, 88),
    ("overdraft", "Bank Fees & Interest", "expense", 0, 90),
    ("maintenance fee", "Bank Fees & Interest", "expense", 0, 90),
    ("atm fee", "Bank Fees & Interest", "expense", 0, 90),
    ("finance charge", "Bank Fees & Interest", "expense", 0, 90),
    ("gofundme", "Gifts & Charity", "expense", 1, 88),
    ("red cross", "Gifts & Charity", "expense", 1, 90),
    ("goodwill", "Gifts & Charity", "expense", 1, 82),
]

def _dedupe_cats(items):
    seen = set()
    out = []
    for it in items:
        if it[0].lower() not in seen:
            seen.add(it[0].lower())
            out.append(it)
    return out

def _dedupe_rules(items):
    seen = set()
    out = []
    for it in items:
        k = (it[0].lower(), it[1].lower())
        if k not in seen:
            seen.add(k)
            out.append(it)
    return out

CATEGORY_PACKS: dict[str, dict[str, Any]] = {
    "clean": {
        "id": "clean",
        "label": "Clean Slate",
        "desc": "Only 4 core categories & 0 auto-rules — build your own from scratch.",
        "categories": _dedupe_cats(CLEAN_CATS),
        "rules": [],
    },
    "basic": {
        "id": "basic",
        "label": "Basic",
        "desc": "Essential everyday categories & top merchant rules.",
        "categories": _dedupe_cats(BASIC_CATS),
        "rules": _dedupe_rules(BASIC_RULES),
    },
    "advanced": {
        "id": "advanced",
        "label": "Advanced (Recommended)",
        "desc": "Detailed categories incl. 401(k), Pay-in-4, Spark, insurance, school & loans.",
        "categories": _dedupe_cats(BASIC_CATS + ADVANCED_EXTRA_CATS),
        "rules": _dedupe_rules(BASIC_RULES + ADVANCED_EXTRA_RULES),
    },
    "max": {
        "id": "max",
        "label": "Max Power",
        "desc": "Maximum granularity: splits dining, utilities, software, health, travel, hobbies & 160+ rules.",
        "categories": _dedupe_cats(BASIC_CATS + ADVANCED_EXTRA_CATS + MAX_EXTRA_CATS),
        "rules": _dedupe_rules(BASIC_RULES + ADVANCED_EXTRA_RULES + MAX_EXTRA_RULES),
    },
}


def apply_category_pack(conn, pack_id: str, replace: bool = False) -> dict[str, Any]:
    pid = (pack_id or "advanced").strip().lower()
    if pid not in CATEGORY_PACKS:
        raise ValueError(f"Unknown category pack '{pid}'. Choose clean, basic, advanced, or max.")
    pack = CATEGORY_PACKS[pid]

    if replace:
        conn.execute("DELETE FROM category_rules")
        conn.execute("DELETE FROM categories")

    existing_cats = {r["name"].lower() for r in conn.execute("SELECT name FROM categories").fetchall()}
    added_cats = 0
    for name, icon, color, grp, is_fix in pack["categories"]:
        if name.lower() not in existing_cats:
            conn.execute(
                """INSERT OR IGNORE INTO categories (name, icon, color_hex, cat_group, is_fixed, is_system)
                   VALUES (?, ?, ?, ?, ?, 1)""",
                (name, icon, color, grp, is_fix),
            )
            existing_cats.add(name.lower())
            added_cats += 1

    existing_rules = {
        (r["pattern"].lower(), r["category"].lower())
        for r in conn.execute("SELECT pattern, category FROM category_rules").fetchall()
    }
    added_rules = 0
    for pat, cat, ttype, ded, prio in pack["rules"]:
        key = (pat.lower(), cat.lower())
        if key not in existing_rules:
            conn.execute(
                """INSERT INTO category_rules (pattern, category, tx_type, is_tax_deductible, priority)
                   VALUES (?, ?, ?, ?, ?)""",
                (pat, cat, ttype, ded, prio),
            )
            existing_rules.add(key)
            added_rules += 1

    return {
        "ok": True,
        "pack_id": pid,
        "label": pack["label"],
        "added_categories": added_cats,
        "added_rules": added_rules,
        "total_categories": len(existing_cats),
        "total_rules": len(existing_rules),
    }


def list_category_packs() -> list[dict[str, Any]]:
    return [
        {
            "id": p["id"],
            "label": p["label"],
            "desc": p["desc"],
            "category_count": len(p["categories"]),
            "rule_count": len(p["rules"]),
        }
        for p in CATEGORY_PACKS.values()
    ]
