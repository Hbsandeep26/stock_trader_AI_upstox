# tools/data_fetcher.py
import pandas as pd
import logging
import os
import yfinance as yf

logger = logging.getLogger("data_fetcher")

def read_tickers(file_path="data/stocks.txt"):
    """Read ticker symbols from file"""
    if not os.path.exists(file_path):
        # Create default stocks.txt if it doesn't exist
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        default_stocks = [
            "RELIANCE", "TCS", "HDFCBANK", "INFY", "HINDUNILVR",
            "ICICIBANK", "KOTAKBANK", "BHARTIARTL", "ITC", "SBIN",
            "ASIANPAINT", "MARUTI", "BAJFINANCE", "HCLTECH", "AXISBANK"
        ]
        with open(file_path, 'w') as f:
            f.write('\n'.join(default_stocks))
        return default_stocks
    
    with open(file_path) as f:
        return [line.strip().upper() for line in f if line.strip()]

def get_quote_nse(symbol):
    """Fetch quote from NSE using nsepython - with error handling"""
    try:
        # Try to import nsepython
        from nsepython import nse_quote_ltp
        data = nse_quote_ltp(symbol)
        
        # Handle different return types from nsepython
        if isinstance(data, dict):
            return data
        elif isinstance(data, (int, float)):
            # Sometimes nsepython returns just the price
            return {"lastPrice": data, "symbol": symbol}
        else:
            logger.debug(f"Unexpected data type from nsepython for {symbol}: {type(data)}")
            return None
            
    except ImportError:
        logger.warning("nsepython not installed - falling back to yfinance only")
        return None
    except Exception as e:
        logger.debug("NSE quote failed for %s: %s", symbol, e)
        return None

def get_yf_quote(symbol):
    """Fetch quote using yfinance"""
    try:
        ticker = yf.Ticker(f"{symbol}.NS")  # Add .NS for NSE
        
        # Get current data
        hist = ticker.history(period="1d")
        if hist.empty:
            return None
            
        current_price = hist['Close'].iloc[-1]
        volume = hist['Volume'].iloc[-1]
        
        # Try to get additional info
        try:
            info = ticker.info
            change = info.get("regularMarketChange", 0)
        except:
            change = 0
        
        return {
            "symbol": symbol,
            "lastPrice": current_price,
            "totalTradedVolume": volume,
            "change": change
        }
    except Exception as e:
        logger.debug("yfinance failed for %s: %s", symbol, e)
        return None

def get_historical_data(symbol, period="1mo", interval="1d"):
    """
    Get historical data with Upstox as primary source, Yahoo Finance as fallback
    
    Parameters:
    - symbol: Stock symbol
    - period: '1mo', '3mo', '6mo', '1y' (converted to date range)
    - interval: '1m', '5m', '15m', '1h', '1d'
    """
    from tools.upstox_client import upstox_client_instance
    from datetime import datetime, timedelta
    
    # Convert period to date range
    end_date = datetime.now()
    
    period_map = {
        '1d': 1,
        '5d': 5,
        '1mo': 30,
        '3mo': 90,
        '6mo': 180,
        '1y': 365
    }
    
    days = period_map.get(period, 30)
    start_date = end_date - timedelta(days=days)
    
    # Convert interval format for Upstox
    upstox_interval_map = {
        '1m': '1minute',
        '5m': '5minute',
        '15m': '15minute',
        '30m': '30minute',
        '1h': '60minute',
        '1d': 'day',
        '1wk': 'week',
        '1mo': 'month'
    }
    
    upstox_interval = upstox_interval_map.get(interval, 'day')
    
    logger.info(f"Fetching {symbol} data from {start_date.date()} to {end_date.date()}")
    
    # Try Upstox first
    try:
        hist = upstox_client_instance.get_historical_data(
            symbol=symbol,
            from_date=start_date,
            to_date=end_date,
            interval=upstox_interval
        )
        
        if hist is not None and not hist.empty:
            logger.info(f"[OK] Upstox: Retrieved {len(hist)} rows for {symbol}")
            return hist
        else:
            logger.warning(f"[WARN] Upstox returned no data for {symbol}")
    except Exception as e:
        logger.warning(f"[WARN] Upstox fetch failed for {symbol}: {e}")
    
    # Fallback to Yahoo Finance
    logger.info(f"Trying Yahoo Finance for {symbol}...")
    try:
        # Try with .NS suffix for NSE stocks
        ticker = yf.Ticker(f"{symbol}.NS")
        hist = ticker.history(period=period, interval=interval)
        
        if hist.empty:
            # Try without suffix
            logger.info(f"Trying without .NS suffix...")
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period=period, interval=interval)
        
        if hist.empty:
            logger.error(f"[ERROR] No data from Yahoo Finance for {symbol}")
            return pd.DataFrame()
        
        # Standardize column names
        if 'Dividends' in hist.columns:
            hist = hist.drop(['Dividends', 'Stock Splits'], axis=1, errors='ignore')
        
        hist.columns = ['Open', 'High', 'Low', 'Close', 'Volume']
        
        logger.info(f"[OK] Yahoo Finance: Retrieved {len(hist)} rows for {symbol}")
        return hist
        
    except Exception as e:
        logger.exception(f"[ERROR] Yahoo Finance failed for {symbol}: {e}")
        return pd.DataFrame()



def fetch_realtime_data(tickers):
    """Fetch real-time data for all tickers"""
    out = {}
    
    for ticker in tickers:
        # Try NSE first, then yfinance
        data = get_quote_nse(ticker)
        
        if data and isinstance(data, dict):
            out[ticker] = {
                "price": data.get("lastPrice"),
                "volume": data.get("totalTradedVolume", 0),
                "change": data.get("change", 0),
                "raw": data
            }
        else:
            # Fallback to yfinance
            yfdata = get_yf_quote(ticker)
            if yfdata and isinstance(yfdata, dict):
                out[ticker] = {
                    "price": yfdata.get("lastPrice"),
                    "volume": yfdata.get("totalTradedVolume", 0),
                    "change": yfdata.get("change", 0)
                }
            else:
                # If both fail, create empty entry
                out[ticker] = {
                    "price": None, 
                    "volume": 0, 
                    "change": 0
                }
    
    return out
