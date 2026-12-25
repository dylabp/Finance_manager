"""Full-fledged Diet, Nutrition, Macro, Hydration & Fasting engine (zero external deps)."""

from __future__ import annotations

import datetime as dt
import sqlite3
from typing import Any

MEAL_TYPES = ("breakfast", "lunch", "dinner", "snack", "drink")

DIET_STYLE_PRESETS: dict[str, dict[str, Any]] = {
    "balanced": {"label": "Balanced", "p_pct": 0.25, "c_pct": 0.45, "f_pct": 0.30, "desc": "25% Protein / 45% Carbs / 30% Fat"},
    "high_protein": {"label": "High Protein", "p_pct": 0.35, "c_pct": 0.35, "f_pct": 0.30, "desc": "35% Protein / 35% Carbs / 30% Fat"},
    "low_carb": {"label": "Low Carb", "p_pct": 0.35, "c_pct": 0.20, "f_pct": 0.45, "desc": "35% Protein / 20% Carbs / 45% Fat"},
    "keto": {"label": "Keto", "p_pct": 0.25, "c_pct": 0.05, "f_pct": 0.70, "desc": "25% Protein / 5% Carbs / 70% Fat"},
    "mediterranean": {"label": "Mediterranean", "p_pct": 0.20, "c_pct": 0.45, "f_pct": 0.35, "desc": "20% Protein / 45% Carbs / 35% Fat"},
    "vegetarian": {"label": "Vegetarian", "p_pct": 0.22, "c_pct": 0.50, "f_pct": 0.28, "desc": "22% Protein / 50% Carbs / 28% Fat"},
    "vegan": {"label": "Vegan", "p_pct": 0.20, "c_pct": 0.55, "f_pct": 0.25, "desc": "20% Protein / 55% Carbs / 25% Fat"},
    "custom": {"label": "Custom", "p_pct": 0.30, "c_pct": 0.40, "f_pct": 0.30, "desc": "Set your own custom gram targets"},
}

ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "athlete": 1.9,
}

