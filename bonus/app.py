"""Streamlit companion for the synthetic Price Desk."""
from decimal import Decimal
from pathlib import Path
import sys
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT/"scripts", ROOT):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import ask_advisor
from bonus import mysql_store
from bonus.pricing import project

def fetch_live():
    try:
        secrets = dict(st.secrets)
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        secrets = {}
    return mysql_store.load_dashboard(mysql_store.config(secrets))

@st.cache_data(ttl=60, show_spinner=False)
def fetch_cached():
    """The dashboard payload and its MySQL row count, or the verified local payload and None, as on the Advisor page."""
    try:
        return fetch_live()
    except Exception:
        return ask_advisor.load_local()[0], None

def reset():
    for p in st.session_state["products"]:
        st.session_state["on-"+p["code"]] = False
        st.session_state["price-"+p["code"]] = float(p["price"])

st.set_page_config(page_title="Meridian Foam Co. Price Desk", layout="wide")
st.title("Meridian Foam Co. Price Desk")
try:
    data, count = fetch_cached()
except Exception:
    st.error("The active synthetic export could not be verified against its run log and raw file, so no prices "
             "are shown. Run the refresh again.")
    st.stop()
if count is None:
    st.warning("Showing the local file. The class database is not connected.")

st.caption(f"Forecast {data['forecastMonth']} | Sales through {data['asOf']} | "
           + (f"MySQL synthetic rows: {count:,}" if count is not None else "Synthetic data from the local file"))
st.session_state["products"] = data["products"]
totals = st.container()
st.button("Reset prices", on_click=reset)
changes = {}
for product in data["products"]:
    code = product["code"]
    cols = st.columns([2,2,3])
    cols[0].markdown(f"**{product['name']}**")
    active = cols[1].checkbox(f"Change {product['name']}",key="on-"+code)
    st.session_state.setdefault("price-"+code,float(product["price"]))
    selected = cols[2].number_input(f"{product['name']} CAD/kg", min_value=0.01,
                                   step=0.01, format="%.2f", value=None,
                                   disabled=not active,key="price-"+code)
    if active and selected is not None:                          # an emptied box keeps the baseline price
        changes[code] = Decimal(str(selected))

base = project(data["products"],data["fixedCost"])
scenario = project(data["products"],data["fixedCost"],changes)
with totals:
    for col, (key, label, unit) in zip(st.columns(3),[
            ("volume","Projected sales","kg"),("revenue","Company revenue","CAD"),("profit","Operating profit","CAD")]):
        col.metric(label,f"{scenario[key]:,.2f} {unit}",f"{scenario[key]-base[key]:+,.2f} {unit}")
        col.caption(f"Baseline {base[key]:,.2f} {unit}")

st.table([{"Product":p["name"],"Demand response":p["response"],"Projected kg":round(line["quantity"],2),
           "Volume loss limit (kg)":round(line["lossLimit"],2) if line["lossLimit"] is not None else None}
          for p,line in zip(data["products"],scenario["lines"])])
st.caption(f"{data['forecast']['selected']}. Fictional demand assumptions per 1% price change. "
           "Volume loss limits hold unit cost and other products constant. Fixed costs are deducted once.")
