# tools/indicators.py
import pandas as pd
import pandas_ta as ta
import logging

logger = logging.getLogger("indicators")

def compute_technical_indicators(df):
    """Compute technical indicators for trading strategies"""
    if df.empty or len(df) < 20:
        return df
    
    try:
        # RSI
        df['rsi'] = ta.rsi(df['Close'], length=14)
        
        # VWAP
        df['vwap'] = ta.vwap(df['High'], df['Low'], df['Close'], df['Volume'])
        
        # MACD
        macd = ta.macd(df['Close'])
        df['macd'] = macd['MACD_12_26_9'] if macd is not None else 0
        df['macd_signal'] = macd['MACDs_12_26_9'] if macd is not None else 0
        
        # Bollinger Bands
        bbands = ta.bbands(df['Close'])
        if bbands is not None:
            df['bb_upper'] = bbands['BBU_20_2.0']
            df['bb_middle'] = bbands['BBM_20_2.0']
            df['bb_lower'] = bbands['BBL_20_2.0']
        
        # Moving Averages
        df['sma_20'] = ta.sma(df['Close'], length=20)
        df['ema_12'] = ta.ema(df['Close'], length=12)
        
        # Support/Resistance levels
        df['rolling_high'] = df['High'].rolling(window=20).max()
        df['rolling_low'] = df['Low'].rolling(window=20).min()
        
    except Exception as e:
        logger.exception("Technical indicator computation failed: %s", e)
    
    return df
