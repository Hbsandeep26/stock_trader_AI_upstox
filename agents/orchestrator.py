# agents/orchestrator.py
import sys
import os

# Add project root to Python path so imports work
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

import logging
import time
import pandas as pd
from datetime import datetime

from agents.selector_agent import run_selector
from tools.data_fetcher import read_tickers, fetch_realtime_data
from tools.upstox_client import upstox_client_instance

# Import all traders
from agents.traders.scalper import ScalperTrader
from agents.traders.price_action import PriceActionTrader
from agents.traders.fibonacci import FibonacciTrader
from agents.traders.sr_candles import SRCandlesTrader

# Setup logging with UTF-8 encoding
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('results/trading.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger("orchestrator")
RESULTS_CSV = "results/trades_record.csv"

# ... rest of your orchestrator code remains the same



def setup_directories():
    """Ensure required directories exist"""
    os.makedirs("results", exist_ok=True)
    os.makedirs("data", exist_ok=True)

def run_trading_cycle():
    """Execute one complete trading cycle with progress tracking"""
    logger.info("="*50)
    logger.info("Starting trading cycle...")
    logger.info("="*50)
    
    try:
        # Setup
        setup_directories()
        
        # Step 1: Get tickers
        logger.info("Step 1/5: Loading tickers...")
        tickers = read_tickers()
        logger.info(f"[OK] Monitoring {len(tickers)} tickers")  # Changed ✓ to [OK]
        
        if not tickers:
            logger.error("No tickers found in stocks.txt")
            return []
        
        # Step 2: Fetch market data
        logger.info("Step 2/5: Fetching market data...")
        snapshot = fetch_realtime_data(tickers[:5])  # Limit to 5 for speed
        valid_data = len([t for t in snapshot.values() if t.get('price')])
        logger.info(f"[OK] Fetched data for {valid_data}/{len(tickers[:5])} tickers")
        
        if valid_data == 0:
            logger.error("No valid market data fetched")
            return []
        
        # Step 3: Stock selection
        logger.info("Step 3/5: Running stock selector...")
        picks = run_selector(top_n=3)  # Reduce to 3 for faster execution
        logger.info(f"[OK] Selected {len(picks)} stocks: {[p.get('ticker', 'N/A') for p in picks]}")
        
        if not picks:
            logger.warning("No stocks selected by selector")
            return []
        
        # Step 4: Initialize traders
        logger.info("Step 4/5: Initializing trading strategies...")
        traders = [
            PriceActionTrader(capital=100000),
            ScalperTrader(capital=100000),
            FibonacciTrader(capital=100000),
            SRCandlesTrader(capital=100000)
        ]
        logger.info(f"[OK] Initialized {len(traders)} strategies")
        
        # Step 5: Execute strategies
        logger.info("Step 5/5: Executing trading strategies...")
        all_trades = []
        
        for trader in traders:
            logger.info(f"-> Running {trader.name} strategy...")
            
            try:
                start_time = time.time()
                trades = trader.run_and_log(picks, snapshot)
                elapsed = time.time() - start_time
                
                if elapsed > 30:
                    logger.warning(f"{trader.name} took {elapsed:.1f}s (slow)")
                
                logger.info(f"  {trader.name}: Generated {len(trades)} trade signals")
                
                # Process trades
                for trade in trades:
                    if not trade or not trade.get('ticker'):
                        continue
                    
                    symbol = trade['ticker']
                    qty = trade.get('qty', 0)
                    price = trade.get('price', 0)
                    action = trade.get('action', 'HOLD')
                    
                    if action == 'HOLD' or qty == 0:
                        continue
                    
                    logger.info(f"  -> Placing order: {action} {qty} {symbol} @ {price}")
                    
                    # Place order
                    order_response = upstox_client_instance.place_order(
                        symbol=symbol,
                        quantity=qty,
                        price=price,
                        order_type="MARKET",
                        side=action
                    )
                    
                    # Record trade
                    trade_record = {
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "trader": trader.name,
                        "ticker": symbol,
                        "action": action,
                        "qty": qty,
                        "price": price,
                        "order_response": str(order_response),
                        "reason": trade.get("reason", ""),
                        "status": order_response.get("status", "unknown")
                    }
                    
                    all_trades.append(trade_record)
                    logger.info(f"  [OK] Order placed: {order_response.get('status', 'unknown')}")
                
            except Exception as e:
                logger.exception(f"Error in {trader.name} strategy: {e}")
                continue
        
        # Save trades
        if all_trades:
            save_trades_to_csv(all_trades)
            logger.info(f"[OK] Recorded {len(all_trades)} trades to CSV")
        else:
            logger.info("No trades executed this cycle")
        
        logger.info("="*50)
        logger.info(f"Trading cycle completed: {len(all_trades)} trades")
        logger.info("="*50)
        
        return all_trades
        
    except Exception as e:
        logger.exception(f"Trading cycle failed: {e}")
        return []



def save_trades_to_csv(new_trades):
    """Save trades to CSV file"""
    try:
        df_new = pd.DataFrame(new_trades)
        
        if os.path.exists(RESULTS_CSV):
            df_existing = pd.read_csv(RESULTS_CSV)
            df_combined = pd.concat([df_existing, df_new], ignore_index=True)
        else:
            df_combined = df_new
        
        df_combined.to_csv(RESULTS_CSV, index=False)
        
    except Exception as e:
        logger.exception(f"Failed to save trades: {e}")

if __name__ == "__main__":
    run_trading_cycle()
