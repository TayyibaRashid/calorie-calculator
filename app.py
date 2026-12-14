import json
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from groq import Groq

MODEL = "openai/gpt-oss-120b"
MEALS = ["Breakfast", "Lunch", "Dinner", "Snacks"]
ACTIVITY = {
    "Sedentary (little exercise)": 1.2,
    "Light (exercise 1-3 days a week)": 1.375,
    "Moderate (exercise 3-5 days a week)": 1.55,
    "Very active (exercise 6-7 days a week)": 1.725,
    "Extra active (physical job or hard training)": 1.9,
}
GOALS = {"Maintain": 0, "Gradual loss": -500, "Gradual gain": 300}
MINIMUM = {"Female": 1200, "Male": 1500}  # never suggest less than this

# Typical estimates: name | portion | grams | kcal | protein | carbs | fat
FOOD_TABLE = """
Roti (whole wheat)|1 medium|40|110|3.5|22|1
Chapati with ghee|1 medium|45|145|3.5|22|5
Tandoori roti|1 piece|90|240|8|48|1.5
Naan (plain)|1 piece|100|290|9|50|6
Paratha (plain)|1 medium|80|260|5|36|11
Aloo paratha|1 medium|120|320|7|45|12
Puri|1 piece|30|110|2|12|6
Double roti (white bread)|1 slice|30|80|2.5|15|1
Rusk|1 piece|15|60|1.5|11|1.5
Chawal (boiled rice)|1 cup|160|205|4|45|0.5
Chicken biryani|1 plate|350|590|28|70|22
Beef biryani|1 plate|350|650|30|70|27
Chicken pulao|1 plate|300|480|22|62|15
Matar pulao|1 plate|250|380|8|62|11
Khichdi|1 cup|200|240|8|40|5
Daal masoor|1 katori|180|160|9|21|4.5
Daal chana|1 katori|180|220|11|28|7
Daal mash|1 katori|180|230|12|25|9
Daal moong|1 katori|180|150|9|20|4
Chana (chickpea) salan|1 katori|180|260|11|32|10
Lobia curry|1 katori|180|220|11|31|6
Chicken salan|1 katori|200|290|25|7|18
Chicken karahi|1 katori|200|360|28|8|24
Beef salan|1 katori|200|340|27|7|23
Mutton salan|1 katori|200|360|26|6|26
Nihari|1 bowl|250|425|30|12|29
Haleem|1 bowl|250|380|24|38|15
Keema (beef mince)|1 katori|150|320|22|7|23
Fish fry|1 piece|100|220|20|6|13
Chicken tikka (leg)|1 piece|150|260|33|3|13
Seekh kebab|1 piece|60|150|11|3|10
Shami kebab|1 piece|60|140|9|9|8
Egg (boiled)|1 large|50|75|6.5|0.5|5
Omelette (2 eggs)|1 serving|120|220|13|3|17
Aloo sabzi|1 katori|150|180|3|25|8
Mixed sabzi|1 katori|150|130|3|14|7
Bhindi|1 katori|150|150|3|12|10
Saag|1 katori|180|190|6|12|13
Dahi (whole milk yogurt)|1 katori|150|95|5|7|5
Raita|1 katori|120|75|4|6|4
Milk (whole)|1 glass|250|155|8|12|8
Lassi (sweet)|1 glass|250|220|7|34|6
Chai (milk and sugar)|1 cup|180|100|3|13|4
Chai (milk, no sugar)|1 cup|180|65|3|5|3.5
Samosa (aloo)|1 piece|80|240|4|27|13
Pakora|4 pieces|80|250|6|22|15
Fruit chaat|1 katori|150|110|1.5|26|0.5
Banana|1 medium|118|105|1.3|27|0.4
Apple|1 medium|180|95|0.5|25|0.3
Mango|1 cup slices|165|100|1.4|25|0.6
Dates (khajoor)|2 pieces|20|55|0.5|15|0
Almonds|10 pieces|12|70|2.5|2.5|6
Kheer|1 katori|150|230|6|34|8
Gulab jamun|1 piece|50|175|2.5|27|6.5
Jalebi|2 pieces|50|190|1.5|35|5
Salad (kachumber)|1 katori|120|30|1|6|0.2
"""


def load_foods():
    foods = {}
    for line in FOOD_TABLE.strip().splitlines():
        name, portion, *numbers = line.split("|")
        grams, kcal, protein, carbs, fat = map(float, numbers)
        foods[name] = dict(portion=portion, grams=grams, kcal=kcal,
                           protein=protein, carbs=carbs, fat=fat)
    return foods


