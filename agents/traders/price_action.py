# agents/traders/price_action.py
from agents.trader_base import TraderBase
import json
import pandas as pd
from tools.data_fetcher import get_historical_data
from tools.indicators import compute_technical_indicators

class PriceActionTrader(TraderBase):
    def __init__(self, capital=100000):
        super().__init__("PriceAction", capital)
    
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
            
            # Analyze price action
            signal, reason = self.analyze_price_action(hist_15m, hist_5m, ticker)
            
            if signal != "HOLD":
                price = market_snapshot.get(ticker, {}).get("price", 0)
                if price > 0:
                    qty = self.calculate_position_size(price, signal)
                    trades.append({
                        "ticker": ticker,
                        "action": signal,
                        "qty": qty,
                        "price": price,
                        "reason": reason
                    })
        
        return trades
    
    def analyze_price_action(self, df_15m, df_5m, ticker):
        """Analyze price action using 15m and 5m candles"""
        try:
            if len(df_15m) < 3 or len(df_5m) < 3:
                return "HOLD", "Insufficient data"
            
            # Latest candles
            last_15m = df_15m.iloc[-1]
            prev_15m = df_15m.iloc[-2]
            last_5m = df_5m.iloc[-1]
            prev_5m = df_5m.iloc[-2]
            
            # Breakout conditions
            if (last_15m['Close'] > last_15m['Open'] and 
                last_15m['Close'] > prev_15m['High'] and
                last_5m['Close'] > last_5m['Open']):
                return "BUY", f"Bullish breakout on 15m with 5m confirmation"
            
            # Breakdown conditions
            elif (last_15m['Close'] < last_15m['Open'] and 
                  last_15m['Close'] < prev_15m['Low'] and
                  last_5m['Close'] < last_5m['Open']):
                return "SELL", f"Bearish breakdown on 15m with 5m confirmation"
            
            # Volume confirmation
            avg_vol_15m = df_15m['Volume'].tail(10).mean()
            if (last_15m['Volume'] > 1.5 * avg_vol_15m and
                last_15m['Close'] > last_15m['Open']):
                return "BUY", f"High volume bullish candle"
            
            return "HOLD", "No clear price action signal"
            
        except Exception as e:
            return "HOLD", f"Analysis error: {str(e)}"
    
    def calculate_position_size(self, price, signal):
        """Calculate position size based on risk management"""
        risk_per_trade = 0.02  # 2% risk per trade
        max_investment = self.capital * risk_per_trade
        return max(1, int(max_investment / price))
