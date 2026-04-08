import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import datetime
import time
import random
import json
import os

# ==========================================
# 1. DATA GENERATION (Simulated Stream)
# ==========================================
class HFTDataGenerator:
    def __init__(self):
        self.symbols = ['AAPL', 'GOOGL', 'AMZN', 'MSFT', 'TSLA']
        self.exchanges = ['NASDAQ', 'NYSE', 'BATS']
        self.accounts = [f'ACC_{i:04d}' for i in range(1, 101)]
        self.base_prices = {'AAPL': 150.0, 'GOOGL': 2800.0, 'AMZN': 3300.0, 'MSFT': 300.0, 'TSLA': 800.0}
        
    def _get_price(self, symbol, side, spread=0.05):
        base = self.base_prices[symbol]
        self.base_prices[symbol] = base * (1 + random.gauss(0, 0.0001)) # Random walk
        return round(base - spread/2 if side == 'buy' else base + spread/2, 2)
            
    def _generate_normal_tick(self):
        symbol = random.choice(self.symbols)
        side = random.choice(['buy', 'sell'])
        event = random.choices(['add', 'trade', 'cancel'], weights=[0.6, 0.2, 0.2])[0]
        return {
            'time': datetime.now().isoformat(), 'symbol': symbol, 'account': random.choice(self.accounts),
            'side': side, 'quantity': random.randint(10, 500), 'price': self._get_price(symbol, side),
            'event': event, 'exchange': random.choice(self.exchanges)
        }

    def _inject_manipulation(self, type_name):
        ticks = []
        symbol = random.choice(self.symbols)
        account = random.choice(self.accounts)
        exchange = random.choice(self.exchanges)
        
        if type_name == 'spoofing':
            real_side = random.choice(['buy', 'sell'])
            fake_side = 'sell' if real_side == 'buy' else 'buy'
            ticks.append({'time': datetime.now().isoformat(), 'symbol': symbol, 'account': account, 'side': real_side, 'quantity': 100, 'price': self._get_price(symbol, real_side), 'event': 'add', 'exchange': exchange})
            for _ in range(5):
                price = self._get_price(symbol, fake_side) + (5.0 if fake_side == 'sell' else -5.0)
                ticks.append({'time': datetime.now().isoformat(), 'symbol': symbol, 'account': account, 'side': fake_side, 'quantity': random.randint(5000, 10000), 'price': round(price, 2), 'event': 'add', 'exchange': exchange})
            for t in ticks[1:]:
                cancel_tick = t.copy()
                cancel_tick['event'] = 'cancel'
                cancel_tick['time'] = datetime.now().isoformat()
                ticks.append(cancel_tick)
                
        elif type_name == 'layering':
            side = random.choice(['buy', 'sell'])
            base_price = self.base_prices[symbol]
            for level in range(1, 6):
                offset = level * 0.1 * (1 if side == 'sell' else -1)
                ticks.append({'time': datetime.now().isoformat(), 'symbol': symbol, 'account': account, 'side': side, 'quantity': random.randint(200, 500), 'price': round(base_price + offset, 2), 'event': 'add', 'exchange': exchange})
            for t in ticks:
                cancel_tick = t.copy()
                cancel_tick['event'] = 'cancel'
                cancel_tick['time'] = datetime.now().isoformat()
                ticks.append(cancel_tick)
                
        elif type_name == 'wash_trading':
            qty = random.randint(1000, 5000)
            price = self._get_price(symbol, 'buy')
            ticks.append({'time': datetime.now().isoformat(), 'symbol': symbol, 'account': account, 'side': 'buy', 'quantity': qty, 'price': price, 'event': 'trade', 'exchange': exchange})
            ticks.append({'time': datetime.now().isoformat(), 'symbol': symbol, 'account': account, 'side': 'sell', 'quantity': qty, 'price': price, 'event': 'trade', 'exchange': exchange})
            
        return ticks

    def generate_batch(self, batch_size=20):
        ticks = []
        for _ in range(batch_size):
            rand_val = random.random()
            if rand_val < 0.01: ticks.extend(self._inject_manipulation('spoofing'))
            elif rand_val < 0.02: ticks.extend(self._inject_manipulation('layering'))
            elif rand_val < 0.03: ticks.extend(self._inject_manipulation('wash_trading'))
            else: ticks.append(self._generate_normal_tick())
            time.sleep(0.001) # Micro-latency
        return pd.DataFrame(ticks).sort_values('time').reset_index(drop=True)