# ---------- Saving data in the user's own browser ----------
browser_storage = st.components.v2.component(
    "browser_storage",
    html="<span></span>",
    js="""
    export default function({ data, setStateValue }) {
        const KEY = "desi-calorie-tracker";
        if (data.save === null) {
            setStateValue("stored", window.localStorage.getItem(KEY) || "");
        } else {
            window.localStorage.setItem(KEY, data.save);
        }
    }
    """,
)


def empty_data():
    return {"profile": None, "log": [], "custom": {}}


def read_data(text):
    """Turn saved text into data. Raises an error if it is not a valid backup."""
    data = json.loads(text)
    if not isinstance(data["log"], list) or not isinstance(data["custom"], dict):
        raise ValueError("Not a tracker backup")
    data["profile"]
    for item in data["log"]:
        item["id"], item["date"], item["meal"], item["food"], item["portion"]
        for field in ("servings", "grams", "kcal", "protein", "carbs", "fat"):
            float(item[field])
    for food in data["custom"].values():
        food["portion"]
        for field in ("grams", "kcal", "protein", "carbs", "fat"):
            float(food[field])
    return data


# ---------- Calculations ----------
def daily_target(p):
    base = 10 * p["weight"] + 6.25 * p["height"] - 5 * p["age"]
    bmr = base + (5 if p["sex"] == "Male" else -161)
    tdee = bmr * ACTIVITY[p["activity"]]
    bmi = p["weight"] / (p["height"] / 100) ** 2
    goal = p["goal"]
    if goal == "Gradual loss" and bmi < 18.5:
        goal = "Maintain"
    wanted = tdee + GOALS[goal]
    target = max(wanted, MINIMUM[p["sex"]])
    return dict(bmr=bmr, tdee=tdee, bmi=bmi, goal=goal,
                wanted=wanted, target=round(target))


def macro_targets(kcal):
    # 20% protein, 50% carbs, 30% fat. Protein and carbs: 4 kcal/g, fat: 9 kcal/g
    return {"protein": kcal * 0.20 / 4, "carbs": kcal * 0.50 / 4, "fat": kcal * 0.30 / 9}


def totals(items):
    return {k: sum(i[k] * i["servings"] for i in items)
            for k in ("kcal", "protein", "carbs", "fat")}


def can_have_target(p):
    return p is not None and p["age"] >= 18 and not p["pregnant"]


# ---------- Page ----------
st.set_page_config(page_title="Desi Calorie Tracker", page_icon="🍛")
st.markdown("""
<style>
.stButton button, .stDownloadButton button, .stFormSubmitButton button {
    min-height: 3.2rem; width: 100%; border-radius: 14px; font-weight: 600;
}
[data-testid="stMetric"] {
    border: 1px solid rgba(128,128,128,.3); border-radius: 16px; padding: 12px;
}
</style>
""", unsafe_allow_html=True)
st.title("🍛 Desi Calorie Tracker")
st.caption("Track your daily food in roti, katori, cup and plate.")

if "data" not in st.session_state:
    result = browser_storage(key="storage", data={"save": None},
                             on_stored_change=lambda: None)
    if result.stored is None:
        st.info("Loading your saved data...")
        st.stop()
    try:
        st.session_state.data = read_data(result.stored) if result.stored else empty_data()
    except Exception:
        st.error("Your saved data could not be read, so it has not been changed.")
        st.stop()
    st.rerun()  # so the storage component appears only once per run

data = st.session_state.data
foods = {**load_foods(), **data["custom"]}

zone = ZoneInfo(st.context.timezone or "Asia/Karachi")
today = datetime.now(zone).date()

api_key = st.sidebar.text_input("Groq API key (only for AI tips)", type="password")
day = st.sidebar.date_input("Day", value=today, max_value=today)
st.sidebar.caption("Light or dark mode: open the ⋮ menu, then Settings.")

tab_home, tab_log, tab_food, tab_profile = st.tabs(
    ["📊 Dashboard", "📝 Food log", "➕ My foods", "👤 Profile"])

