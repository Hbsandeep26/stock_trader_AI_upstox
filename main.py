# main.py
"""
Agentic Trading System - Main Entry Point
Upstox Integration with Multi-Strategy AI Traders
"""

import os
import logging
import schedule
import time
import sys
from datetime import datetime
from dotenv import load_dotenv

from agents.orchestrator import run_trading_cycle

# Load environment
load_dotenv()

# Setup logging with UTF-8 encoding to handle emojis/unicode
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('results/trading.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger("main")

def is_market_hours():
    """Check if current time is within market hours (9:15 AM - 3:30 PM IST)"""
    now = datetime.now()
    market_open = now.replace(hour=9, minute=15, second=0, microsecond=0)
    market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)
    
    return market_open <= now <= market_close

def scheduled_trading():
    """Run trading cycle if market is open"""
    if is_market_hours():
        logger.info("Market is open - running trading cycle")
        run_trading_cycle()
    else:
        logger.info("Market is closed - skipping trading cycle")

def main():
    """Main application entry point"""
    logger.info("Agentic Trading System Starting...")  # Removed emoji
    logger.info(f"Plan: {os.getenv('PLAN', 'demo').upper()}")
    logger.info(f"Capital: Rs.{os.getenv('DEFAULT_CAPITAL', '100000')}")  # Removed rupee symbol
    
    # Ensure directories exist
    os.makedirs("results", exist_ok=True)
    os.makedirs("data", exist_ok=True)
    
    print("""
    🚀 Agentic Trading System
    ========================
    
    Choose an option:
    1. Run single trading cycle
    2. Start scheduled trading (every 5 minutes during market hours)
    3. Launch dashboard only
    4. Exit
    """)
    
    choice = input("Enter your choice (1-4): ").strip()
    
    if choice == "1":
        logger.info("Running single trading cycle...")
        run_trading_cycle()
        
    elif choice == "2":
        logger.info("Starting scheduled trading...")
        schedule.every(5).minutes.do(scheduled_trading)
        
        print("Scheduled trading started. Press Ctrl+C to stop.")
        try:
            while True:
                schedule.run_pending()
                time.sleep(60)
        except KeyboardInterrupt:
            logger.info("Scheduled trading stopped by user")
    
    elif choice == "3":
        print("Launching dashboard...")
        os.system("streamlit run ui/dashboard.py")
    
    elif choice == "4":
        print("Goodbye!")
    
    else:
        print("Invalid choice. Please run again.")

if __name__ == "__main__":
    main()
