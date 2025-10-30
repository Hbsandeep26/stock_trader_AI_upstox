# agents/traders/fibonacci.py
from agents.trader_base import TraderBase
import pandas as pd
import numpy as np
from tools.data_fetcher import get_historical_data

class FibonacciTrader(TraderBase):
    def __init__(self, capital=100000):
        super().__init__("Fibonacci", capital)
    
    def decide(self, picks, market_snapshot):
        trades = []
        
        for pick in picks:
            ticker = pick.get("ticker")
            if not ticker:
                continue
            
            # Get 15min and 5min data
            hist_15m = get_historical_data(ticker, period="5d")
            hist_5m = get_historical_data(ticker, period="2d")
            
            if hist_15m.empty or hist_5m.empty:
                continue
            
            signal, reason = self.fibonacci_analysis(hist_15m, hist_5m, ticker)
            
            if signal != "HOLD":
                price = market_snapshot.get(ticker, {}).get("price", 0)
                if price > 0:
                    qty = self.calculate_position_size(price)
                    trades.append({
                        "ticker": ticker,
                        "action": signal,
                        "qty": qty,
                        "price": price,
                        "reason": reason
                    })
        
        return trades
    
    def fibonacci_analysis(self, df_15m, df_5m, ticker):
        """Fibonacci retracement analysis"""
        try:
            if len(df_15m) < 20:
                return "HOLD", "Insufficient data for Fibonacci analysis"
            
            # Find swing high and low in last 20 periods
            lookback = 20
            recent_data = df_15m.tail(lookback)
            
            swing_high = recent_data['High'].max()
            swing_low = recent_data['Low'].min()
            
            # Calculate Fibonacci levels
            fib_levels = self.calculate_fibonacci_levels(swing_high, swing_low)
            
            current_price = df_5m.iloc[-1]['Close']
            prev_price = df_5m.iloc[-2]['Close']
            
            # Check for bounces at key levels
            tolerance = 0.005  # 0.5% tolerance
            
            for level_name, level_price in fib_levels.items():
                if abs(current_price - level_price) / level_price < tolerance:
                    # Price near Fibonacci level
                    if level_name in ['0.382', '0.618'] and current_price > prev_price:
                        return "BUY", f"Bounce from {level_name} Fib level at {level_price:.2f}"
                    elif level_name in ['0.236', '0.786'] and current_price < prev_price:
                        return "SELL", f"Rejection at {level_name} Fib level at {level_price:.2f}"
            
            # Check for retracement completion
            if (swing_low < current_price < fib_levels['0.618'] and 
                current_price > prev_price):
                return "BUY", "Retracement to 61.8% complete, uptrend resuming"
            
            elif (fib_levels['0.382'] < current_price < swing_high and 
                  current_price < prev_price):
                return "SELL", "Retracement to 38.2% complete, downtrend resuming"
            
            return "HOLD", f"No Fibonacci signal (Price: {current_price:.2f})"
            
        except Exception as e:
            return "HOLD", f"Fibonacci analysis error: {str(e)}"
    
    def calculate_fibonacci_levels(self, high, low):
        """Calculate Fibonacci retracement levels"""
        diff = high - low
        levels = {
            '0.236': high - diff * 0.236,
            '0.382': high - diff * 0.382,
            '0.500': high - diff * 0.500,
            '0.618': high - diff * 0.618,
            '0.786': high - diff * 0.786
        }
        return levels
    
    def calculate_position_size(self, price):
        """Position sizing for Fibonacci trades"""
        risk_capital = self.capital * 0.03  # 3% risk
        return max(1, int(risk_capital / price))