# ==========================================
# 2. DETECTION ENGINE
# ==========================================
class DetectionEngine:
    def __init__(self, window_size=10):
        self.window_size_seconds = window_size
        self.history = pd.DataFrame()
        self.alerts = []
        
    def _log_alert(self, detection_type, symbol, account, quantity, timestamp, price):
        alert = {
            'timestamp': timestamp, 'detection_type': detection_type, 'symbol': symbol,
            'account': account, 'quantity': quantity, 'price': price
        }
        self.alerts.append(alert)
        df_alert = pd.DataFrame([alert])
        csv_file = 'audit_trail.csv'
        df_alert.to_csv(csv_file, mode='a', header=not os.path.exists(csv_file), index=False)

    def process_batch(self, df):
        if df.empty: return []
        df['time'] = pd.to_datetime(df['time'])
        self.history = pd.concat([self.history, df]).sort_values('time')
        cutoff_time = df['time'].max() - pd.Timedelta(seconds=self.window_size_seconds)
        self.history = self.history[self.history['time'] >= cutoff_time]
        
        # Detect Spoofing
        for account in self.history['account'].unique():
            acc_data = self.history[self.history['account'] == account]
            adds = acc_data[acc_data['event'] == 'add']
            cancels = acc_data[acc_data['event'] == 'cancel']
            if len(adds) > 0 and len(cancels) / len(adds) > 0.8 and adds['quantity'].sum() > 5000:
                last_record = acc_data.iloc[-1]
                self._log_alert('Spoofing', last_record['symbol'], account, adds['quantity'].sum(), last_record['time'], last_record['price'])

        # Detect Layering
        for account in self.history['account'].unique():
            acc_data = self.history[self.history['account'] == account]
            adds = acc_data[acc_data['event'] == 'add']
            if len(adds['price'].unique()) >= 3 and len(adds) > 4:
                cancels = acc_data[acc_data['event'] == 'cancel']
                if len(cancels) > len(adds) * 0.5:
                    last_record = acc_data.iloc[-1]
                    self._log_alert('Layering', last_record['symbol'], account, adds['quantity'].sum(), last_record['time'], last_record['price'])

        # Detect Wash Trading
        trades = self.history[self.history['event'] == 'trade']
        for account in trades['account'].unique():
            acc_trades = trades[trades['account'] == account]
            for symbol in acc_trades['symbol'].unique():
                sym_trades = acc_trades[acc_trades['symbol'] == symbol]
                buys = sym_trades[sym_trades['side'] == 'buy']
                sells = sym_trades[sym_trades['side'] == 'sell']
                if not buys.empty and not sells.empty:
                    if abs(buys['quantity'].sum() - sells['quantity'].sum()) / max(buys['quantity'].sum(), 1) < 0.1:
                        last_record = sym_trades.iloc[-1]
                        self._log_alert('Wash Trading', symbol, account, buys['quantity'].sum(), last_record['time'], last_record['price'])
                        
        return pd.DataFrame(self.alerts)

# ==========================================
# 3. STREAMLIT DASHBOARD
# ==========================================
st.set_page_config(page_title="HFT Surveillance", layout="wide", page_icon="📈")
st.title("🚨 HFT Market Manipulation Surveillance Dashboard")

# Initialize Session State
if 'generator' not in st.session_state: st.session_state.generator = HFTDataGenerator()
if 'engine' not in st.session_state: st.session_state.engine = DetectionEngine(window_size=10)
if 'running' not in st.session_state: st.session_state.running = False
if 'all_data' not in st.session_state: st.session_state.all_data = pd.DataFrame()

col1, col2 = st.columns([1, 8])
if col1.button("▶️ Start", use_container_width=True): st.session_state.running = True
if col2.button("🛑 Stop", use_container_width=True): st.session_state.running = False

kpi_col1, kpi_col2, kpi_col3 = st.columns(3)
kpi1 = kpi_col1.empty()
kpi2 = kpi_col2.empty()
kpi3 = kpi_col3.empty()

st.subheader("⚠️ Detected Manipulations (Real-Time Alert Logs)")
alert_placeholder = st.empty()

chart_col1, chart_col2 = st.columns(2)
chart1 = chart_col1.empty()
chart2 = chart_col2.empty()

st.subheader("📊 Live Order Book Simulation (Last 50 Ticks)")
data_placeholder = st.empty()


if st.session_state.running:
    # 1. Generate & Process Batch
    batch = st.session_state.generator.generate_batch(batch_size=20)
    alerts_df = st.session_state.engine.process_batch(batch)
    st.session_state.all_data = pd.concat([st.session_state.all_data, batch]).tail(1000)
    
    # 2. Update KPIs
    kpi1.metric("Total Events Analyzed", len(st.session_state.all_data))
    kpi2.metric("Total Executed Trades", len(st.session_state.all_data[st.session_state.all_data['event'] == 'trade']))
    kpi3.metric("Suspicious Activities", len(alerts_df) if not alerts_df.empty else 0)
    
    # 3. Update Visualizations
    if not st.session_state.all_data.empty:
        fig1 = px.scatter(st.session_state.all_data.tail(200), x='time', y='price', color='event', size='quantity', title="Tick Timeline by Event")
        chart1.plotly_chart(fig1, use_container_width=True)
        
    if alerts_df is not None and not alerts_df.empty:
        alerts_df['timestamp'] = pd.to_datetime(alerts_df['timestamp'])
        fig2 = px.histogram(alerts_df, x='detection_type', title="Alert Frequency by Type", color='detection_type')
        chart2.plotly_chart(fig2, use_container_width=True)
        alert_placeholder.dataframe(alerts_df.sort_values('timestamp', ascending=False).head(10), use_container_width=True)
    else:
        chart2.info("Waiting for manipulation patterns...")
        
    # 4. Update Tables
    data_placeholder.dataframe(st.session_state.all_data.sort_values('time', ascending=False).head(50), use_container_width=True)
    
    # Simulate streaming delay & refresh
    time.sleep(0.5)
    st.experimental_rerun()
else:
    st.info("Surveillance stopped. Click 'Start' to begin streaming data.")
    if not st.session_state.all_data.empty:
        data_placeholder.dataframe(st.session_state.all_data.sort_values('time', ascending=False).head(50), use_container_width=True)
