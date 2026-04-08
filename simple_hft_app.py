import streamlit as st
import pandas as pd
import numpy as np
import time
from datetime import datetime

# ==========================================
# PAGE CONFIGURATION
# ==========================================
st.set_page_config(page_title="Simple HFT Surveillance", layout="wide")

# ==========================================
# SESSION STATE INITIALIZATION
# ==========================================
if 'monitoring' not in st.session_state:
    st.session_state.monitoring = False
if 'price_history' not in st.session_state:
    # Start with a base price of 100
    st.session_state.price_history = [(datetime.now().strftime("%H:%M:%S"), 100.0)]
if 'volume_history' not in st.session_state:
    st.session_state.volume_history = [1000]
if 'alert_history' not in st.session_state:
    st.session_state.alert_history = []

# ==========================================
# SIDEBAR CONTROLS (Thresholds)
# ==========================================
st.sidebar.title("⚙️ Control Panel")
price_threshold = st.sidebar.slider("Price Change Alert Threshold (%)", 1.0, 20.0, 10.0, 1.0)
volume_threshold = st.sidebar.number_input("Volume Spike Alert Threshold", min_value=1000, value=5000, step=500)

st.sidebar.markdown("---")
# Control Buttons
col1, col2 = st.sidebar.columns(2)
if col1.button("Start Monitoring", type="primary"):
    st.session_state.monitoring = True
if col2.button("Stop"):
    st.session_state.monitoring = False

if st.sidebar.button("Reset Data"):
    st.session_state.monitoring = False
    st.session_state.price_history = [(datetime.now().strftime("%H:%M:%S"), 100.0)]
    st.session_state.volume_history = [1000]
    st.session_state.alert_history = []
    st.rerun()

# ==========================================
# MAIN DASHBOARD
# ==========================================
st.title("📈 Simplified HFT Surveillance System")

# Extract current data
current_time, current_price = st.session_state.price_history[-1]
current_volume = st.session_state.volume_history[-1]
last_price = st.session_state.price_history[-2][1] if len(st.session_state.price_history) > 1 else current_price
price_change_pct = abs((current_price - last_price) / last_price) * 100

# Top Row: KPI Metrics
m1, m2, m3 = st.columns(3)
m1.metric("Current Price ($)", f"${current_price:.2f}", f"{((current_price - last_price) / last_price)*100:.2f}%")
m2.metric("Current Volume", f"{current_volume:,}")
m3.metric("Status", "🟢 Monitoring Active" if st.session_state.monitoring else "🔴 Stopped")

st.markdown("---")

# Visualizations and Alerts
col_chart, col_alerts = st.columns([2, 1])

with col_chart:
    st.subheader("Price Movement Chart")
    # Convert history directly into a DataFrame for Streamlit's native line chart
    df = pd.DataFrame(st.session_state.price_history, columns=["Time", "Price"])
    df.set_index("Time", inplace=True)
    st.line_chart(df)

with col_alerts:
    st.subheader("Live Alerts")
    
    # Check Price Trigger
    if price_change_pct >= price_threshold:
        msg = "Fake Alert: Sudden price spike detected"
        st.error(msg)
        if len(st.session_state.alert_history) == 0 or st.session_state.alert_history[-1]['Message'] != msg:
            st.session_state.alert_history.append({"Time": current_time, "Type": "Critical Spike", "Message": msg})
    
    # Check Volume Trigger
    elif current_volume >= volume_threshold:
        msg = "Fake Alert: Sudden volume spike detected"
        st.warning(msg)
        if len(st.session_state.alert_history) == 0 or st.session_state.alert_history[-1]['Message'] != msg:
            st.session_state.alert_history.append({"Time": current_time, "Type": "Volume Warning", "Message": msg})
    else:
        st.success("No current manipulating patterns detected.")

st.markdown("---")
st.subheader("📜 Alert History")
if st.session_state.alert_history:
    st.dataframe(pd.DataFrame(st.session_state.alert_history)[::-1], use_container_width=True)
else:
    st.info("No alerts generated yet.")

# ==========================================
# REAL-TIME SIMULATION LOOP
# ==========================================
if st.session_state.monitoring:
    # Adding a short delay to simulate live streaming realistically
    time.sleep(1)
    
    # Simulate realistic random walk with occasional spikes
    spike_chance = np.random.rand()
    
    if spike_chance > 0.90:  # 10% chance to cause an extreme spike
        volatility = np.random.uniform(0.08, 0.15) 
        new_volume = int(np.random.uniform(5000, 10000))
    else:                    # Normal trading bounds
        volatility = np.random.uniform(-0.02, 0.02)
        new_volume = int(np.random.uniform(500, 3000))
        
    new_price = current_price * (1 + volatility)
    new_time = datetime.now().strftime("%H:%M:%S")
    
    # Maintain rolling window of 100 data points to avoid crashing memory
    if len(st.session_state.price_history) > 100:
        st.session_state.price_history.pop(0)
        st.session_state.volume_history.pop(0)
        
    st.session_state.price_history.append((new_time, round(new_price, 2)))
    st.session_state.volume_history.append(new_volume)
    
    # Force a rerun to update the UI
    st.rerun()
