import numpy as np
import pandas as pd
import time
import random
from datetime import datetime

class HFTDataGenerator:
    def __init__(self, symbols=None, exchanges=None, accounts=None):
        self.symbols = symbols or ['AAPL', 'GOOGL', 'AMZN', 'MSFT', 'TSLA']
        self.exchanges = exchanges or ['NASDAQ', 'NYSE', 'BATS']
        self.accounts = accounts or [f'ACC_{i:04d}' for i in range(1, 101)]
        
        # Base mid-prices for symbols
        self.base_prices = {
            'AAPL': 150.0,
            'GOOGL': 2800.0,
            'AMZN': 3300.0,
            'MSFT': 300.0,
            'TSLA': 800.0
        }
        
    def _get_price(self, symbol, side, spread=0.05):
        base = self.base_prices[symbol]
        # Simulate slight random walk
        self.base_prices[symbol] = base * (1 + random.gauss(0, 0.0001))
        
        # Add bid/ask spread
        if side == 'buy':
            return round(base - spread/2, 2)
        else:
            return round(base + spread/2, 2)
            
    def _generate_normal_tick(self):
        symbol = random.choice(self.symbols)
        side = random.choice(['buy', 'sell'])
        event = random.choices(['add', 'trade', 'cancel'], weights=[0.6, 0.2, 0.2])[0]
        
        return {
            'time': datetime.now().isoformat(),
            'symbol': symbol,
            'account': random.choice(self.accounts),
            'side': side,
            'quantity': random.randint(10, 500),
            'price': self._get_price(symbol, side),
            'event': event,
            'exchange': random.choice(self.exchanges)
        }

    def _inject_spoofing(self):
        """Simulate spoofing: High cancel-to-order ratio and fake liquidity far from mid-price"""
        ticks = []
        symbol = random.choice(self.symbols)
        spoofer = random.choice(self.accounts)
        exchange = random.choice(self.exchanges)
        
        # Real order on one side
        real_side = random.choice(['buy', 'sell'])
        fake_side = 'sell' if real_side == 'buy' else 'buy'
        
        ticks.append({
            'time': datetime.now().isoformat(),
            'symbol': symbol,
            'account': spoofer,
            'side': real_side,
            'quantity': 100,
            'price': self._get_price(symbol, real_side),
            'event': 'add',
            'exchange': exchange
        })
        
        # Fake large orders far from mid-price
        for _ in range(5):
            price = self._get_price(symbol, fake_side) + (5.0 if fake_side == 'sell' else -5.0)
            ticks.append({
                'time': datetime.now().isoformat(),
                'symbol': symbol,
                'account': spoofer,
                'side': fake_side,
                'quantity': random.randint(5000, 10000), 
                'price': round(price, 2),
                'event': 'add',
                'exchange': exchange
            })
            
        # Cancel the fake orders
        for t in ticks[1:]:
            cancel_tick = t.copy()
            cancel_tick['event'] = 'cancel'
            cancel_tick['time'] = datetime.now().isoformat()
            ticks.append(cancel_tick)
            
        return ticks

    def _inject_layering(self):
        """Simulate layering: Multiple price levels stacked, rapid placement/cancellation"""
        ticks = []
        symbol = random.choice(self.symbols)
        layer_account = random.choice(self.accounts)
        exchange = random.choice(self.exchanges)
        side = random.choice(['buy', 'sell'])
        
        base_price = self.base_prices[symbol]
        
        # Rapid placement across levels
        for level in range(1, 6):
            offset = level * 0.1 * (1 if side == 'sell' else -1)
            ticks.append({
                'time': datetime.now().isoformat(),
                'symbol': symbol,
                'account': layer_account,
                'side': side,
                'quantity': random.randint(200, 500),
                'price': round(base_price + offset, 2),
                'event': 'add',
                'exchange': exchange
            })
            
        # Rapid cancellation
        for t in ticks:
            cancel_tick = t.copy()
            cancel_tick['event'] = 'cancel'
            cancel_tick['time'] = datetime.now().isoformat()
            ticks.append(cancel_tick)
            
        return ticks

    def _inject_wash_trading(self):
        """Simulate wash trading: Rapid buy/sell cycles same symbol/quantity"""
        ticks = []
        symbol = random.choice(self.symbols)
        wash_account = random.choice(self.accounts)
        exchange = random.choice(self.exchanges)
        qty = random.randint(1000, 5000)
        price = self._get_price(symbol, 'buy')
        
        ticks.append({
            'time': datetime.now().isoformat(),
            'symbol': symbol,
            'account': wash_account,
            'side': 'buy',
            'quantity': qty,
            'price': price,
            'event': 'trade',
            'exchange': exchange
        })
        
        ticks.append({
            'time': datetime.now().isoformat(),
            'symbol': symbol,
            'account': wash_account,
            'side': 'sell',
            'quantity': qty,
            'price': price,
            'event': 'trade',
            'exchange': exchange
        })
        
        return ticks

    def generate_batch(self, batch_size=50):
        """Generator function to yield batches of tick data simulating a stream."""
        ticks = []
        
        for _ in range(batch_size):
            # 5% chance of manipulation injection per tick attempt
            rand_val = random.random()
            if rand_val < 0.01:
                ticks.extend(self._inject_spoofing())
            elif rand_val < 0.02:
                ticks.extend(self._inject_layering())
            elif rand_val < 0.03:
                ticks.extend(self._inject_wash_trading())
            else:
                ticks.append(self._generate_normal_tick())
                
            # Add micro-latency differences
            time.sleep(0.001)
            
        return pd.DataFrame(ticks).sort_values('time').reset_index(drop=True)
