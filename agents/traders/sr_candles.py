# agents/traders/sr_candles.py
from agents.trader_base import TraderBase
import pandas as pd
import numpy as np
from tools.data_fetcher import get_historical_data
from tools.indicators import compute_technical_indicators

class SRCandlesTrader(TraderBase):
    def __init__(self, capital=100000):
        super().__init__("SRCandles", capital)
    
    def decide(self, picks, market_snapshot):
        trades = []
        
        for pick in picks:
            ticker = pick.get("ticker")
            if not ticker:
                continue
            
            # Get historical data
            hist_data = get_historical_data(ticker, period="10d")
            
            if hist_data.empty or len(hist_data) < 50:
                continue
            
            # Add indicators
            hist_data = compute_technical_indicators(hist_data)
            
            signal, reason = self.sr_candle_analysis(hist_data, ticker)
            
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
    
    def sr_candle_analysis(self, df, ticker):
        """Support/Resistance with candlestick pattern analysis"""
        try:
            if len(df) < 20:
                return "HOLD", "Insufficient data for S/R analysis"
            
            current = df.iloc[-1]
            prev = df.iloc[-2]
            
            # Identify S/R levels
            support = df.get('rolling_low', current['Low'])
            resistance = df.get('rolling_high', current['High'])
            
            if isinstance(support, pd.Series):
                support = support.iloc[-1]
            if isinstance(resistance, pd.Series):
                resistance = resistance.iloc[-1]
            
            # Candlestick patterns
            candle_pattern = self.identify_candlestick_pattern(current, prev)
            
            # S/R proximity check
            price_near_support = abs(current['Close'] - support) / support < 0.01
            price_near_resistance = abs(current['Close'] - resistance) / resistance < 0.01
            
            # Trading signals
            if (price_near_support and 
                candle_pattern in ['hammer', 'doji_bullish', 'engulfing_bullish']):
                return "BUY", f"Bullish {candle_pattern} at support level {support:.2f}"
            
            elif (price_near_resistance and 
                  candle_pattern in ['shooting_star', 'doji_bearish', 'engulfing_bearish']):
                return "SELL", f"Bearish {candle_pattern} at resistance level {resistance:.2f}"
            
            # Breakout signals
            elif (current['Close'] > resistance and 
                  current['Volume'] > df['Volume'].tail(10).mean() * 1.2):
                return "BUY", f"Breakout above resistance {resistance:.2f} with volume"
            
            elif (current['Close'] < support and 
                  current['Volume'] > df['Volume'].tail(10).mean() * 1.2):
                return "SELL", f"Breakdown below support {support:.2f} with volume"
            
            return "HOLD", f"No S/R signal (S:{support:.2f}, R:{resistance:.2f})"
            
        except Exception as e:
            return "HOLD", f"S/R analysis error: {str(e)}"
    
    def identify_candlestick_pattern(self, current, prev):
        """Identify basic candlestick patterns"""
        try:
            body = abs(current['Close'] - current['Open'])
            body_pct = body / current['Close']
            
            upper_shadow = current['High'] - max(current['Open'], current['Close'])
            lower_shadow = min(current['Open'], current['Close']) - current['Low']
            
            # Doji patterns
            if body_pct < 0.001:  # Very small body
                if current['Close'] > prev['Close']:
                    return 'doji_bullish'
                else:
                    return 'doji_bearish'
            
            # Hammer (bullish reversal)
            if (lower_shadow > 2 * body and 
                upper_shadow < body and 
                current['Close'] > current['Open']):
                return 'hammer'
            
            # Shooting star (bearish reversal)
            if (upper_shadow > 2 * body and 
                lower_shadow < body and 
                current['Close'] < current['Open']):
                return 'shooting_star'
            
            # Engulfing patterns
            prev_body = abs(prev['Close'] - prev['Open'])
            if (body > prev_body and 
                current['Close'] > current['Open'] and 
                prev['Close'] < prev['Open']):
                return 'engulfing_bullish'
            
            elif (body > prev_body and 
                  current['Close'] < current['Open'] and 
                  prev['Close'] > prev['Open']):
                return 'engulfing_bearish'
            
            return 'no_pattern'
            
        except Exception:
            return 'no_pattern'
    
    def calculate_position_size(self, price):
        """Position sizing for S/R trades"""
        risk_capital = self.capital * 0.025  # 2.5% risk
        return max(1, int(risk_capital / price))
