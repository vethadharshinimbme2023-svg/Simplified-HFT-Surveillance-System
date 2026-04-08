import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import time
from data_generator import HFTDataGenerator
from detection_engine import DetectionEngine

# Page configuration
st.set_page_config(page_title="HFT Surveillance Dashboard", layout="wide", page_icon="📈")

# Apply custom CSS for styling alerts (red highlighting)
st.markdown("""
<style>
    .high-risk {
        background-color: #ffcccc;
        color: #990000;
        font-weight: bold;
        padding: 5px;
        border-radius: 5px;
    }
</style>
""", unsafe_allow_html=True)

# Initialize Session State
if 'generator' not in st.session_state:
    st.session_state.generator = HFTDataGenerator()
if 'engine' not in st.session_state:
    st.session_state.engine = DetectionEngine(window_size_seconds=10)
if 'running' not in st.session_state:
    st.session_state.running = False
if 'all_data' not in st.session_state:
    st.session_state.all_data = pd.DataFrame()

# Sidebar Control Panel
st.sidebar.title("🛠️ Control Panel")
start_btn = st.sidebar.button("▶️ Start Surveillance")
stop_btn = st.sidebar.button("🛑 Stop Surveillance")

if start_btn:
    st.session_state.running = True
if stop_btn:
    st.session_state.running = False

st.sidebar.markdown("---")
st.sidebar.subheader("Filters")
selected_symbol = st.sidebar.selectbox("Symbol", ["All"] + st.session_state.generator.symbols)
selected_exchange = st.sidebar.selectbox("Exchange", ["All"] + st.session_state.generator.exchanges)

# Main Dashboard
st.title("🚨 Adv. HFT Market Manipulation Surveillance")

# KPI Placeholders
kpi_col1, kpi_col2, kpi_col3, kpi_col4 = st.columns(4)
kpi1 = kpi_col1.empty()
kpi2 = kpi_col2.empty()
kpi3 = kpi_col3.empty()
kpi4 = kpi_col4.empty()

# Layout for charts and tables
row1_col1, row1_col2 = st.columns(2)
chart1 = row1_col1.empty()
chart2 = row1_col2.empty()

st.subheader("⚠️ Real-Time Alert Logs")
alert_placeholder = st.empty()

st.subheader("📊 Live Order Book & Tick Activity (Last 50)")
data_placeholder = st.empty()

def render_dashboard(latest_df, alerts_df):
    # Appending to tracking DF for history
    if not latest_df.empty:
        st.session_state.all_data = pd.concat([st.session_state.all_data, latest_df]).tail(2000)

    # Filter data
    display_data = st.session_state.all_data.copy()
    if selected_symbol != "All":
        display_data = display_data[display_data['symbol'] == selected_symbol]
    if selected_exchange != "All":
        display_data = display_data[display_data['exchange'] == selected_exchange]

    # KPIs
    total_trades = len(display_data[display_data['event'] == 'trade']) if not display_data.empty else 0
    total_alerts = len(alerts_df) if alerts_df is not None and not alerts_df.empty else 0
    high_risk = len(alerts_df[alerts_df['risk_level'] == 'High']) if total_alerts > 0 else 0
    
    kpi1.metric("Total Events Analyzed", len(st.session_state.all_data))
    kpi2.metric("Total Executed Trades", total_trades)
    kpi3.metric("Suspicious Activities", total_alerts)
    kpi4.metric("🔥 High-Risk Alerts", high_risk)

    # Visualizations
    if not display_data.empty:
        # Scatter timeline of prices + volume
        fig_timeline = px.scatter(
            display_data.tail(200), 
            x='time', y='price', color='event', size='quantity',
            hover_data=['symbol', 'account', 'side'],
            title="Tick Timeline (Price vs Volume)"
        )
        chart1.plotly_chart(fig_timeline, use_container_width=True)

    if alerts_df is not None and not alerts_df.empty:
        # Heatmap of Alerts (Risk over Time/Type)
        alerts_df['timestamp'] = pd.to_datetime(alerts_df['timestamp'])
        fig_heat = px.density_heatmap(
            alerts_df, x='timestamp', y='detection_type', z='risk_score',
            histfunc='avg', title="Alert Risk Heatmap"
        )
        chart2.plotly_chart(fig_heat, use_container_width=True)
        
        # Alert Table Styling
        def color_high_risk(val):
            color = 'red' if val == 'High' else 'orange' if val == 'Medium' else 'green'
            return f'color: {color}; font-weight: bold;'
        
        styled_alerts = alerts_df.sort_values('timestamp', ascending=False).head(15).style.map(
            color_high_risk, subset=['risk_level']
        )
        alert_placeholder.dataframe(styled_alerts, use_container_width=True)
    else:
        chart2.info("No alerts detected yet. Waiting for suspicious activity...")
        alert_placeholder.info("System is monitoring....")

    # Data Display (L3 representation)
    if not display_data.empty:
        data_placeholder.dataframe(display_data.sort_values('time', ascending=False).head(50), use_container_width=True)


# Main Streaming Loop
if st.session_state.running:
    # Generate a small micro-batch mimicking streaming
    batch = st.session_state.generator.generate_batch(batch_size=20)
    
    # Engine processes
    alerts_df = st.session_state.engine.process_batch(batch)
    
    # Render
    render_dashboard(batch, alerts_df)
    
    # Sleep gently and rerun
    time.sleep(0.5)
    st.experimental_rerun()
else:
    # Render historical/cached data if stopped
    if not st.session_state.all_data.empty:
        alerts_df = pd.DataFrame(st.session_state.engine.alerts)
        render_dashboard(pd.DataFrame(), alerts_df)
    else:
        st.info("System idle. Click 'Start Surveillance' to begin data stream.")