# ---------- Profile ----------
with tab_profile:
    old = data["profile"] or {}
    age = st.number_input("Age (years)", 10, 100, int(old.get("age", 30)))
    sex = st.radio("Sex (used by the formula)", ["Female", "Male"],
                   index=["Female", "Male"].index(old.get("sex", "Female")), horizontal=True)
    pregnant = False
    if sex == "Female":
        pregnant = st.checkbox("I am pregnant or breastfeeding",
                               value=old.get("pregnant", False))

    height_unit = st.radio("Height unit", ["cm", "ft and in"], horizontal=True)
    saved_cm = float(old.get("height", 165.0))
    if height_unit == "cm":
        height = st.number_input("Height (cm)", 120.0, 230.0, saved_cm, 0.5)
    else:
        feet_now, inch_now = divmod(round(saved_cm / 2.54), 12)
        left, right = st.columns(2)
        feet = left.number_input("Feet", 4, 7, min(max(feet_now, 4), 7))
        inches = right.number_input("Inches", 0, 11, inch_now)
        height = (feet * 12 + inches) * 2.54

    weight_unit = st.radio("Weight unit", ["kg", "lb"], horizontal=True)
    saved_kg = float(old.get("weight", 65.0))
    if weight_unit == "kg":
        weight = st.number_input("Weight (kg)", 30.0, 300.0, saved_kg, 0.5)
    else:
        pounds = st.number_input("Weight (lb)", 66.0, 660.0, round(saved_kg * 2.20462, 1), 1.0)
        weight = pounds / 2.20462

    activity = st.selectbox("Activity level", list(ACTIVITY),
                            index=list(ACTIVITY).index(old.get("activity", list(ACTIVITY)[0])))
    goal = st.selectbox("Goal", list(GOALS),
                        index=list(GOALS).index(old.get("goal", "Maintain")))

    if st.button("💾 Save profile", type="primary"):
        data["profile"] = dict(age=age, sex=sex, pregnant=pregnant, height=height,
                               weight=weight, activity=activity, goal=goal)
        st.success("Profile saved.")

profile = data["profile"]

# ---------- Food log ----------
with tab_log:
    st.subheader(f"Add food for {day:%d %b}")
    meal = st.radio("Meal", MEALS, horizontal=True)
    name = st.selectbox("Food (type to search)", list(foods))
    servings = st.number_input("How many portions?", 0.25, 20.0, 1.0, 0.25)
    food = foods[name]
    st.info(f"{servings:g} × {food['portion']} = {food['grams'] * servings:.0f} g, "
            f"{food['kcal'] * servings:.0f} kcal | protein {food['protein'] * servings:.1f} g, "
            f"carbs {food['carbs'] * servings:.1f} g, fat {food['fat'] * servings:.1f} g")
    if st.button("➕ Add to log", type="primary"):
        data["log"].append(dict(food, id=uuid.uuid4().hex, date=day.isoformat(),
                                meal=meal, food=name, servings=servings))
        st.toast(f"Added {name}")

    for meal_name in MEALS:
        items = [i for i in data["log"]
                 if i["date"] == day.isoformat() and i["meal"] == meal_name]
        st.subheader(f"{meal_name}: {totals(items)['kcal']:.0f} kcal")
        for item in items:
            label = (f"{item['food']}: {item['servings']:g} × {item['portion']}, "
                     f"{item['kcal'] * item['servings']:.0f} kcal")
            with st.expander(label):
                key = item["id"]
                new_servings = st.number_input("Portions", 0.25, 20.0,
                                               float(item["servings"]), 0.25, key=f"s{key}")
                new_meal = st.selectbox("Meal", MEALS, index=MEALS.index(item["meal"]),
                                        key=f"m{key}")
                left, right = st.columns(2)
                if left.button("✏️ Save change", key=f"e{key}"):
                    item.update(servings=new_servings, meal=new_meal)
                    st.rerun()
                if right.button("🗑️ Delete", key=f"d{key}"):
                    data["log"].remove(item)
                    st.rerun()

# ---------- Custom foods ----------
with tab_food:
    st.subheader("Add your own food")
    st.caption("Enter the values for ONE portion, for example from a packet label.")
    with st.form("custom_food", clear_on_submit=True):
        new_name = st.text_input("Food name").strip()
        portion = st.text_input("Portion (for example: 1 katori)").strip()
        grams = st.number_input("Grams", 0.0, 2000.0, 100.0)
        kcal = st.number_input("Calories (kcal)", 0.0, 3000.0, 0.0)
        protein = st.number_input("Protein (g)", 0.0, 300.0, 0.0)
        carbs = st.number_input("Carbs (g)", 0.0, 500.0, 0.0)
        fat = st.number_input("Fat (g)", 0.0, 300.0, 0.0)
        if st.form_submit_button("Save food"):
            if not new_name or not portion:
                st.error("Please enter a name and a portion.")
            elif new_name.lower() in (n.lower() for n in foods):
                st.error("A food with this name already exists.")
            else:
                data["custom"][new_name] = dict(portion=portion, grams=grams, kcal=kcal,
                                                protein=protein, carbs=carbs, fat=fat)
                st.rerun()

    if data["custom"]:
        remove = st.selectbox("Your foods", list(data["custom"]))
        if st.button("Delete this food"):
            del data["custom"][remove]
            st.rerun()

    with st.expander("See the full food list"):
        st.dataframe(pd.DataFrame.from_dict(foods, orient="index"))

