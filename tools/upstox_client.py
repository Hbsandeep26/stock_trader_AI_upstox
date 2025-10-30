# tools/upstox_client.py
import os
import logging
import upstox_client
from upstox_client.rest import ApiException
from dotenv import load_dotenv
import pandas as pd
from datetime import datetime, timedelta

load_dotenv()

logger = logging.getLogger("upstox_client")

PLAN = os.getenv("PLAN", "demo").lower()
API_KEY = os.getenv("UPSTOX_API_KEY")
API_SECRET = os.getenv("UPSTOX_API_SECRET")
REDIRECT_URI = os.getenv("REDIRECT_URI", "http://localhost:8000/callback")

class UpstoxClient:
    def __init__(self):
        self.configuration = upstox_client.Configuration()
        self.api_client = upstox_client.ApiClient(self.configuration)
        self.access_token = None
        
        # Set sandbox mode if demo
        if PLAN == "demo":
            self.configuration.host = "https://api-v2.upstox.com"
    
    def get_login_url(self):
        """Generate OAuth login URL"""
        base_url = "https://api.upstox.com/v2/login/authorization/dialog"
        return f"{base_url}?response_type=code&client_id={API_KEY}&redirect_uri={REDIRECT_URI}"
    
    def get_access_token(self, auth_code):
        """Exchange authorization code for access token"""
        try:
            # Using requests directly for more control
            import requests
            
            token_url = "https://api.upstox.com/v2/login/authorization/token"
            
            headers = {
                'accept': 'application/json',
                'Content-Type': 'application/x-www-form-urlencoded',
            }
            
            data = {
                'code': auth_code,
                'client_id': API_KEY,
                'client_secret': API_SECRET,
                'redirect_uri': REDIRECT_URI,
                'grant_type': 'authorization_code',
            }
            
            response = requests.post(token_url, headers=headers, data=data)
            
            if response.status_code == 200:
                token_data = response.json()
                self.access_token = token_data.get('access_token')
                self.configuration.access_token = self.access_token
                
                logger.info("[OK] Successfully obtained access token")
                return self.access_token
            else:
                logger.error(f"Token request failed: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.exception(f"Error during token exchange: {e}")
            return None

    
    def get_instrument_key(self, symbol):
        """Convert symbol to Upstox instrument key"""
        # Format: NSE_EQ|INE002A01018 (for equity)
        # For simplicity, we'll use symbol directly and let Upstox handle it
        # In production, you'd want to maintain a symbol->instrument_key mapping
        return f"NSE_EQ|{symbol}"
    
    def get_historical_data(self, symbol, from_date, to_date, interval="day"):
        """
        Fetch historical data from Upstox
        
        Parameters:
        - symbol: Stock symbol (e.g., 'RELIANCE')
        - from_date: Start date (datetime or string 'YYYY-MM-DD')
        - to_date: End date (datetime or string 'YYYY-MM-DD')
        - interval: '1minute', '30minute', 'day', 'week', 'month'
        """
        try:
            if not self.access_token:
                logger.warning("No access token. Using mock/fallback data.")
                return None
            
            api_instance = upstox_client.HistoryApi(self.api_client)
            
            # Convert dates to string format if needed
            if isinstance(from_date, datetime):
                from_date = from_date.strftime('%Y-%m-%d')
            if isinstance(to_date, datetime):
                to_date = to_date.strftime('%Y-%m-%d')
            
            instrument_key = self.get_instrument_key(symbol)
            
            # Fetch historical data
            api_response = api_instance.get_historical_candle_data(
                instrument_key=instrument_key,
                interval=interval,
                from_date=from_date,
                to_date=to_date
            )
            
            # Convert to DataFrame
            if api_response and hasattr(api_response, 'data') and api_response.data:
                candles = api_response.data.candles
                
                df = pd.DataFrame(candles, columns=[
                    'timestamp', 'open', 'high', 'low', 'close', 'volume', 'oi'
                ])
                
                # Convert timestamp to datetime
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df.set_index('timestamp', inplace=True)
                
                # Rename columns to match standard format
                df.rename(columns={
                    'open': 'Open',
                    'high': 'High',
                    'low': 'Low',
                    'close': 'Close',
                    'volume': 'Volume'
                }, inplace=True)
                
                # Keep only OHLCV columns
                df = df[['Open', 'High', 'Low', 'Close', 'Volume']]
                
                logger.info(f"Fetched {len(df)} candles for {symbol} from Upstox")
                return df
            else:
                logger.warning(f"No data returned from Upstox for {symbol}")
                return None
                
        except ApiException as e:
            logger.error(f"Upstox API error fetching {symbol}: {e}")
            return None
        except Exception as e:
            logger.exception(f"Error fetching historical data for {symbol}: {e}")
            return None
    
    def get_ltp(self, instrument_key):
        """Get Last Traded Price"""
        try:
            if not self.access_token:
                logger.warning("No access token available")
                return None
                
            api_instance = upstox_client.MarketDataApi(self.api_client)
            api_response = api_instance.get_market_data_feed(
                mode="ltpc",
                instrument_keys=instrument_key
            )
            return api_response
        except ApiException as e:
            logger.exception("LTP fetch failed: %s", e)
            return None
    
    def place_order(self, symbol, quantity, price, order_type="MARKET", side="BUY"):
        """Place order via Upstox API"""
        try:
            if not self.access_token:
                return {"status": "mock_order", "symbol": symbol, "qty": quantity}
                
            api_instance = upstox_client.OrderApi(self.api_client)
            body = upstox_client.PlaceOrderRequest(
                quantity=quantity,
                product="I",  # Intraday
                validity="DAY",
                price=price if order_type == "LIMIT" else 0,
                instrument_token=symbol,
                order_type=order_type,
                transaction_type=side,
                disclosed_quantity=0,
                trigger_price=0,
                is_amo=False
            )
            
            api_response = api_instance.place_order(body)
            return {"status": "success", "order_id": api_response.order_id}
        except ApiException as e:
            logger.exception("Order placement failed: %s", e)
            return {"status": "error", "message": str(e)}

# Global instance
upstox_client_instance = UpstoxClient()
