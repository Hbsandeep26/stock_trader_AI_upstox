# tools/backtester.py
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging

logger = logging.getLogger("backtester")

class Backtester:
    """Comprehensive backtesting engine for trading strategies"""
    
    def __init__(self, initial_capital=100000, risk_per_trade=0.02):
        self.initial_capital = initial_capital
        self.capital = initial_capital
        self.risk_per_trade = risk_per_trade
        self.trades = []
        self.positions = []
        self.equity_curve = [initial_capital]
        
    def reset(self):
        """Reset backtester state"""
        self.capital = self.initial_capital
        self.trades = []
        self.positions = []
        self.equity_curve = [self.initial_capital]
    
    def calculate_position_size(self, price):
        """Calculate position size based on risk"""
        risk_amount = self.capital * self.risk_per_trade
        return max(1, int(risk_amount / price))
    
    def enter_trade(self, date, symbol, action, price, reason):
        """Enter a trade"""
        qty = self.calculate_position_size(price)
        
        trade = {
            'entry_date': date,
            'symbol': symbol,
            'action': action,
            'entry_price': price,
            'quantity': qty,
            'reason': reason,
            'exit_date': None,
            'exit_price': None,
            'pnl': 0,
            'status': 'OPEN'
        }
        
        self.positions.append(trade)
        return trade
    
    def exit_trade(self, position, date, price, reason):
        """Exit a trade"""
        if position['action'] == 'BUY':
            pnl = (price - position['entry_price']) * position['quantity']
        else:  # SELL
            pnl = (position['entry_price'] - price) * position['quantity']
        
        position['exit_date'] = date
        position['exit_price'] = price
        position['pnl'] = pnl
        position['exit_reason'] = reason
        position['status'] = 'CLOSED'
        
        self.capital += pnl
        self.equity_curve.append(self.capital)
        self.trades.append(position)
        
        return pnl
    
    def run_price_action_strategy(self, df):
        """Price Action Strategy: Breakouts on 15m timeframe"""
        self.reset()
            
        # Validate data
        if df.empty or len(df) < 20:
            logger.warning(f"Insufficient data: {len(df)} rows")
            return self.get_results()
        
        # Ensure required columns exist
        required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        if not all(col in df.columns for col in required_cols):
            logger.error(f"Missing required columns. Found: {df.columns.tolist()}")
            return self.get_results()

        for i in range(20, len(df)):
            current = df.iloc[i]
            prev = df.iloc[i-1]
            lookback = df.iloc[i-20:i]
            
            date = df.index[i]
            
            # Close any open positions (simple exit after 5 candles or stop loss)
            for pos in self.positions[:]:
                if pos['status'] == 'OPEN':
                    candles_held = i - df.index.get_loc(pos['entry_date'])
                    
                    # Exit conditions
                    stop_loss_pct = 0.02
                    take_profit_pct = 0.04
                    
                    if pos['action'] == 'BUY':
                        loss_pct = (current['Close'] - pos['entry_price']) / pos['entry_price']
                        if loss_pct < -stop_loss_pct:
                            self.exit_trade(pos, date, current['Close'], 'Stop Loss')
                            self.positions.remove(pos)
                        elif loss_pct > take_profit_pct:
                            self.exit_trade(pos, date, current['Close'], 'Take Profit')
                            self.positions.remove(pos)
                        elif candles_held >= 10:
                            self.exit_trade(pos, date, current['Close'], 'Time Exit')
                            self.positions.remove(pos)
                    
                    elif pos['action'] == 'SELL':
                        loss_pct = (pos['entry_price'] - current['Close']) / pos['entry_price']
                        if loss_pct < -stop_loss_pct:
                            self.exit_trade(pos, date, current['Close'], 'Stop Loss')
                            self.positions.remove(pos)
                        elif loss_pct > take_profit_pct:
                            self.exit_trade(pos, date, current['Close'], 'Take Profit')
                            self.positions.remove(pos)
                        elif candles_held >= 10:
                            self.exit_trade(pos, date, current['Close'], 'Time Exit')
                            self.positions.remove(pos)
            
            # Entry signals
            if len(self.positions) < 3:  # Max 3 concurrent positions
                resistance = lookback['High'].max()
                support = lookback['Low'].min()
                
                # Bullish breakout
                if (current['Close'] > current['Open'] and 
                    current['Close'] > prev['High'] and
                    current['Close'] > resistance * 0.998 and
                    current['Volume'] > lookback['Volume'].mean() * 1.2):
                    
                    self.enter_trade(date, 'STOCK', 'BUY', current['Close'], 
                                   'Bullish breakout above resistance')
                
                # Bearish breakdown
                elif (current['Close'] < current['Open'] and 
                      current['Close'] < prev['Low'] and
                      current['Close'] < support * 1.002 and
                      current['Volume'] > lookback['Volume'].mean() * 1.2):
                    
                    self.enter_trade(date, 'STOCK', 'SELL', current['Close'],
                                   'Bearish breakdown below support')
        
        # Close remaining positions
        for pos in self.positions:
            if pos['status'] == 'OPEN':
                self.exit_trade(pos, df.index[-1], df.iloc[-1]['Close'], 'End of backtest')
        
        return self.get_results()
    
    def run_scalper_strategy(self, df):
        """Scalper Strategy: RSI + VWAP mean reversion"""
        self.reset()
        # Validate data
        if df.empty or len(df) < 20:
            logger.warning(f"Insufficient data: {len(df)} rows")
            return self.get_results()
        
        # Ensure required columns exist
        required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        if not all(col in df.columns for col in required_cols):
            logger.error(f"Missing required columns. Found: {df.columns.tolist()}")
            return self.get_results()

        # Calculate indicators
        df = df.copy()
        
        # RSI
        delta = df['Close'].diff()
        gain = delta.where(delta > 0, 0).rolling(window=14).mean()
        loss = -delta.where(delta < 0, 0).rolling(window=14).mean()
        rs = gain / loss
        df['rsi'] = 100 - (100 / (1 + rs))
        
        # VWAP
        df['vwap'] = (df['Volume'] * (df['High'] + df['Low'] + df['Close']) / 3).cumsum() / df['Volume'].cumsum()
        
        for i in range(20, len(df)):
            current = df.iloc[i]
            prev = df.iloc[i-1]
            date = df.index[i]
            
            # Exit management
            for pos in self.positions[:]:
                if pos['status'] == 'OPEN':
                    candles_held = i - df.index.get_loc(pos['entry_date'])
                    
                    # Scalper uses tight stops
                    stop_loss_pct = 0.01
                    take_profit_pct = 0.015
                    
                    if pos['action'] == 'BUY':
                        pnl_pct = (current['Close'] - pos['entry_price']) / pos['entry_price']
                        if pnl_pct < -stop_loss_pct:
                            self.exit_trade(pos, date, current['Close'], 'Stop Loss')
                            self.positions.remove(pos)
                        elif pnl_pct > take_profit_pct:
                            self.exit_trade(pos, date, current['Close'], 'Take Profit')
                            self.positions.remove(pos)
                        elif candles_held >= 5:  # Exit after 5 candles
                            self.exit_trade(pos, date, current['Close'], 'Time Exit')
                            self.positions.remove(pos)
            
            # Entry signals
            if len(self.positions) < 5:
                rsi = current.get('rsi', 50)
                vwap = current.get('vwap', current['Close'])
                
                # Oversold + below VWAP = BUY
                if rsi < 30 and current['Close'] < vwap * 0.998:
                    self.enter_trade(date, 'STOCK', 'BUY', current['Close'],
                                   f'RSI oversold ({rsi:.1f}) + below VWAP')
                
                # Overbought + above VWAP = SELL
                elif rsi > 70 and current['Close'] > vwap * 1.002:
                    self.enter_trade(date, 'STOCK', 'SELL', current['Close'],
                                   f'RSI overbought ({rsi:.1f}) + above VWAP')
        
        # Close remaining
        for pos in self.positions:
            if pos['status'] == 'OPEN':
                self.exit_trade(pos, df.index[-1], df.iloc[-1]['Close'], 'End of backtest')
        
        return self.get_results()
    
    def run_fibonacci_strategy(self, df):
        """Fibonacci Strategy: Retracement bounces"""
        self.reset()

        # Validate data
        if df.empty or len(df) < 20:
            logger.warning(f"Insufficient data: {len(df)} rows")
            return self.get_results()
        
        # Ensure required columns exist
        required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        if not all(col in df.columns for col in required_cols):
            logger.error(f"Missing required columns. Found: {df.columns.tolist()}")
            return self.get_results()

        for i in range(20, len(df)):
            current = df.iloc[i]
            lookback = df.iloc[i-20:i]
            date = df.index[i]
            
            # Exit management
            for pos in self.positions[:]:
                if pos['status'] == 'OPEN':
                    candles_held = i - df.index.get_loc(pos['entry_date'])
                    
                    stop_loss_pct = 0.025
                    take_profit_pct = 0.05
                    
                    if pos['action'] == 'BUY':
                        pnl_pct = (current['Close'] - pos['entry_price']) / pos['entry_price']
                        if pnl_pct < -stop_loss_pct:
                            self.exit_trade(pos, date, current['Close'], 'Stop Loss')
                            self.positions.remove(pos)
                        elif pnl_pct > take_profit_pct:
                            self.exit_trade(pos, date, current['Close'], 'Take Profit')
                            self.positions.remove(pos)
                        elif candles_held >= 15:
                            self.exit_trade(pos, date, current['Close'], 'Time Exit')
                            self.positions.remove(pos)
            
            # Calculate Fibonacci levels
            if len(self.positions) < 2:
                high = lookback['High'].max()
                low = lookback['Low'].min()
                diff = high - low
                
                fib_618 = high - diff * 0.618
                fib_382 = high - diff * 0.382
                
                # Buy near 61.8% retracement
                if abs(current['Close'] - fib_618) / fib_618 < 0.005:
                    if current['Close'] > current['Open']:  # Bullish candle
                        self.enter_trade(date, 'STOCK', 'BUY', current['Close'],
                                       f'Bounce at 61.8% Fib level ({fib_618:.2f})')
                
                # Sell near 38.2% retracement
                elif abs(current['Close'] - fib_382) / fib_382 < 0.005:
                    if current['Close'] < current['Open']:  # Bearish candle
                        self.enter_trade(date, 'STOCK', 'SELL', current['Close'],
                                       f'Rejection at 38.2% Fib level ({fib_382:.2f})')
        
        # Close remaining
        for pos in self.positions:
            if pos['status'] == 'OPEN':
                self.exit_trade(pos, df.index[-1], df.iloc[-1]['Close'], 'End of backtest')
        
        return self.get_results()
    
    def run_sr_candles_strategy(self, df):
        """S/R Candles Strategy: Support/Resistance with patterns"""
        self.reset()

        # Validate data
        if df.empty or len(df) < 20:
            logger.warning(f"Insufficient data: {len(df)} rows")
            return self.get_results()
        
        # Ensure required columns exist
        required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        if not all(col in df.columns for col in required_cols):
            logger.error(f"Missing required columns. Found: {df.columns.tolist()}")
            return self.get_results()

        for i in range(20, len(df)):
            current = df.iloc[i]
            prev = df.iloc[i-1]
            lookback = df.iloc[i-20:i]
            date = df.index[i]
            
            # Exit management
            for pos in self.positions[:]:
                if pos['status'] == 'OPEN':
                    candles_held = i - df.index.get_loc(pos['entry_date'])
                    
                    stop_loss_pct = 0.02
                    take_profit_pct = 0.04
                    
                    if pos['action'] == 'BUY':
                        pnl_pct = (current['Close'] - pos['entry_price']) / pos['entry_price']
                        if pnl_pct < -stop_loss_pct:
                            self.exit_trade(pos, date, current['Close'], 'Stop Loss')
                            self.positions.remove(pos)
                        elif pnl_pct > take_profit_pct:
                            self.exit_trade(pos, date, current['Close'], 'Take Profit')
                            self.positions.remove(pos)
                        elif candles_held >= 12:
                            self.exit_trade(pos, date, current['Close'], 'Time Exit')
                            self.positions.remove(pos)
            
            # S/R levels
            if len(self.positions) < 3:
                support = lookback['Low'].min()
                resistance = lookback['High'].max()
                
                # Candlestick patterns
                body = abs(current['Close'] - current['Open'])
                body_pct = body / current['Close']
                
                # Hammer at support
                lower_shadow = min(current['Open'], current['Close']) - current['Low']
                upper_shadow = current['High'] - max(current['Open'], current['Close'])
                
                is_hammer = (lower_shadow > 2 * body and 
                           upper_shadow < body and 
                           current['Close'] > current['Open'])
                
                near_support = abs(current['Close'] - support) / support < 0.01
                near_resistance = abs(current['Close'] - resistance) / resistance < 0.01
                
                if is_hammer and near_support:
                    self.enter_trade(date, 'STOCK', 'BUY', current['Close'],
                                   f'Hammer at support ({support:.2f})')
                
                # Shooting star at resistance
                is_shooting_star = (upper_shadow > 2 * body and 
                                   lower_shadow < body and 
                                   current['Close'] < current['Open'])
                
                if is_shooting_star and near_resistance:
                    self.enter_trade(date, 'STOCK', 'SELL', current['Close'],
                                   f'Shooting star at resistance ({resistance:.2f})')
        
        # Close remaining
        for pos in self.positions:
            if pos['status'] == 'OPEN':
                self.exit_trade(pos, df.index[-1], df.iloc[-1]['Close'], 'End of backtest')
        
        return self.get_results()
    
    def get_results(self):
        """Calculate and return backtest results"""
        if not self.trades:
            return {
                'total_trades': 0,
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate': 0,
                'total_profit': 0,
                'total_loss': 0,
                'net_profit': 0,
                'max_drawdown': 0,
                'sharpe_ratio': 0,
                'trades': [],
                'equity_curve': [self.initial_capital]
            }
        
        winning_trades = [t for t in self.trades if t['pnl'] > 0]
        losing_trades = [t for t in self.trades if t['pnl'] <= 0]
        
        total_profit = sum(t['pnl'] for t in winning_trades)
        total_loss = sum(t['pnl'] for t in losing_trades)
        net_profit = total_profit + total_loss
        
        win_rate = (len(winning_trades) / len(self.trades) * 100) if self.trades else 0
        
        # Calculate max drawdown
        peak = self.initial_capital
        max_dd = 0
        for equity in self.equity_curve:
            if equity > peak:
                peak = equity
            dd = peak - equity
            if dd > max_dd:
                max_dd = dd
        
        # Calculate Sharpe ratio (simplified)
        returns = np.diff(self.equity_curve) / self.equity_curve[:-1]
        sharpe = (np.mean(returns) / np.std(returns) * np.sqrt(252)) if len(returns) > 0 and np.std(returns) > 0 else 0
        
        return {
            'total_trades': len(self.trades),
            'winning_trades': len(winning_trades),
            'losing_trades': len(losing_trades),
            'win_rate': win_rate,
            'total_profit': total_profit,
            'total_loss': total_loss,
            'net_profit': net_profit,
            'max_drawdown': -abs(max_dd),
            'sharpe_ratio': sharpe,
            'trades': self.trades,
            'equity_curve': self.equity_curve
        }