# Built-in offline food catalog (60 everyday USDA-style staple items)
OFFLINE_FOOD_CATALOG: list[dict[str, Any]] = [
    {"name": "Egg (Large, whole)", "serving_size": "1 egg", "calories": 72, "protein_g": 6.3, "carbs_g": 0.4, "fat_g": 4.8, "fiber_g": 0, "sugar_g": 0.2, "sodium_mg": 71, "category": "protein"},
    {"name": "Egg Whites", "serving_size": "1 cup", "calories": 126, "protein_g": 26.5, "carbs_g": 1.8, "fat_g": 0.4, "fiber_g": 0, "sugar_g": 1.7, "sodium_mg": 403, "category": "protein"},
    {"name": "Chicken Breast (cooked)", "serving_size": "4 oz", "calories": 187, "protein_g": 35.2, "carbs_g": 0, "fat_g": 4.1, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 84, "category": "protein"},
    {"name": "Chicken Thigh (cooked, skinless)", "serving_size": "4 oz", "calories": 203, "protein_g": 28.0, "carbs_g": 0, "fat_g": 9.3, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 98, "category": "protein"},
    {"name": "Ground Beef 90/10 (cooked)", "serving_size": "4 oz", "calories": 243, "protein_g": 30.0, "carbs_g": 0, "fat_g": 13.0, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 75, "category": "protein"},
    {"name": "Ground Turkey 93/7 (cooked)", "serving_size": "4 oz", "calories": 170, "protein_g": 26.0, "carbs_g": 0, "fat_g": 7.0, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 95, "category": "protein"},
    {"name": "Salmon Fillet (cooked)", "serving_size": "4 oz", "calories": 234, "protein_g": 25.2, "carbs_g": 0, "fat_g": 14.0, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 68, "category": "protein"},
    {"name": "Tuna (canned in water)", "serving_size": "1 can (5 oz)", "calories": 120, "protein_g": 28.0, "carbs_g": 0, "fat_g": 1.0, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 320, "category": "protein"},
    {"name": "Shrimp (cooked)", "serving_size": "4 oz", "calories": 112, "protein_g": 24.0, "carbs_g": 0.2, "fat_g": 1.2, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 126, "category": "protein"},
    {"name": "Steak (Sirloin, cooked)", "serving_size": "4 oz", "calories": 207, "protein_g": 30.0, "carbs_g": 0, "fat_g": 9.0, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 62, "category": "protein"},
    {"name": "Pork Chop (lean, cooked)", "serving_size": "4 oz", "calories": 195, "protein_g": 29.0, "carbs_g": 0, "fat_g": 8.0, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 65, "category": "protein"},
    {"name": "Bacon (cooked)", "serving_size": "2 slices", "calories": 86, "protein_g": 6.0, "carbs_g": 0.2, "fat_g": 6.6, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 274, "category": "protein"},
    {"name": "Tofu (firm)", "serving_size": "4 oz", "calories": 94, "protein_g": 10.0, "carbs_g": 2.3, "fat_g": 5.3, "fiber_g": 1.0, "sugar_g": 0.5, "sodium_mg": 14, "category": "protein"},
    {"name": "Whey Protein Scoop", "serving_size": "1 scoop (30g)", "calories": 120, "protein_g": 24.0, "carbs_g": 3.0, "fat_g": 1.5, "fiber_g": 0.5, "sugar_g": 1.5, "sodium_mg": 130, "category": "protein"},
    {"name": "Greek Yogurt (plain, nonfat)", "serving_size": "1 cup (170g)", "calories": 100, "protein_g": 17.0, "carbs_g": 6.0, "fat_g": 0.7, "fiber_g": 0, "sugar_g": 4.0, "sodium_mg": 65, "category": "dairy"},
    {"name": "Cottage Cheese (2%)", "serving_size": "1/2 cup", "calories": 90, "protein_g": 12.0, "carbs_g": 4.0, "fat_g": 2.5, "fiber_g": 0, "sugar_g": 3.5, "sodium_mg": 350, "category": "dairy"},
    {"name": "Whole Milk", "serving_size": "1 cup", "calories": 149, "protein_g": 8.0, "carbs_g": 12.0, "fat_g": 8.0, "fiber_g": 0, "sugar_g": 12.0, "sodium_mg": 105, "category": "dairy"},
    {"name": "2% Milk", "serving_size": "1 cup", "calories": 122, "protein_g": 8.1, "carbs_g": 11.7, "fat_g": 4.8, "fiber_g": 0, "sugar_g": 12.0, "sodium_mg": 115, "category": "dairy"},
    {"name": "Almond Milk (unsweetened)", "serving_size": "1 cup", "calories": 30, "protein_g": 1.0, "carbs_g": 1.0, "fat_g": 2.5, "fiber_g": 1.0, "sugar_g": 0, "sodium_mg": 160, "category": "dairy"},
    {"name": "Cheddar Cheese", "serving_size": "1 oz", "calories": 114, "protein_g": 7.0, "carbs_g": 0.4, "fat_g": 9.4, "fiber_g": 0, "sugar_g": 0.1, "sodium_mg": 180, "category": "dairy"},
    {"name": "Mozzarella (part-skim)", "serving_size": "1 oz", "calories": 72, "protein_g": 7.0, "carbs_g": 0.8, "fat_g": 4.5, "fiber_g": 0, "sugar_g": 0.3, "sodium_mg": 175, "category": "dairy"},
    {"name": "Butter", "serving_size": "1 tbsp", "calories": 102, "protein_g": 0.1, "carbs_g": 0, "fat_g": 11.5, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 91, "category": "dairy"},
    {"name": "Oatmeal (dry oats)", "serving_size": "1/2 cup (40g)", "calories": 150, "protein_g": 5.0, "carbs_g": 27.0, "fat_g": 3.0, "fiber_g": 4.0, "sugar_g": 1.0, "sodium_mg": 0, "category": "grain"},
    {"name": "White Rice (cooked)", "serving_size": "1 cup", "calories": 205, "protein_g": 4.3, "carbs_g": 45.0, "fat_g": 0.4, "fiber_g": 0.6, "sugar_g": 0.1, "sodium_mg": 2, "category": "grain"},
    {"name": "Brown Rice (cooked)", "serving_size": "1 cup", "calories": 216, "protein_g": 5.0, "carbs_g": 45.0, "fat_g": 1.8, "fiber_g": 3.5, "sugar_g": 0.7, "sodium_mg": 10, "category": "grain"},
    {"name": "Quinoa (cooked)", "serving_size": "1 cup", "calories": 222, "protein_g": 8.1, "carbs_g": 39.4, "fat_g": 3.6, "fiber_g": 5.2, "sugar_g": 1.6, "sodium_mg": 13, "category": "grain"},
    {"name": "Whole Wheat Bread", "serving_size": "1 slice", "calories": 81, "protein_g": 4.0, "carbs_g": 14.0, "fat_g": 1.1, "fiber_g": 2.0, "sugar_g": 1.6, "sodium_mg": 144, "category": "grain"},
    {"name": "Sourdough Bread", "serving_size": "1 slice", "calories": 120, "protein_g": 4.5, "carbs_g": 23.0, "fat_g": 0.8, "fiber_g": 1.2, "sugar_g": 1.0, "sodium_mg": 220, "category": "grain"},
    {"name": "Flour Tortilla (large)", "serving_size": "1 tortilla", "calories": 140, "protein_g": 4.0, "carbs_g": 24.0, "fat_g": 3.5, "fiber_g": 1.0, "sugar_g": 1.0, "sodium_mg": 310, "category": "grain"},
    {"name": "Pasta (cooked)", "serving_size": "1 cup", "calories": 220, "protein_g": 8.1, "carbs_g": 43.0, "fat_g": 1.3, "fiber_g": 2.5, "sugar_g": 0.8, "sodium_mg": 1, "category": "grain"},
    {"name": "Sweet Potato (baked)", "serving_size": "1 medium", "calories": 103, "protein_g": 2.3, "carbs_g": 24.0, "fat_g": 0.2, "fiber_g": 3.8, "sugar_g": 7.4, "sodium_mg": 41, "category": "produce"},
    {"name": "Russet Potato (baked)", "serving_size": "1 medium", "calories": 168, "protein_g": 4.5, "carbs_g": 37.0, "fat_g": 0.2, "fiber_g": 4.0, "sugar_g": 1.7, "sodium_mg": 17, "category": "produce"},
    {"name": "Black Beans (cooked)", "serving_size": "1/2 cup", "calories": 114, "protein_g": 7.6, "carbs_g": 20.4, "fat_g": 0.5, "fiber_g": 7.5, "sugar_g": 0.3, "sodium_mg": 1, "category": "produce"},
    {"name": "Banana (medium)", "serving_size": "1 banana", "calories": 105, "protein_g": 1.3, "carbs_g": 27.0, "fat_g": 0.4, "fiber_g": 3.1, "sugar_g": 14.4, "sodium_mg": 1, "category": "produce"},
    {"name": "Apple (medium)", "serving_size": "1 apple", "calories": 95, "protein_g": 0.5, "carbs_g": 25.0, "fat_g": 0.3, "fiber_g": 4.4, "sugar_g": 19.0, "sodium_mg": 2, "category": "produce"},
    {"name": "Blueberries", "serving_size": "1 cup", "calories": 84, "protein_g": 1.1, "carbs_g": 21.4, "fat_g": 0.5, "fiber_g": 3.6, "sugar_g": 14.7, "sodium_mg": 1, "category": "produce"},
    {"name": "Strawberries", "serving_size": "1 cup", "calories": 49, "protein_g": 1.0, "carbs_g": 11.7, "fat_g": 0.5, "fiber_g": 3.0, "sugar_g": 7.4, "sodium_mg": 2, "category": "produce"},
    {"name": "Avocado", "serving_size": "1/2 medium", "calories": 120, "protein_g": 1.5, "carbs_g": 6.4, "fat_g": 11.0, "fiber_g": 5.0, "sugar_g": 0.5, "sodium_mg": 5, "category": "produce"},
    {"name": "Broccoli (steamed)", "serving_size": "1 cup", "calories": 55, "protein_g": 3.7, "carbs_g": 11.2, "fat_g": 0.6, "fiber_g": 5.1, "sugar_g": 2.2, "sodium_mg": 64, "category": "produce"},
    {"name": "Spinach (raw)", "serving_size": "2 cups", "calories": 14, "protein_g": 1.7, "carbs_g": 2.2, "fat_g": 0.2, "fiber_g": 1.3, "sugar_g": 0.3, "sodium_mg": 47, "category": "produce"},
    {"name": "Mixed Salad Greens", "serving_size": "2 cups", "calories": 20, "protein_g": 1.5, "carbs_g": 3.5, "fat_g": 0.2, "fiber_g": 1.5, "sugar_g": 1.0, "sodium_mg": 25, "category": "produce"},
    {"name": "Carrots (raw)", "serving_size": "1 cup", "calories": 52, "protein_g": 1.2, "carbs_g": 12.3, "fat_g": 0.3, "fiber_g": 3.6, "sugar_g": 6.1, "sodium_mg": 88, "category": "produce"},
    {"name": "Bell Pepper", "serving_size": "1 medium", "calories": 31, "protein_g": 1.0, "carbs_g": 7.0, "fat_g": 0.3, "fiber_g": 2.5, "sugar_g": 4.2, "sodium_mg": 4, "category": "produce"},
    {"name": "Almonds", "serving_size": "1 oz (23 nuts)", "calories": 164, "protein_g": 6.0, "carbs_g": 6.1, "fat_g": 14.2, "fiber_g": 3.5, "sugar_g": 1.2, "sodium_mg": 0, "category": "snack"},
    {"name": "Peanut Butter", "serving_size": "2 tbsp", "calories": 188, "protein_g": 8.0, "carbs_g": 6.0, "fat_g": 16.0, "fiber_g": 1.9, "sugar_g": 3.0, "sodium_mg": 140, "category": "snack"},
    {"name": "Olive Oil", "serving_size": "1 tbsp", "calories": 119, "protein_g": 0, "carbs_g": 0, "fat_g": 13.5, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 0, "category": "snack"},
    {"name": "Hummus", "serving_size": "2 tbsp", "calories": 70, "protein_g": 2.0, "carbs_g": 4.0, "fat_g": 5.0, "fiber_g": 1.5, "sugar_g": 0.2, "sodium_mg": 120, "category": "snack"},
    {"name": "Protein Bar (standard)", "serving_size": "1 bar", "calories": 210, "protein_g": 20.0, "carbs_g": 22.0, "fat_g": 7.0, "fiber_g": 6.0, "sugar_g": 2.0, "sodium_mg": 240, "category": "snack"},
    {"name": "Dark Chocolate (70%)", "serving_size": "1 oz", "calories": 170, "protein_g": 2.2, "carbs_g": 13.0, "fat_g": 12.0, "fiber_g": 3.1, "sugar_g": 6.8, "sodium_mg": 6, "category": "snack"},
    {"name": "Granola", "serving_size": "1/2 cup", "calories": 200, "protein_g": 5.0, "carbs_g": 30.0, "fat_g": 7.0, "fiber_g": 3.0, "sugar_g": 10.0, "sodium_mg": 95, "category": "snack"},
    {"name": "Chicken Burrito Bowl", "serving_size": "1 bowl", "calories": 650, "protein_g": 46.0, "carbs_g": 62.0, "fat_g": 22.0, "fiber_g": 10.0, "sugar_g": 4.0, "sodium_mg": 1150, "category": "meal"},
    {"name": "Turkey Sandwich (wheat)", "serving_size": "1 sandwich", "calories": 380, "protein_g": 28.0, "carbs_g": 40.0, "fat_g": 12.0, "fiber_g": 5.0, "sugar_g": 5.0, "sodium_mg": 820, "category": "meal"},
    {"name": "Cheese Pizza Slice", "serving_size": "1 large slice", "calories": 285, "protein_g": 12.0, "carbs_g": 36.0, "fat_g": 10.0, "fiber_g": 2.5, "sugar_g": 3.8, "sodium_mg": 640, "category": "meal"},
    {"name": "Cheeseburger (fast food)", "serving_size": "1 burger", "calories": 313, "protein_g": 15.0, "carbs_g": 33.0, "fat_g": 14.0, "fiber_g": 2.0, "sugar_g": 7.0, "sodium_mg": 720, "category": "meal"},
    {"name": "Protein Shake (RTD)", "serving_size": "1 bottle (11 oz)", "calories": 160, "protein_g": 30.0, "carbs_g": 4.0, "fat_g": 3.0, "fiber_g": 1.0, "sugar_g": 1.0, "sodium_mg": 180, "category": "drink"},
    {"name": "Black Coffee", "serving_size": "12 oz", "calories": 5, "protein_g": 0.3, "carbs_g": 0, "fat_g": 0, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 5, "category": "drink"},
    {"name": "Latte (2% milk)", "serving_size": "12 oz", "calories": 150, "protein_g": 10.0, "carbs_g": 15.0, "fat_g": 6.0, "fiber_g": 0, "sugar_g": 14.0, "sodium_mg": 140, "category": "drink"},
    {"name": "Orange Juice", "serving_size": "8 oz", "calories": 112, "protein_g": 1.7, "carbs_g": 26.0, "fat_g": 0.5, "fiber_g": 0.5, "sugar_g": 21.0, "sodium_mg": 2, "category": "drink"},
    {"name": "Electrolyte Drink (zero sugar)", "serving_size": "16 oz", "calories": 10, "protein_g": 0, "carbs_g": 2.0, "fat_g": 0, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 380, "category": "drink"},
    {"name": "Water", "serving_size": "16 oz", "calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0, "fiber_g": 0, "sugar_g": 0, "sodium_mg": 0, "category": "drink"},
]


def _f(v: Any, default: float = 0.0) -> float:
    try:
        if v is None or v == "":
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def get_diet_goals(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM diet_goals WHERE id = 1").fetchone()
    if not row:
        conn.execute("INSERT OR IGNORE INTO diet_goals (id) VALUES (1)")
        conn.commit()
        row = conn.execute("SELECT * FROM diet_goals WHERE id = 1").fetchone()
    return dict(row) if row else {
        "id": 1,
        "daily_calories": 2000.0,
        "protein_g": 150.0,
        "carbs_g": 200.0,
        "fat_g": 65.0,
        "fiber_g": 30.0,
        "sugar_limit_g": 50.0,
        "sodium_limit_mg": 2300.0,
        "water_goal_oz": 80.0,
        "goal_mode": "maintain",
        "diet_style": "balanced",
        "fasting_enabled": 0,
        "fasting_window_hrs": 16.0,
    }


def save_diet_goals(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    cur = get_diet_goals(conn)
    cals = max(800.0, min(10000.0, _f(body.get("daily_calories"), cur["daily_calories"])))
    p_g = max(20.0, min(600.0, _f(body.get("protein_g"), cur["protein_g"])))
    c_g = max(0.0, min(1200.0, _f(body.get("carbs_g"), cur["carbs_g"])))
    f_g = max(15.0, min(400.0, _f(body.get("fat_g"), cur["fat_g"])))
    fib = max(0.0, min(150.0, _f(body.get("fiber_g"), cur["fiber_g"])))
    sug = max(0.0, min(300.0, _f(body.get("sugar_limit_g"), cur["sugar_limit_g"])))
    sod = max(500.0, min(10000.0, _f(body.get("sodium_limit_mg"), cur["sodium_limit_mg"])))
    wat = max(16.0, min(400.0, _f(body.get("water_goal_oz"), cur["water_goal_oz"])))
    gmode = str(body.get("goal_mode") or cur["goal_mode"]).strip().lower()
    if gmode not in ("maintain", "cut", "bulk", "recomp"):
        gmode = "maintain"
    dstyle = str(body.get("diet_style") or cur["diet_style"]).strip().lower()
    if dstyle not in DIET_STYLE_PRESETS:
        dstyle = "balanced"
    f_en = 1 if body.get("fasting_enabled") in (True, 1, "1", "true", "on") else (
        0 if "fasting_enabled" in body else int(cur.get("fasting_enabled") or 0)
    )
    f_win = max(8.0, min(72.0, _f(body.get("fasting_window_hrs"), cur.get("fasting_window_hrs") or 16.0)))
    conn.execute(
        """INSERT INTO diet_goals
           (id, daily_calories, protein_g, carbs_g, fat_g, fiber_g, sugar_limit_g, sodium_limit_mg,
            water_goal_oz, goal_mode, diet_style, fasting_enabled, fasting_window_hrs, updated_at)
           VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
           ON CONFLICT(id) DO UPDATE SET
            daily_calories=excluded.daily_calories, protein_g=excluded.protein_g,
            carbs_g=excluded.carbs_g, fat_g=excluded.fat_g, fiber_g=excluded.fiber_g,
            sugar_limit_g=excluded.sugar_limit_g, sodium_limit_mg=excluded.sodium_limit_mg,
            water_goal_oz=excluded.water_goal_oz, goal_mode=excluded.goal_mode,
            diet_style=excluded.diet_style, fasting_enabled=excluded.fasting_enabled,
            fasting_window_hrs=excluded.fasting_window_hrs, updated_at=datetime('now')""",
        (cals, p_g, c_g, f_g, fib, sug, sod, wat, gmode, dstyle, f_en, f_win),
    )
    conn.commit()
    return get_diet_goals(conn)


def calculate_diet_targets(
    weight_lbs: float,
    height_in: float,
    age: int,
    sex: str = "male",
    activity_level: str = "moderate",
    goal_mode: str = "maintain",
    diet_style: str = "balanced",
) -> dict[str, Any]:
    """Mifflin-St Jeor BMR/TDEE & macro calculator."""
    kg = max(30.0, min(300.0, float(weight_lbs or 170) * 0.45359237))
    cm = max(120.0, min(240.0, float(height_in or 69) * 2.54))
    yrs = max(14, min(100, int(age or 26)))
    s_adj = 5.0 if str(sex or "male").lower().startswith("m") else -161.0
    bmr = 10.0 * kg + 6.25 * cm - 5.0 * yrs + s_adj
    mult = ACTIVITY_MULTIPLIERS.get(str(activity_level or "moderate").lower(), 1.55)
    tdee = bmr * mult
    gm = str(goal_mode or "maintain").lower()
    if gm == "cut":
        target_cal = max(1200.0, tdee - 500.0)
    elif gm == "bulk":
        target_cal = tdee + 300.0
    elif gm == "recomp":
        target_cal = tdee - 150.0
    else:
        target_cal = tdee
    target_cal = round(target_cal / 10.0) * 10.0
    preset = DIET_STYLE_PRESETS.get(str(diet_style or "balanced").lower(), DIET_STYLE_PRESETS["balanced"])
    protein_g = round((target_cal * preset["p_pct"]) / 4.0)
    carbs_g = round((target_cal * preset["c_pct"]) / 4.0)
    fat_g = round((target_cal * preset["f_pct"]) / 9.0)
    water_oz = round(max(64.0, float(weight_lbs or 170) * 0.5))
    return {
        "bmr": round(bmr),
        "tdee": round(tdee),
        "daily_calories": target_cal,
        "protein_g": protein_g,
        "carbs_g": carbs_g,
        "fat_g": fat_g,
        "fiber_g": round(max(25.0, target_cal / 1000.0 * 14.0)),
        "water_goal_oz": water_oz,
        "goal_mode": gm if gm in ("maintain", "cut", "bulk", "recomp") else "maintain",
        "diet_style": diet_style if diet_style in DIET_STYLE_PRESETS else "balanced",
    }


def upsert_diet_entry(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    name = str(body.get("name") or "").strip()[:140]
    if not name:
        raise ValueError("Food / meal name is required.")
    today_s = dt.date.today().isoformat()
    d_str = str(body.get("date") or today_s).strip()[:10]
    t_str = str(body.get("time") or dt.datetime.now().strftime("%H:%M")).strip()[:8]
    mtype = str(body.get("meal_type") or "breakfast").strip().lower()
    if mtype not in MEAL_TYPES:
        mtype = "snack"
    servings = max(0.05, min(50.0, _f(body.get("servings"), 1.0)))
    unit = str(body.get("serving_unit") or "serving").strip()[:32]
    vals = (
        d_str,
        t_str,
        mtype,
        name,
        str(body.get("brand") or "").strip()[:80],
        servings,
        unit,
        max(0.0, round(_f(body.get("calories")), 1)),
        max(0.0, round(_f(body.get("protein_g")), 1)),
        max(0.0, round(_f(body.get("carbs_g")), 1)),
        max(0.0, round(_f(body.get("fat_g")), 1)),
        max(0.0, round(_f(body.get("fiber_g")), 1)),
        max(0.0, round(_f(body.get("sugar_g")), 1)),
        max(0.0, round(_f(body.get("sodium_mg")), 1)),
        max(0.0, round(_f(body.get("water_oz")), 1)),
        str(body.get("mood_after") or "").strip()[:40],
        str(body.get("notes") or "").strip()[:500],
        1 if body.get("is_favorite") in (True, 1, "1", "true", "on") else 0,
    )
    eid = body.get("id")
    if eid:
        conn.execute(
            """UPDATE diet_entries SET
               date=?, time=?, meal_type=?, name=?, brand=?, servings=?, serving_unit=?,
               calories=?, protein_g=?, carbs_g=?, fat_g=?, fiber_g=?, sugar_g=?, sodium_mg=?,
               water_oz=?, mood_after=?, notes=?, is_favorite=?
               WHERE id=?""",
            (*vals, int(eid)),
        )
        row_id = int(eid)
    else:
        cur = conn.execute(
            """INSERT INTO diet_entries
               (date, time, meal_type, name, brand, servings, serving_unit,
                calories, protein_g, carbs_g, fat_g, fiber_g, sugar_g, sodium_mg,
                water_oz, mood_after, notes, is_favorite)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            vals,
        )
        row_id = int(cur.lastrowid)
        if body.get("save_to_library") in (True, 1, "1", "true", "on"):
            scale = 1.0 / servings if servings > 0 else 1.0
            conn.execute(
                """INSERT INTO diet_foods
                   (name, brand, serving_size, calories, protein_g, carbs_g, fat_g, fiber_g, sugar_g, sodium_mg, category, is_favorite, use_count)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (
                    name, vals[4], f"1 {unit}",
                    round(vals[7] * scale, 1), round(vals[8] * scale, 1),
                    round(vals[9] * scale, 1), round(vals[10] * scale, 1),
                    round(vals[11] * scale, 1), round(vals[12] * scale, 1),
                    round(vals[13] * scale, 1),
                    "drink" if mtype == "drink" else ("snack" if mtype == "snack" else "meal"),
                    vals[17],
                ),
            )
    if body.get("food_id"):
        try:
            conn.execute("UPDATE diet_foods SET use_count = use_count + 1 WHERE id = ?", (int(body["food_id"]),))
        except Exception:
            pass
    conn.commit()
    return dict(conn.execute("SELECT * FROM diet_entries WHERE id = ?", (row_id,)).fetchone())


def copy_yesterday_meals(conn: sqlite3.Connection, target_date: str) -> int:
    try:
        d = dt.date.fromisoformat(target_date[:10])
    except ValueError:
        d = dt.date.today()
    prev = (d - dt.timedelta(days=1)).isoformat()
    rows = conn.execute("SELECT * FROM diet_entries WHERE date = ? ORDER BY id ASC", (prev,)).fetchall()
    added = 0
    for r in rows:
        rd = dict(r)
        conn.execute(
            """INSERT INTO diet_entries
               (date, time, meal_type, name, brand, servings, serving_unit,
                calories, protein_g, carbs_g, fat_g, fiber_g, sugar_g, sodium_mg,
                water_oz, mood_after, notes, is_favorite)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                d.isoformat(), rd.get("time") or "", rd.get("meal_type") or "snack",
                rd.get("name") or "", rd.get("brand") or "", rd.get("servings") or 1,
                rd.get("serving_unit") or "serving", rd.get("calories") or 0,
                rd.get("protein_g") or 0, rd.get("carbs_g") or 0, rd.get("fat_g") or 0,
                rd.get("fiber_g") or 0, rd.get("sugar_g") or 0, rd.get("sodium_mg") or 0,
                rd.get("water_oz") or 0, "", rd.get("notes") or "", rd.get("is_favorite") or 0,
            ),
        )
        added += 1
    conn.commit()
    return added


def upsert_diet_food(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    name = str(body.get("name") or "").strip()[:140]
    if not name:
        raise ValueError("Food name is required.")
    vals = (
        name,
        str(body.get("brand") or "").strip()[:80],
        str(body.get("serving_size") or "1 serving").strip()[:60],
        max(0.0, round(_f(body.get("calories")), 1)),
        max(0.0, round(_f(body.get("protein_g")), 1)),
        max(0.0, round(_f(body.get("carbs_g")), 1)),
        max(0.0, round(_f(body.get("fat_g")), 1)),
        max(0.0, round(_f(body.get("fiber_g")), 1)),
        max(0.0, round(_f(body.get("sugar_g")), 1)),
        max(0.0, round(_f(body.get("sodium_mg")), 1)),
        str(body.get("category") or "other").strip()[:40],
        str(body.get("barcode") or "").strip()[:60],
        str(body.get("notes") or "").strip()[:400],
        1 if body.get("is_favorite") in (True, 1, "1", "true", "on") else 0,
    )
    fid = body.get("id")
    if fid:
        conn.execute(
            """UPDATE diet_foods SET
               name=?, brand=?, serving_size=?, calories=?, protein_g=?, carbs_g=?, fat_g=?,
               fiber_g=?, sugar_g=?, sodium_mg=?, category=?, barcode=?, notes=?, is_favorite=?
               WHERE id=?""",
            (*vals, int(fid)),
        )
        row_id = int(fid)
    else:
        cur = conn.execute(
            """INSERT INTO diet_foods
               (name, brand, serving_size, calories, protein_g, carbs_g, fat_g,
                fiber_g, sugar_g, sodium_mg, category, barcode, notes, is_favorite)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            vals,
        )
        row_id = int(cur.lastrowid)
    conn.commit()
    return dict(conn.execute("SELECT * FROM diet_foods WHERE id = ?", (row_id,)).fetchone())


def start_fast(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    conn.execute("UPDATE diet_fasts SET status = 'cancelled', end_at = ? WHERE status = 'active'", (dt.datetime.now().isoformat(timespec="minutes"),))
    start_at = str(body.get("start_at") or dt.datetime.now().isoformat(timespec="minutes")).strip()[:19]
    target_h = max(1.0, min(168.0, _f(body.get("target_hours"), 16.0)))
    ftype = str(body.get("fast_type") or f"{int(target_h)}:{max(0, 24 - int(target_h))}").strip()[:24]
    cur = conn.execute(
        "INSERT INTO diet_fasts (start_at, target_hours, fast_type, status, notes) VALUES (?, ?, ?, 'active', ?)",
        (start_at, target_h, ftype, str(body.get("notes") or "").strip()[:300]),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM diet_fasts WHERE id = ?", (int(cur.lastrowid),)).fetchone())


def stop_fast(conn: sqlite3.Connection, fast_id: int, status: str = "completed") -> dict[str, Any]:
    st = "cancelled" if status == "cancelled" else "completed"
    now_iso = dt.datetime.now().isoformat(timespec="minutes")
    conn.execute("UPDATE diet_fasts SET status = ?, end_at = ? WHERE id = ?", (st, now_iso, int(fast_id)))
    conn.commit()
    r = conn.execute("SELECT * FROM diet_fasts WHERE id = ?", (int(fast_id),)).fetchone()
    if not r:
        raise ValueError("Fast not found.")
    return dict(r)


def sync_water_to_wellness(conn: sqlite3.Connection, date_str: str) -> dict[str, Any]:
    tot_oz = float(conn.execute("SELECT COALESCE(SUM(water_oz), 0) FROM diet_entries WHERE date = ?", (date_str,)).fetchone()[0] or 0)
    if tot_oz > 0:
        row = conn.execute("SELECT id FROM wellness_daily WHERE date = ?", (date_str,)).fetchone()
        if row:
            conn.execute("UPDATE wellness_daily SET water_oz = ? WHERE id = ?", (round(tot_oz), int(row["id"])))
        else:
            conn.execute("INSERT INTO wellness_daily (date, water_oz) VALUES (?, ?)", (date_str, round(tot_oz)))
        conn.commit()
    return {"ok": True, "date": date_str, "water_oz": round(tot_oz)}


def compute_diet_summary(conn: sqlite3.Connection, target_date: str | None = None) -> dict[str, Any]:
    today = dt.date.today()
    try:
        focus = dt.date.fromisoformat(str(target_date)[:10]) if target_date else today
    except ValueError:
        focus = today
    ds = focus.isoformat()

    goals = get_diet_goals(conn)
    entries = [dict(r) for r in conn.execute("SELECT * FROM diet_entries WHERE date = ? ORDER BY time ASC, id ASC", (ds,)).fetchall()]
    foods = [dict(r) for r in conn.execute("SELECT * FROM diet_foods ORDER BY is_favorite DESC, use_count DESC, name ASC").fetchall()]

    totals = {
        "calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0,
        "fiber_g": 0.0, "sugar_g": 0.0, "sodium_mg": 0.0, "water_oz": 0.0,
    }
    by_meal: dict[str, dict[str, Any]] = {
        m: {"meal_type": m, "items": [], "calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0}
        for m in MEAL_TYPES
    }
    for e in entries:
        for k in totals:
            totals[k] += _f(e.get(k))
        mt = e.get("meal_type") if e.get("meal_type") in by_meal else "snack"
        grp = by_meal[mt]
        grp["items"].append(e)
        grp["calories"] += _f(e.get("calories"))
        grp["protein_g"] += _f(e.get("protein_g"))
        grp["carbs_g"] += _f(e.get("carbs_g"))
        grp["fat_g"] += _f(e.get("fat_g"))
    for k in totals:
        totals[k] = round(totals[k], 1)
    for grp in by_meal.values():
        for mk in ("calories", "protein_g", "carbs_g", "fat_g"):
            grp[mk] = round(grp[mk], 1)

    p_kcal = totals["protein_g"] * 4.0
    c_kcal = totals["carbs_g"] * 4.0
    f_kcal = totals["fat_g"] * 9.0
    m_kcal_tot = p_kcal + c_kcal + f_kcal
    macro_split_pct = {
        "protein": round(p_kcal / m_kcal_tot * 100.0, 1) if m_kcal_tot > 0 else 0.0,
        "carbs": round(c_kcal / m_kcal_tot * 100.0, 1) if m_kcal_tot > 0 else 0.0,
        "fat": round(f_kcal / m_kcal_tot * 100.0, 1) if m_kcal_tot > 0 else 0.0,
    }

    # Cross-tie with Wellness (workout calories burned & weight & water)
    burned_kcal = 0.0
    well_weight = None
    well_water = 0.0
    try:
        burned_kcal = float(conn.execute("SELECT COALESCE(SUM(calories), 0) FROM wellness_workouts WHERE date = ?", (ds,)).fetchone()[0] or 0)
        wr = conn.execute("SELECT weight_lbs, water_oz FROM wellness_daily WHERE date = ?", (ds,)).fetchone()
        if wr:
            well_weight = wr["weight_lbs"]
            well_water = float(wr["water_oz"] or 0)
    except Exception:
        pass
    effective_water = max(totals["water_oz"], well_water)
    net_calories = round(totals["calories"] - burned_kcal, 1)
    remaining_calories = round(float(goals["daily_calories"]) - totals["calories"] + burned_kcal, 1)

    # 14-day series
    start_14 = (focus - dt.timedelta(days=13)).isoformat()
    raw_14 = conn.execute(
        """SELECT date, SUM(calories) cal, SUM(protein_g) p, SUM(carbs_g) c, SUM(fat_g) f, SUM(water_oz) w
           FROM diet_entries WHERE date >= ? AND date <= ? GROUP BY date""",
        (start_14, ds),
    ).fetchall()
    map_14 = {r["date"]: dict(r) for r in raw_14}
    trend_14: list[dict[str, Any]] = []
    for i in range(13, -1, -1):
        di = focus - dt.timedelta(days=i)
        dis = di.isoformat()
        rv = map_14.get(dis) or {}
        trend_14.append({
            "date": dis,
            "label": di.strftime("%m/%d"),
            "calories": round(_f(rv.get("cal")), 1),
            "protein_g": round(_f(rv.get("p")), 1),
            "carbs_g": round(_f(rv.get("c")), 1),
            "fat_g": round(_f(rv.get("f")), 1),
            "water_oz": round(_f(rv.get("w")), 1),
        })
    last7_logged = [x for x in trend_14[-7:] if x["calories"] > 0]
    avg_7d = {
        "calories": round(sum(x["calories"] for x in last7_logged) / len(last7_logged)) if last7_logged else 0,
        "protein_g": round(sum(x["protein_g"] for x in last7_logged) / len(last7_logged), 1) if last7_logged else 0,
        "carbs_g": round(sum(x["carbs_g"] for x in last7_logged) / len(last7_logged), 1) if last7_logged else 0,
        "fat_g": round(sum(x["fat_g"] for x in last7_logged) / len(last7_logged), 1) if last7_logged else 0,
        "logged_days": len(last7_logged),
    }

    # Consecutive logging streak
    logged_dates = {r[0] for r in conn.execute("SELECT DISTINCT date FROM diet_entries").fetchall()}
    streak = 0
    cur_d = today if today.isoformat() in logged_dates else (today - dt.timedelta(days=1))
    while cur_d.isoformat() in logged_dates:
        streak += 1
        cur_d -= dt.timedelta(days=1)

    top_foods = [
        dict(r)
        for r in conn.execute(
            """SELECT name, COUNT(*) count, ROUND(AVG(calories), 0) avg_cal, ROUND(AVG(protein_g), 1) avg_p
               FROM diet_entries WHERE meal_type != 'drink' OR calories > 0
               GROUP BY LOWER(name) ORDER BY count DESC, name ASC LIMIT 8"""
        ).fetchall()
    ]

    # Active & recent fasts
    fasts = [dict(r) for r in conn.execute("SELECT * FROM diet_fasts ORDER BY id DESC LIMIT 20").fetchall()]
    active_fast = next((f for f in fasts if f["status"] == "active"), None)
    if active_fast:
        try:
            st_dt = dt.datetime.fromisoformat(active_fast["start_at"])
            elapsed_mins = max(0, int((dt.datetime.now() - st_dt).total_seconds() // 60))
        except Exception:
            elapsed_mins = 0
        tgt_mins = max(60, int(float(active_fast["target_hours"] or 16) * 60))
        active_fast["elapsed_mins"] = elapsed_mins
        active_fast["target_mins"] = tgt_mins
        active_fast["remaining_mins"] = max(0, tgt_mins - elapsed_mins)
        active_fast["progress_pct"] = min(100.0, round(elapsed_mins / tgt_mins * 100.0, 1))

    return {
        "date": ds,
        "day_label": focus.strftime("%A, %B %d, %Y"),
        "is_today": ds == today.isoformat(),
        "goals": goals,
        "entries": entries,
        "by_meal": by_meal,
        "totals": totals,
        "effective_water_oz": round(effective_water, 1),
        "workout_calories_burned": round(burned_kcal, 1),
        "wellness_weight_lbs": well_weight,
        "net_calories": net_calories,
        "remaining_calories": remaining_calories,
        "macro_split_pct": macro_split_pct,
        "trend_14": trend_14,
        "avg_7d": avg_7d,
        "streak_days": streak,
        "top_foods": top_foods,
        "foods": foods,
        "catalog": OFFLINE_FOOD_CATALOG,
        "style_presets": DIET_STYLE_PRESETS,
        "active_fast": active_fast,
        "fast_history": [f for f in fasts if f["status"] != "active"],
    }
