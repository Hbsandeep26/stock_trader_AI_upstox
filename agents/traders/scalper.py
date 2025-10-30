# agents/traders/scalper.py
from agents.trader_base import TraderBase
import pandas as pd
from tools.data_fetcher import get_historical_data
from tools.indicators import compute_technical_indicators

class ScalperTrader(TraderBase):
    def __init__(self, capital=100000):
        super().__init__("Scalper", capital)
    
    def decide(self, picks, market_snapshot):
        trades = []
        
        for pick in picks:
            ticker = pick.get("ticker")
            if not ticker:
                continue
            
            # Get 1min data for scalping
            hist_1m = get_historical_data(ticker, period="1d")
            
            if hist_1m.empty or len(hist_1m) < 50:
                continue
            
            # Compute indicators
            hist_1m = compute_technical_indicators(hist_1m)
            
            # Scalping analysis
            signal, reason = self.scalp_analysis(hist_1m, ticker)
            
            if signal != "HOLD":
                price = market_snapshot.get(ticker, {}).get("price", 0)
                if price > 0:
                    qty = self.calculate_scalp_size(price)
                    trades.append({
                        "ticker": ticker,
                        "action": signal,
                        "qty": qty,
                        "price": price,
                        "reason": reason
                    })
        
        return trades
    
    def scalp_analysis(self, df, ticker):
        """1-minute scalping strategy using VWAP, RSI, MACD"""
        try:
            if len(df) < 20:
                return "HOLD", "Insufficient data for scalping"
            
            current = df.iloc[-1]
            prev = df.iloc[-2]
            
            # VWAP strategy
            price_above_vwap = current['Close'] > current.get('vwap', current['Close'])
            rsi = current.get('rsi', 50)
            macd = current.get('macd', 0)
            macd_signal = current.get('macd_signal', 0)
            
            # Scalping conditions
            if (price_above_vwap and 
                rsi < 70 and rsi > 30 and
                macd > macd_signal and
                current['Close'] > prev['Close']):
                return "BUY", f"VWAP+RSI+MACD bullish alignment (RSI:{rsi:.1f})"
            
            elif (not price_above_vwap and 
                  rsi > 30 and rsi < 70 and
                  macd < macd_signal and
                  current['Close'] < prev['Close']):
                return "SELL", f"VWAP+RSI+MACD bearish alignment (RSI:{rsi:.1f})"
            
            # Mean reversion at extremes
            elif rsi < 20 and price_above_vwap:
                return "BUY", f"Oversold bounce (RSI:{rsi:.1f})"
            
            elif rsi > 80 and not price_above_vwap:
                return "SELL", f"Overbought reversal (RSI:{rsi:.1f})"
            
            return "HOLD", f"No scalping opportunity (RSI:{rsi:.1f})"
            
        except Exception as e:
            return "HOLD", f"Scalping analysis error: {str(e)}"
    
    def calculate_scalp_size(self, price):
        """Small position size for scalping"""
        scalp_capital = self.capital * 0.01  # 1% per scalp
        return max(1, int(scalp_capital / price))