# ---------- Dashboard ----------
with tab_home:
    today_items = [i for i in data["log"] if i["date"] == day.isoformat()]
    eaten = totals(today_items)
    result = None

    if profile is None:
        st.info("Start in the 👤 Profile tab to get your daily target.")
        st.metric("Calories eaten", f"{eaten['kcal']:.0f} kcal")
    elif not can_have_target(profile):
        st.warning("This app does not set calorie targets for anyone under 18, or during "
                   "pregnancy or breastfeeding. A dietitian or doctor can give you advice "
                   "that fits your needs.")
        st.metric("Calories logged", f"{eaten['kcal']:.0f} kcal")
    else:
        result = daily_target(profile)
        target = result["target"]
        left = target - eaten["kcal"]
        a, b, c = st.columns(3)
        a.metric("Target", f"{target} kcal")
        b.metric("Eaten", f"{eaten['kcal']:.0f} kcal")
        c.metric("Remaining" if left >= 0 else "Above target", f"{abs(left):.0f} kcal")
        st.progress(min(eaten["kcal"] / target, 1.0))

        st.subheader("Macros")
        for macro, goal_grams in macro_targets(target).items():
            st.progress(min(eaten[macro] / goal_grams, 1.0),
                        text=f"{macro.title()}: {eaten[macro]:.0f} of {goal_grams:.0f} g")

        if result["goal"] != profile["goal"]:
            st.info("Your BMI is below 18.5, so the target is set to maintain. "
                    "Please speak with a doctor or dietitian.")
        if result["wanted"] < MINIMUM[profile["sex"]]:
            st.info(f"Your target was raised to the safe minimum of "
                    f"{MINIMUM[profile['sex']]} kcal. A dietitian can guide you further.")

        with st.expander("🧮 How your target is calculated"):
            sex_part = "+ 5" if profile["sex"] == "Male" else "- 161"
            factor = ACTIVITY[profile["activity"]]
            st.markdown(f"""
**1. Resting energy (Mifflin-St Jeor)**
10 × {profile['weight']:.1f} kg + 6.25 × {profile['height']:.1f} cm - 5 × {profile['age']} {sex_part} = **{result['bmr']:.0f} kcal**

**2. Daily use**
{result['bmr']:.0f} × {factor} (activity) = **{result['tdee']:.0f} kcal**

**3. Goal: {result['goal']}**
{result['tdee']:.0f} {GOALS[result['goal']]:+} = **{result['wanted']:.0f} kcal**

**4. Safety check**
The larger of {result['wanted']:.0f} and the minimum {MINIMUM[profile['sex']]} = **{target} kcal**

**Macros:** protein 20% (4 kcal per g), carbs 50% (4 kcal per g), fat 30% (9 kcal per g)
""")

    st.subheader("Last 7 days")
    week = [day - timedelta(days=n) for n in range(6, -1, -1)]
    trend = pd.DataFrame(
        {"Day": [d.isoformat() for d in week],
         "Calories": [round(totals([i for i in data["log"]
                                    if i["date"] == d.isoformat()])["kcal"]) for d in week]})
    st.bar_chart(trend, x="Day", y="Calories")
    if result:
        st.caption(f"Your current daily target is {result['target']} kcal. "
                   "Days with nothing logged show as zero.")

    if result and st.button("✨ Get AI meal ideas"):
        if not api_key:
            st.error("Paste your Groq API key in the sidebar first.")
        else:
            eaten_list = ", ".join(f"{i['servings']:g} x {i['food']}" for i in today_items)
            prompt = (
                f"Daily target: {result['target']} kcal. Eaten so far: {eaten['kcal']:.0f} kcal "
                f"({eaten_list or 'nothing yet'}). Suggest 3 simple, balanced Pakistani food "
                "ideas in household portions. Be kind and short. Never shame, never suggest "
                "skipping meals, fasting, compensating, or eating below the target. "
                "Do not give medical advice.")
            try:
                with st.spinner("Thinking..."):
                    reply = Groq(api_key=api_key).chat.completions.create(
                        model=MODEL, messages=[{"role": "user", "content": prompt}])
                st.markdown(reply.choices[0].message.content)
                st.caption("AI ideas can be wrong. Your totals come from the food log, not AI.")
            except Exception as error:
                st.error(f"Groq error: {error}")

    st.caption("Food values are estimates and vary with recipe and oil or ghee. "
               "This app is not medical advice.")

# ---------- Backup and restore ----------
with st.sidebar.expander("Backup and restore"):
    st.download_button("⬇️ Download backup", json.dumps(data),
                       "calorie_backup.json", "application/json")
    upload = st.file_uploader("Restore from a backup", type="json")
    if upload and st.button("Restore (replaces current data)"):
        try:
            st.session_state.data = read_data(upload.getvalue().decode("utf-8"))
            st.rerun()
        except Exception:
            st.error("This is not a valid backup file.")

# Keep this last, so every change above is saved
browser_storage(key="storage", data={"save": json.dumps(data)},
                on_stored_change=lambda: None)
