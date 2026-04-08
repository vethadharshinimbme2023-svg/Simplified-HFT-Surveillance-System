import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sklearn.ensemble import IsolationForest
import json
import os

class DetectionEngine:
    def __init__(self, window_size_seconds=10):
        self.window_size_seconds = window_size_seconds
        self.history = pd.DataFrame()
        self.alerts = []
        self.ml_model = IsolationForest(contamination=0.05, random_state=42)
        self.is_ml_trained = False
        
        # Risk score weights
        self.risk_weights = {
            'Spoofing': 85,
            'Layering': 75,
            'Wash Trading': 90,
            'Anomaly': 60
        }
        
    def _calculate_risk_score(self, detection_type, quantity, freq=1):
        base_score = self.risk_weights.get(detection_type, 50)
        # Add modifier based on size
        qty_modifier = min(20, quantity / 1000) 
        # Add modifier based on frequency
        freq_modifier = min(15, freq * 2)
        
        score = base_score + qty_modifier + freq_modifier
        score = min(100, max(0, score))
        return round(score)
        
    def _categorize_risk(self, score):
        if score <= 30: return "Low"
        elif score <= 70: return "Medium"
        else: return "High"

    def _log_alert(self, detection_type, symbol, account, quantity, timestamp, price):
        score = self._calculate_risk_score(detection_type, quantity)
        alert = {
            'timestamp': timestamp,
            'detection_type': detection_type,
            'symbol': symbol,
            'account': account,
            'quantity': quantity,
            'price': price,
            'risk_score': score,
            'risk_level': self._categorize_risk(score)
        }
        self.alerts.append(alert)
        self._write_audit_trail(alert)

    def _write_audit_trail(self, alert):
        df_alert = pd.DataFrame([alert])
        csv_file = 'audit_trail.csv'
        json_file = 'audit_trail.json'
        
        # CSV
        df_alert.to_csv(csv_file, mode='a', header=not os.path.exists(csv_file), index=False)
        
        # JSON
        if os.path.exists(json_file):
            with open(json_file, 'r') as f:
                try:
                    data = json.load(f)
                except:
                    data = []
        else:
            data = []
            
        data.append(alert)
        with open(json_file, 'w') as f:
            json.dump(data, f, indent=4)

    def _detect_spoofing(self, window_df):
        """Detect high cancel-to-order ratio and fake liquidity."""
        for account in window_df['account'].unique():
            acc_data = window_df[window_df['account'] == account]
            
            adds = acc_data[acc_data['event'] == 'add']
            cancels = acc_data[acc_data['event'] == 'cancel']
            
            if len(adds) > 0:
                cancel_ratio = len(cancels) / len(adds)
                if cancel_ratio > 0.8 and adds['quantity'].sum() > 5000:
                    last_record = acc_data.iloc[-1]
                    self._log_alert('Spoofing', last_record['symbol'], account, adds['quantity'].sum(), last_record['time'], last_record['price'])

    def _detect_layering(self, window_df):
        """Detect multiple price levels stacked then cancelled."""
        for account in window_df['account'].unique():
            acc_data = window_df[window_df['account'] == account]
            adds = acc_data[acc_data['event'] == 'add']
            
            # If account has orders at 3+ unique price levels in a short window
            if len(adds['price'].unique()) >= 3 and len(adds) > 4:
                cancels = acc_data[acc_data['event'] == 'cancel']
                if len(cancels) > len(adds) * 0.5: # 50% cancelled
                    last_record = acc_data.iloc[-1]
                    self._log_alert('Layering', last_record['symbol'], account, adds['quantity'].sum(), last_record['time'], last_record['price'])

    def _detect_wash_trading(self, window_df):
        """Detect rapid buy/sell cycles from same account for same symbol."""
        trades = window_df[window_df['event'] == 'trade']
        for account in trades['account'].unique():
            acc_trades = trades[trades['account'] == account]
            for symbol in acc_trades['symbol'].unique():
                sym_trades = acc_trades[acc_trades['symbol'] == symbol]
                
                buys = sym_trades[sym_trades['side'] == 'buy']
                sells = sym_trades[sym_trades['side'] == 'sell']
                
                if not buys.empty and not sells.empty:
                    # Check if volumes are suspiciously similar
                    buy_vol = buys['quantity'].sum()
                    sell_vol = sells['quantity'].sum()
                    
                    if abs(buy_vol - sell_vol) / max(buy_vol, 1) < 0.1: # Within 10%
                        last_record = sym_trades.iloc[-1]
                        self._log_alert('Wash Trading', symbol, account, buy_vol, last_record['time'], last_record['price'])

    def _ml_anomaly_detection(self, window_df):
        """Use IsolationForest to detect anomalies based on aggregated feature set"""
        if len(window_df) < 50:
            return # Need more data for ML
            
        # Feature Engineering by account
        features = window_df.groupby('account').agg({
            'quantity': ['sum', 'mean', 'std'],
            'event': lambda x: (x == 'cancel').sum() / len(x) if len(x)>0 else 0
        }).fillna(0)
        
        # Flatten columns
        features.columns = ['_'.join(col).strip() for col in features.columns.values]
        
        # Fit and predict
        if not self.is_ml_trained:
            self.ml_model.fit(features)
            self.is_ml_trained = True
            
        preds = self.ml_model.predict(features)
        anomalies = features[preds == -1]
        
        for account in anomalies.index:
            last_record = window_df[window_df['account'] == account].iloc[-1]
            qty = anomalies.loc[account, 'quantity_sum']
            # Only trigger ML alert if we didn't already trigger a hard-coded one for this account recently
            recent_alerts = [a for a in self.alerts[-20:] if a['account'] == account]
            if not recent_alerts:
                self._log_alert('Anomaly', last_record['symbol'], account, qty, last_record['time'], last_record['price'])

    def process_batch(self, df):
        """Process incoming dataframe batch, update history rolling window, run detections."""
        if df.empty:
            return []
            
        df['time'] = pd.to_datetime(df['time'])
        self.history = pd.concat([self.history, df]).sort_values('time')
        
        # Maintain rolling window
        cutoff_time = df['time'].max() - pd.Timedelta(seconds=self.window_size_seconds)
        self.history = self.history[self.history['time'] >= cutoff_time]
        
        # Run detections
        self._detect_spoofing(self.history)
        self._detect_layering(self.history)
        self._detect_wash_trading(self.history)
        
        # ML check every few batches (simulate async or decoupled ML)
        if len(self.alerts) % 5 == 0:
            self._ml_anomaly_detection(self.history)
            
        # Return alerts generated in this batch processing roughly
        # For UI simplicity, just return the list so the dashboard can render it
        # Real systems would pub/sub this.
        return pd.DataFrame(self.alerts)
