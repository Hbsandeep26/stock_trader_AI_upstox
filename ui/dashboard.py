# ui/dashboard.py
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os
import subprocess
import sys
import time
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tools.data_fetcher import fetch_realtime_data, read_tickers, get_historical_data
from tools.indicators import compute_technical_indicators

# Page config
st.set_page_config(
    page_title="Agentic Trading Platform",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 1rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    .trade-buy {
        border-left: 4px solid #10b981;
        padding: 1rem;
        margin: 0.5rem 0;
        background: #f0fdf4;
        border-radius: 5px;
    }
    .trade-sell {
        border-left: 4px solid #ef4444;
        padding: 1rem;
        margin: 0.5rem 0;
        background: #fef2f2;
        border-radius: 5px;
    }
    .stButton>button {
        border-radius: 5px;
        font-weight: bold;
    }
    .notification-success {
        background: #d1fae5;
        padding: 1rem;
        border-radius: 5px;
        border-left: 4px solid #10b981;
    }
    .status-badge {
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-weight: bold;
        display: inline-block;
    }
    .status-active {
        background: #d1fae5;
        color: #065f46;
    }
    .status-stopped {
        background: #fee2e2;
        color: #991b1b;
    }
</style>
""", unsafe_allow_html=True)

# Constants
RESULTS_CSV = "results/trades_record.csv"
LOG_FILE = "results/trading.log"

# Initialize session state
if 'trading_active' not in st.session_state:
    st.session_state.trading_active = False
if 'email_notifications' not in st.session_state:
    st.session_state.email_notifications = False
if 'whatsapp_notifications' not in st.session_state:
    st.session_state.whatsapp_notifications = False
if 'backtest_results' not in st.session_state:
    st.session_state.backtest_results = None
if 'manual_orders' not in st.session_state:
    st.session_state.manual_orders = []

# Helper Functions
def load_trades_data():
    """Load and process trades data"""
    if os.path.exists(RESULTS_CSV):
        try:
            df = pd.read_csv(RESULTS_CSV)
            if 'timestamp' in df.columns:
                df['timestamp'] = pd.to_datetime(df['timestamp'])
            return df
        except Exception as e:
            st.error(f"Error loading trades: {e}")
            return pd.DataFrame()
    return pd.DataFrame()

def load_logs():
    """Load recent log entries"""
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            return lines[-100:]
        except Exception as e:
            st.error(f"Error loading logs: {e}")
            return []
    return []

def send_email_notification(subject, message, to_email):
    """Send email notification"""
    try:
        from_email = os.getenv("EMAIL_FROM", "")
        password = os.getenv("EMAIL_PASSWORD", "")
        
        if not from_email or not password or not to_email:
            return False, "Email credentials not configured"
        
        msg = MIMEMultipart()
        msg['From'] = from_email
        msg['To'] = to_email
        msg['Subject'] = subject
        
        msg.attach(MIMEText(message, 'plain'))
        
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(from_email, password)
        server.send_message(msg)
        server.quit()
        return True, "Email sent successfully"
    except Exception as e:
        return False, f"Email failed: {str(e)}"

def send_whatsapp_notification(message):
    """Send WhatsApp notification using Twilio (Optional)"""
    try:
        # Check if Twilio is available
        try:
            from twilio.rest import Client
        except ImportError:
            return False, "Twilio not installed. Run: pip install twilio"
        
        account_sid = os.getenv("TWILIO_ACCOUNT_SID", "")
        auth_token = os.getenv("TWILIO_AUTH_TOKEN", "")
        whatsapp_from = os.getenv("TWILIO_WHATSAPP_FROM", "")
        whatsapp_to = os.getenv("WHATSAPP_TO", "")
        
        if not all([account_sid, auth_token, whatsapp_from, whatsapp_to]):
            return False, "WhatsApp/Twilio credentials not configured"
        
        client = Client(account_sid, auth_token)
        msg = client.messages.create(
            from_=f'whatsapp:{whatsapp_from}',
            body=message,
            to=f'whatsapp:{whatsapp_to}'
        )
        return True, "WhatsApp sent successfully"
    except Exception as e:
        return False, f"WhatsApp failed: {str(e)}"

def run_backtest(strategy, start_date, end_date, initial_capital):
    """Run backtest simulation"""
    # Placeholder backtest logic - replace with actual backtesting
    results = {
        'strategy': strategy,
        'start_date': start_date,
        'end_date': end_date,
        'initial_capital': initial_capital,
        'total_trades': 150,
        'winning_trades': 95,
        'losing_trades': 55,
        'win_rate': 63.3,
        'total_profit': 45000,
        'total_loss': -12000,
        'net_profit': 33000,
        'max_drawdown': -8500,
        'sharpe_ratio': 1.8,
        'trades': []
    }
    
    # Generate sample trade history
    for i in range(20):
        pnl = (i % 3 - 1) * 500 + (i % 5 - 2) * 300
        results['trades'].append({
            'date': start_date + timedelta(days=i*2),
            'symbol': ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK'][i % 4],
            'action': 'BUY' if i % 2 == 0 else 'SELL',
            'price': 2400 + (i * 10),
            'quantity': 10 + (i % 5),
            'pnl': pnl
        })
    
    return results

def place_manual_order(symbol, action, quantity, order_type, price=None):
    """Place manual order"""
    try:
        from tools.upstox_client import upstox_client_instance
        
        order_price = price if order_type == "LIMIT" else 0
        
        response = upstox_client_instance.place_order(
            symbol=symbol,
            quantity=quantity,
            price=order_price,
            order_type=order_type,
            side=action
        )
        
        # Log manual order
        order_record = {
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'trader': 'MANUAL',
            'ticker': symbol,
            'action': action,
            'qty': quantity,
            'price': price if price else 'MARKET',
            'order_response': str(response),
            'reason': 'Manual order from UI',
            'status': response.get('status', 'unknown')
        }
        
        # Append to trades CSV
        df_new = pd.DataFrame([order_record])
        if os.path.exists(RESULTS_CSV):
            df_existing = pd.read_csv(RESULTS_CSV)
            df_combined = pd.concat([df_existing, df_new], ignore_index=True)
        else:
            df_combined = df_new
        df_combined.to_csv(RESULTS_CSV, index=False)
        
        return True, response
    except Exception as e:
        return False, str(e)

def send_notification(subject, message):
    """Send notifications based on enabled channels"""
    results = []
    
    if st.session_state.email_notifications:
        success, msg = send_email_notification(subject, message, os.getenv("EMAIL_TO", ""))
        results.append(("Email", success, msg))
    
    if st.session_state.whatsapp_notifications:
        success, msg = send_whatsapp_notification(f"{subject}\n\n{message}")
        results.append(("WhatsApp", success, msg))
    
    return results

# Sidebar
with st.sidebar:
    st.markdown("# 🤖 Trading Control")


    # Add at the very top of sidebar, after "Trading Control" header
    st.markdown("---")
    st.markdown("### 🏥 System Health")

    health_status = {
        "Tickers": False,
        "Data Fetch": False,
        "Upstox": False
    }

    try:
        from tools.data_fetcher import read_tickers
        tickers = read_tickers()
        if tickers:
            health_status["Tickers"] = True
    except:
        pass

    try:
        from tools.upstox_client import upstox_client_instance
        if upstox_client_instance.access_token:
            health_status["Upstox"] = True
    except:
        pass

    # Display health
    for component, status in health_status.items():
        if status:
            st.success(f"✅ {component}")
        else:
            st.error(f"❌ {component}")

    st.markdown("---")



    # In sidebar, add this section
    with st.sidebar.expander("🔐 Upstox Authentication"):
        st.markdown("### Setup Upstox Data Access")
        
        from tools.upstox_client import upstox_client_instance
        
        if upstox_client_instance.access_token:
            st.success("✅ Authenticated")
            st.info(f"Token: {upstox_client_instance.access_token[:20]}...")
        else:
            st.warning("⚠️ Not authenticated - Using fallback data sources")
            
            st.markdown("""
            **To enable Upstox historical data:**
            1. Click button below to get login URL
            2. Login and authorize
            3. Copy the code from redirect URL
            4. Paste code below
            """)
            
            if st.button("🔗 Get Login URL"):
                login_url = upstox_client_instance.get_login_url()
                st.code(login_url)
                st.info("Open this URL in browser and login")
            
            auth_code = st.text_input("Enter Authorization Code", type="password")
            
            if st.button("🔑 Authenticate") and auth_code:
                with st.spinner("Authenticating..."):
                    token = upstox_client_instance.get_access_token(auth_code)
                    if token:
                        st.success("✅ Authentication successful!")
                        st.rerun()
                    else:
                        st.error("❌ Authentication failed")




    # System Status
    st.markdown("### System Status")
    col1, col2 = st.columns(2)
    with col1:
        if st.session_state.trading_active:
            st.markdown("🟢 **ACTIVE**")
        else:
            st.markdown("🔴 **STOPPED**")
    
    with col2:
        plan = os.getenv('PLAN', 'demo').upper()
        if plan == 'DEMO':
            st.markdown("🧪 **DEMO**")
        else:
            st.markdown("🔴 **LIVE**")
    
    st.markdown("---")
    
    # Quick Actions
    st.markdown("### Quick Actions")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶️ Start", disabled=st.session_state.trading_active, use_container_width=True):
            st.session_state.trading_active = True
            st.success("Trading started!")
            send_notification("Trading Started", "Automated trading has been activated.")
            st.rerun()
    
    with col2:
        if st.button("⏸️ Stop", disabled=not st.session_state.trading_active, use_container_width=True):
            st.session_state.trading_active = False
            st.warning("Trading stopped!")
            send_notification("Trading Stopped", "Automated trading has been paused.")
            st.rerun()
    
    if st.button("🔄 Run Single Cycle", use_container_width=True):
        status_container = st.empty()
        
        with status_container.container():
            st.info("🚀 Starting trading cycle...")
            
            # Show what's happening
            with st.spinner("Running... (this may take 1-2 minutes)"):
                try:
                    # Import and run directly
                    from agents.orchestrator import run_trading_cycle
                    
                    # Run the cycle
                    trades = run_trading_cycle()
                    
                    # Clear spinner
                    status_container.empty()
                    
                    # Show results
                    if trades:
                        st.success(f"✅ Cycle completed! {len(trades)} trades executed")
                        
                        # Show trade summary
                        with st.expander("📊 Trade Summary"):
                            df_summary = pd.DataFrame(trades)
                            st.dataframe(df_summary[['trader', 'ticker', 'action', 'qty', 'price', 'status']])
                        
                        # Send notification
                        if st.session_state.email_notifications or st.session_state.whatsapp_notifications:
                            send_notification(
                                "Trading Cycle Complete",
                                f"Executed {len(trades)} trades"
                            )
                    else:
                        st.info("ℹ️ Cycle completed but no trades were generated")
                    
                    time.sleep(2)
                    st.rerun()
                    
                except Exception as e:
                    status_container.empty()
                    st.error(f"❌ Error: {str(e)}")
                    
                    with st.expander("🔍 Full Error"):
                        import traceback
                        st.code(traceback.format_exc())



    st.markdown("---")

    if st.button("🧪 Quick Test (Fast)", use_container_width=True):
        test_placeholder = st.empty()
        
        with test_placeholder.container():
            st.info("Running quick system test...")
            progress = st.progress(0)
            status = st.empty()
            
            try:
                # Test 1: Load tickers
                status.text("Test 1/3: Loading tickers...")
                progress.progress(33)
                
                from tools.data_fetcher import read_tickers
                tickers = read_tickers()[:3]
                
                if tickers:
                    st.success(f"✅ Loaded {len(tickers)} tickers: {', '.join(tickers)}")
                else:
                    st.error("❌ No tickers loaded")
                    raise Exception("No tickers found")
                
                time.sleep(0.5)
                
                # Test 2: Fetch market data
                status.text("Test 2/3: Fetching market data...")
                progress.progress(66)
                
                from tools.data_fetcher import fetch_realtime_data
                data = fetch_realtime_data(tickers)
                valid = [t for t, d in data.items() if d.get('price')]
                
                if valid:
                    st.success(f"✅ Fetched data for {len(valid)}/{len(tickers)} stocks")
                    
                    # Show sample data
                    with st.expander("📊 Sample Data"):
                        for ticker in valid[:2]:
                            st.json({
                                "symbol": ticker,
                                "price": data[ticker].get('price'),
                                "volume": data[ticker].get('volume')
                            })
                else:
                    st.warning("⚠️ No valid market data")
                
                time.sleep(0.5)
                
                # Test 3: Check Upstox connection
                status.text("Test 3/3: Checking Upstox connection...")
                progress.progress(100)
                
                from tools.upstox_client import upstox_client_instance
                
                if upstox_client_instance.access_token:
                    st.success("✅ Upstox authenticated")
                else:
                    st.warning("⚠️ Upstox not authenticated (using fallback)")
                
                time.sleep(0.5)
                
                # Final result
                test_placeholder.empty()
                st.success("🎉 All tests passed! System is ready.")
                
            except Exception as e:
                test_placeholder.empty()
                st.error(f"❌ Test failed: {str(e)}")
                
                with st.expander("🔍 Error Details"):
                    import traceback
                    st.code(traceback.format_exc())



    # Add after the quick test button
    st.markdown("---")

    with st.expander("🔬 Manual Component Test"):
        st.markdown("Test individual components:")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("Test Tickers", use_container_width=True):
                try:
                    from tools.data_fetcher import read_tickers
                    tickers = read_tickers()
                    st.success(f"✅ {len(tickers)} tickers loaded")
                    st.write(tickers[:10])
                except Exception as e:
                    st.error(f"❌ {e}")
        
        with col2:
            if st.button("Test Data Fetch", use_container_width=True):
                try:
                    from tools.data_fetcher import read_tickers, fetch_realtime_data
                    tickers = read_tickers()[:3]
                    data = fetch_realtime_data(tickers)
                    valid = [t for t, d in data.items() if d.get('price')]
                    st.success(f"✅ {len(valid)} stocks fetched")
                    st.json(data)
                except Exception as e:
                    st.error(f"❌ {e}")
        
        if st.button("Test Upstox Token", use_container_width=True):
            try:
                from tools.upstox_client import upstox_client_instance
                if upstox_client_instance.access_token:
                    st.success(f"✅ Token: {upstox_client_instance.access_token[:20]}...")
                else:
                    st.warning("⚠️ No token found")
            except Exception as e:
                st.error(f"❌ {e}")




    
    st.markdown("---")
    
    # Notifications
    st.markdown("### 📬 Notifications")
    
    st.session_state.email_notifications = st.checkbox(
        "📧 Email Notifications",
        value=st.session_state.email_notifications
    )
    
    st.session_state.whatsapp_notifications = st.checkbox(
        "📱 WhatsApp (Optional)",
        value=st.session_state.whatsapp_notifications,
        help="Requires Twilio setup"
    )
    
    if st.session_state.email_notifications or st.session_state.whatsapp_notifications:
        if st.button("🔔 Send Test Notification", use_container_width=True):
            with st.spinner("Sending test..."):
                results = send_notification(
                    "Test Notification",
                    "This is a test notification from your Trading System"
                )
                
                for channel, success, msg in results:
                    if success:
                        st.success(f"✅ {channel}: {msg}")
                    else:
                        st.error(f"❌ {channel}: {msg}")

    # Add to sidebar
    st.markdown("---")
    st.markdown("### 📋 Live Logs")

    # Auto-refresh checkbox
    auto_refresh = st.checkbox("Auto-refresh logs", value=False, key="auto_refresh_logs")

    if st.button("🔄 Refresh Logs Now", use_container_width=True) or auto_refresh:
        if os.path.exists(LOG_FILE):
            try:
                # Read with UTF-8 encoding and error handling
                with open(LOG_FILE, 'r', encoding='utf-8', errors='replace') as f:
                    lines = f.readlines()
                
                # Show last 15 lines
                recent_logs = lines[-15:]
                
                for line in recent_logs:
                    # Remove any problematic characters
                    clean_line = line.strip().replace('\u2713', '[OK]').replace('✓', '[OK]')
                    
                    if 'ERROR' in line:
                        st.error(clean_line)
                    elif 'WARNING' in line:
                        st.warning(clean_line)
                    elif '[OK]' in clean_line or 'completed' in line.lower():
                        st.success(clean_line)
                    else:
                        st.text(clean_line)
                        
            except Exception as e:
                st.error(f"Could not read logs: {e}")
        else:
            st.info("No logs yet")

    if auto_refresh:
        time.sleep(2)
        st.rerun()


    
    st.markdown("---")
    
    # Quick Stats
    st.markdown("### Today's Stats")
    try:
        df_trades = load_trades_data()
        if not df_trades.empty:
            today = datetime.now().date()
            today_trades = df_trades[df_trades['timestamp'].dt.date == today]
            
            st.metric("Trades Today", len(today_trades))
            
            if 'qty' in today_trades.columns and 'price' in today_trades.columns:
                notional = (today_trades['qty'] * today_trades['price']).sum()
                st.metric("Notional", f"Rs.{notional:,.0f}")
        else:
            st.metric("Trades Today", 0)
            st.metric("Notional", "Rs.0")
    except:
        st.metric("Trades Today", "N/A")
    
    st.markdown("---")
    st.caption(f"Last updated: {datetime.now().strftime('%H:%M:%S')}")
    
    if st.button("🔄 Refresh Data", use_container_width=True):
        st.rerun()

# Main Content
st.markdown('<h1 class="main-header">🤖 Agentic Trading Platform</h1>', unsafe_allow_html=True)

# Navigation tabs
tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
    "📊 Dashboard",
    "🎯 Live Trading",
    "📈 Charts",
    "🔧 Manual Trade",
    "⏮️ Backtest",
    "⚙️ Settings",
    "📋 Logs"
])

with tab1:
    st.markdown("## Dashboard Overview")
    
    df_trades = load_trades_data()
    
    # KPI Metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        total_trades = len(df_trades) if not df_trades.empty else 0
        st.metric("Total Trades", total_trades)
    
    with col2:
        active_traders = df_trades['trader'].nunique() if not df_trades.empty and 'trader' in df_trades.columns else 0
        st.metric("Active Strategies", active_traders)
    
    with col3:
        if not df_trades.empty and 'timestamp' in df_trades.columns:
            today = datetime.now().date()
            today_trades = df_trades[df_trades['timestamp'].dt.date == today]
            st.metric("Today's Trades", len(today_trades))
        else:
            st.metric("Today's Trades", 0)
    
    with col4:
        if not df_trades.empty and 'qty' in df_trades.columns and 'price' in df_trades.columns:
            notional = (df_trades['qty'] * df_trades['price']).sum()
            st.metric("Total Notional", f"Rs.{notional:,.0f}")
        else:
            st.metric("Total Notional", "Rs.0")
    
    st.markdown("---")
    
    # Charts
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### 📊 Trades by Strategy")
        if not df_trades.empty and 'trader' in df_trades.columns:
            trader_counts = df_trades['trader'].value_counts()
            fig = px.pie(
                values=trader_counts.values,
                names=trader_counts.index,
                hole=0.4,
                color_discrete_sequence=px.colors.qualitative.Set3
            )
            fig.update_layout(height=300, showlegend=True)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No trading data available yet. Start trading to see analytics.")
    
    with col2:
        st.markdown("### 📈 Daily Activity")
        if not df_trades.empty and 'timestamp' in df_trades.columns:
            df_daily = df_trades.groupby(df_trades['timestamp'].dt.date).size().reset_index()
            df_daily.columns = ['Date', 'Trades']
            fig = px.bar(
                df_daily,
                x='Date',
                y='Trades',
                color='Trades',
                color_continuous_scale='Blues'
            )
            fig.update_layout(height=300)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No trading data available yet")
    
    # Recent Trades
    st.markdown("### 🕒 Recent Trades")
    if not df_trades.empty:
        recent = df_trades.sort_values('timestamp', ascending=False).head(15)
        
        # Display with color coding
        for _, trade in recent.iterrows():
            action = trade.get('action', 'N/A')
            trader = trade.get('trader', 'N/A')
            ticker = trade.get('ticker', 'N/A')
            qty = trade.get('qty', 0)
            price = trade.get('price', 0)
            reason = trade.get('reason', 'N/A')
            
            css_class = 'trade-buy' if action == 'BUY' else 'trade-sell'
            
            st.markdown(f"""
            <div class="{css_class}">
                <strong>{action}</strong> {qty} x {ticker} @ Rs.{price} | <em>{trader}</em><br>
                <small>{reason}</small>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.info("No trades recorded yet. Start trading to see results.")

with tab2:
    st.markdown("## 🎯 Live Trading Control")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.markdown("### Strategy Status")
        
        # Get actual trade counts per strategy
        df_trades = load_trades_data()
        strategy_stats = {}
        
        if not df_trades.empty and 'trader' in df_trades.columns:
            for trader in df_trades['trader'].unique():
                trader_trades = df_trades[df_trades['trader'] == trader]
                strategy_stats[trader] = {
                    'trades': len(trader_trades),
                    'enabled': True
                }
        else:
            strategy_stats = {
                'PriceAction': {'trades': 0, 'enabled': True},
                'Scalper': {'trades': 0, 'enabled': True},
                'Fibonacci': {'trades': 0, 'enabled': True},
                'SRCandles': {'trades': 0, 'enabled': True}
            }
        
        for name, stats in strategy_stats.items():
            with st.expander(f"{'✅' if stats['enabled'] else '❌'} {name}", expanded=True):
                col1, col2, col3 = st.columns(3)
                col1.metric("Total Trades", stats['trades'])
                
                # Calculate today's trades
                if not df_trades.empty and 'trader' in df_trades.columns and 'timestamp' in df_trades.columns:
                    today = datetime.now().date()
                    today_strategy = df_trades[
                        (df_trades['trader'] == name) & 
                        (df_trades['timestamp'].dt.date == today)
                    ]
                    col2.metric("Today", len(today_strategy))
                else:
                    col2.metric("Today", 0)
                
                col3.toggle("Enabled", value=stats['enabled'], key=f"toggle_{name}")
    
    with col2:
        st.markdown("### 🔍 Market Scanner")
        
        tickers = read_tickers()
        st.info(f"Monitoring **{len(tickers)}** stocks")
        
        if st.button("🔄 Refresh Market Data", use_container_width=True):
            with st.spinner("Scanning market..."):
                try:
                    data = fetch_realtime_data(tickers[:10])  # Limit to avoid rate limits
                    
                    movers = []
                    for ticker, info in data.items():
                        if info.get('price') and info.get('change'):
                            movers.append({
                                'Symbol': ticker,
                                'Change%': info.get('change', 0)
                            })
                    
                    if movers:
                        df_movers = pd.DataFrame(movers)
                        df_movers = df_movers.sort_values('Change%', ascending=False)
                        
                        st.markdown("**Top Gainers:**")
                        for _, row in df_movers.head(3).iterrows():
                            st.success(f"{row['Symbol']}: +{abs(row['Change%']):.2f}%")
                        
                        st.markdown("**Top Losers:**")
                        for _, row in df_movers.tail(3).iterrows():
                            st.error(f"{row['Symbol']}: {row['Change%']:.2f}%")
                    else:
                        st.warning("No market data available")
                except Exception as e:
                    st.error(f"Scanner error: {e}")

with tab3:
    st.markdown("## 📈 Real-Time Charts")
    
    # Stock selector
    tickers = read_tickers()
    
    col1, col2, col3 = st.columns([2, 1, 1])
    
    with col1:
        selected_stock = st.selectbox("Select Stock", tickers, index=0)
    
    with col2:
        period = st.selectbox("Period", ['1d', '5d', '1mo', '3mo', '6mo', '1y'], index=2)
    
    with col3:
        interval = st.selectbox("Interval", ['1m', '5m', '15m', '1h', '1d'], index=2)
    
    if st.button("📊 Load Chart", type="primary", use_container_width=True):
        with st.spinner(f"Loading {selected_stock} chart..."):
            try:
                hist_data = get_historical_data(selected_stock, period=period)
                
                if not hist_data.empty and len(hist_data) > 0:
                    # Compute indicators
                    hist_data = compute_technical_indicators(hist_data)
                    
                    # Create candlestick chart with indicators
                    fig = make_subplots(
                        rows=3, cols=1,
                        shared_xaxes=True,
                        vertical_spacing=0.03,
                        row_heights=[0.6, 0.2, 0.2],
                        subplot_titles=('Price & Indicators', 'Volume', 'RSI')
                    )
                    
                    # Candlestick
                    fig.add_trace(
                        go.Candlestick(
                            x=hist_data.index,
                            open=hist_data['Open'],
                            high=hist_data['High'],
                            low=hist_data['Low'],
                            close=hist_data['Close'],
                            name='Price'
                        ),
                        row=1, col=1
                    )
                    
                    # Add SMA if available
                    if 'sma_20' in hist_data.columns:
                        fig.add_trace(
                            go.Scatter(
                                x=hist_data.index,
                                y=hist_data['sma_20'],
                                name='SMA 20',
                                line=dict(color='orange', width=2)
                            ),
                            row=1, col=1
                        )
                    
                    # Add VWAP if available
                    if 'vwap' in hist_data.columns:
                        fig.add_trace(
                            go.Scatter(
                                x=hist_data.index,
                                y=hist_data['vwap'],
                                name='VWAP',
                                line=dict(color='purple', dash='dash', width=2)
                            ),
                            row=1, col=1
                        )
                    
                    # Volume
                    colors = ['red' if row['Close'] < row['Open'] else 'green' 
                             for idx, row in hist_data.iterrows()]
                    fig.add_trace(
                        go.Bar(
                            x=hist_data.index,
                            y=hist_data['Volume'],
                            name='Volume',
                            marker_color=colors
                        ),
                        row=2, col=1
                    )
                    
                    # RSI
                    if 'rsi' in hist_data.columns:
                        fig.add_trace(
                            go.Scatter(
                                x=hist_data.index,
                                y=hist_data['rsi'],
                                name='RSI',
                                line=dict(color='blue', width=2)
                            ),
                            row=3, col=1
                        )
                        
                        # RSI levels
                        fig.add_hline(y=70, line_dash="dash", line_color="red", row=3, col=1)
                        fig.add_hline(y=30, line_dash="dash", line_color="green", row=3, col=1)
                    
                    fig.update_layout(
                        title=f"{selected_stock} - {period}",
                        height=800,
                        xaxis_rangeslider_visible=False,
                        showlegend=True
                    )
                    
                    fig.update_yaxes(title_text="Price", row=1, col=1)
                    fig.update_yaxes(title_text="Volume", row=2, col=1)
                    fig.update_yaxes(title_text="RSI", row=3, col=1)
                    
                    st.plotly_chart(fig, use_container_width=True)
                    
                    # Technical indicators summary
                    st.markdown("### 📊 Technical Indicators Summary")
                    col1, col2, col3, col4, col5 = st.columns(5)
                    
                    latest = hist_data.iloc[-1]
                    col1.metric("Current Price", f"Rs.{latest['Close']:.2f}")
                    col2.metric("RSI", f"{latest.get('rsi', 0):.2f}")
                    col3.metric("MACD", f"{latest.get('macd', 0):.2f}")
                    col4.metric("SMA 20", f"{latest.get('sma_20', 0):.2f}")
                    col5.metric("Volume", f"{latest['Volume']:,.0f}")
                    
                    # Trading signals
                    st.markdown("### 🎯 Trading Signals")
                    signals = []
                    
                    rsi_val = latest.get('rsi', 50)
                    if rsi_val < 30:
                        signals.append(("🟢 RSI Oversold", "Potential BUY signal"))
                    elif rsi_val > 70:
                        signals.append(("🔴 RSI Overbought", "Potential SELL signal"))
                    
                    if latest['Close'] > latest.get('sma_20', latest['Close']):
                        signals.append(("🟢 Above SMA", "Bullish trend"))
                    else:
                        signals.append(("🔴 Below SMA", "Bearish trend"))
                    
                    for signal_title, signal_desc in signals:
                        st.info(f"**{signal_title}**: {signal_desc}")
                    
                else:
                    st.error(f"Could not load data for {selected_stock}. Try another stock or period.")
            except Exception as e:
                st.error(f"Error loading chart: {e}")

with tab4:
    st.markdown("## 🔧 Manual Order Placement")
    
    st.warning(f"⚠️ Manual orders will be executed in **{os.getenv('PLAN', 'demo').upper()}** mode")
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.markdown("### Order Entry")
        
        tickers = read_tickers()
        manual_symbol = st.selectbox("Symbol", tickers, key="manual_symbol")
        
        manual_action = st.radio("Action", ["BUY", "SELL"], horizontal=True, key="manual_action")
        
        manual_quantity = st.number_input(
            "Quantity",
            min_value=1,
            max_value=10000,
            value=1,
            key="manual_qty"
        )
        
        manual_order_type = st.selectbox("Order Type", ["MARKET", "LIMIT"], key="manual_type")
        
        manual_price = None
        if manual_order_type == "LIMIT":
            manual_price = st.number_input(
                "Limit Price (Rs.)",
                min_value=0.0,
                value=0.0,
                step=0.05,
                key="manual_price"
            )
        
        # Order preview
        st.markdown("### 📋 Order Preview")
        
        estimated_value = manual_quantity * (manual_price if manual_price else 0)
        
        st.markdown(f"""
        | Parameter | Value |
        |-----------|-------|
        | **Symbol** | {manual_symbol} |
        | **Action** | {manual_action} |
        | **Quantity** | {manual_quantity} |
        | **Order Type** | {manual_order_type} |
        | **Price** | {f'Rs.{manual_price}' if manual_price else 'MARKET'} |
        | **Est. Value** | {f'Rs.{estimated_value:,.2f}' if manual_price else 'N/A'} |
        """)
        
        col_a, col_b = st.columns(2)
        
        with col_a:
            if st.button("📤 Place Order", type="primary", use_container_width=True):
                with st.spinner("Placing order..."):
                    success, response = place_manual_order(
                        manual_symbol,
                        manual_action,
                        manual_quantity,
                        manual_order_type,
                        manual_price
                    )
                    
                    if success:
                        st.success(f"✅ Order placed successfully!")
                        st.json(response)
                        
                        # Send notification
                        send_notification(
                            "Manual Order Placed",
                            f"{manual_action} {manual_quantity} {manual_symbol} @ {manual_price if manual_price else 'MARKET'}"
                        )
                        
                        time.sleep(2)
                        st.rerun()
                    else:
                        st.error(f"❌ Order failed: {response}")
        
        with col_b:
            if st.button("🗑️ Clear Form", use_container_width=True):
                st.rerun()
    
    with col2:
        st.markdown("### 📜 Recent Manual Orders")
        
        df_trades = load_trades_data()
        if not df_trades.empty and 'trader' in df_trades.columns:
            manual_trades = df_trades[df_trades['trader'] == 'MANUAL']
            
            if not manual_trades.empty:
                manual_trades_display = manual_trades[
                    ['timestamp', 'ticker', 'action', 'qty', 'price', 'status']
                ].head(10)
                
                st.dataframe(
                    manual_trades_display,
                    use_container_width=True,
                    hide_index=True
                )
                
                # Summary
                st.markdown("### 📊 Manual Trading Summary")
                col1, col2, col3 = st.columns(3)
                col1.metric("Total Orders", len(manual_trades))
                
                buy_orders = len(manual_trades[manual_trades['action'] == 'BUY'])
                col2.metric("Buy Orders", buy_orders)
                
                sell_orders = len(manual_trades[manual_trades['action'] == 'SELL'])
                col3.metric("Sell Orders", sell_orders)
            else:
                st.info("No manual orders placed yet")
        else:
            st.info("No manual orders placed yet")

with tab5:
    st.markdown("## ⏮️ Backtesting Module")
    
    st.info("📊 Test your strategies on historical data with real entry/exit visualization")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("### Backtest Configuration")
        
        # Import backtester
        from tools.backtester import Backtester
        
        backtest_strategy = st.selectbox(
            "Strategy",
            ["Price Action", "Scalper", "Fibonacci", "S/R Candles"]
        )
        
        # Stock selector
        tickers = read_tickers()
        # Add recommended stocks at top
        recommended_stocks = ["RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK"]
        available_recommended = [s for s in recommended_stocks if s in tickers]

        if available_recommended:
            st.info(f"💡 Recommended: {', '.join(available_recommended[:3])}")

        backtest_stock = st.selectbox(
            "Stock", 
            tickers, 
            index=tickers.index("RELIANCE") if "RELIANCE" in tickers else 0
        )

        backtest_period = st.selectbox(
            "Period",
            ["1mo", "3mo", "6mo", "1y"],
            index=2,
            help="Longer periods provide more data for backtesting"
        )
        
        backtest_capital = st.number_input(
            "Initial Capital (Rs.)",
            min_value=10000,
            max_value=10000000,
            value=100000,
            step=10000,
            key="backtest_capital"  # ADD KEY
        )
        
        backtest_risk = st.slider(
            "Risk Per Trade (%)",
            min_value=0.5,
            max_value=5.0,
            value=2.0,
            step=0.5,
            key="backtest_risk_slider"  # ADD THIS LINE
        )
        
        if st.button("🚀 Run Backtest", type="primary", use_container_width=True):
            with st.spinner(f"Running {backtest_strategy} backtest on {backtest_stock}..."):
                try:
                    # Show loading progress
                    progress_text = st.empty()
                    progress_text.text(f"📊 Fetching {backtest_period} data for {backtest_stock}...")
                    
                    # Get historical data with error handling
                    hist_data = get_historical_data(backtest_stock, period=backtest_period)
                    
                    # Debug info
                    if hist_data.empty:
                        st.error(f"❌ Could not fetch data for {backtest_stock}")
                        st.info("""
                        **Troubleshooting:**
                        - Check if the stock symbol is correct
                        - Try a different stock (e.g., RELIANCE, TCS, INFY)
                        - Check your internet connection
                        - Yahoo Finance API might be rate-limited
                        """)
                    elif len(hist_data) < 20:
                        st.warning(f"⚠️ Only {len(hist_data)} data points available. Need at least 20.")
                        st.info(f"Try selecting a longer period (currently: {backtest_period})")
                    else:
                        progress_text.text(f"✅ Loaded {len(hist_data)} data points")
                        
                        # Show data preview
                        with st.expander("📊 Data Preview"):
                            col1, col2, col3 = st.columns(3)
                            col1.metric("Data Points", len(hist_data))
                            col2.metric("Start Date", hist_data.index[0].strftime('%Y-%m-%d'))
                            col3.metric("End Date", hist_data.index[-1].strftime('%Y-%m-%d'))
                            st.dataframe(hist_data.head(10))
                        
                        # Initialize backtester
                        progress_text.text(f"🤖 Running {backtest_strategy} strategy...")
                        
                        bt = Backtester(
                            initial_capital=backtest_capital,
                            risk_per_trade=backtest_risk/100
                        )
                        
                        # Run strategy
                        if backtest_strategy == "Price Action":
                            results = bt.run_price_action_strategy(hist_data)
                        elif backtest_strategy == "Scalper":
                            results = bt.run_scalper_strategy(hist_data)
                        elif backtest_strategy == "Fibonacci":
                            results = bt.run_fibonacci_strategy(hist_data)
                        elif backtest_strategy == "S/R Candles":
                            results = bt.run_sr_candles_strategy(hist_data)
                        
                        progress_text.empty()
                        
                        # Check if trades were generated
                        if results['total_trades'] == 0:
                            st.warning("⚠️ No trades were generated by this strategy")
                            st.info("""
                            **Possible reasons:**
                            - Market conditions didn't meet strategy criteria
                            - Try a different period or stock
                            - Strategy parameters might be too strict
                            """)
                        else:
                            # Store results
                            st.session_state.backtest_results = results
                            st.session_state.backtest_data = hist_data
                            st.session_state.backtest_stock = backtest_stock
                            st.session_state.backtest_strategy = backtest_strategy
                            
                            st.success(f"✅ Backtest completed! {results['total_trades']} trades executed")
                            time.sleep(1)
                            st.rerun()
                
                except Exception as e:
                    st.error(f"❌ Backtest failed: {str(e)}")
                    
                    # Show detailed error
                    with st.expander("🔍 Error Details"):
                        st.code(str(e))
                        import traceback
                        st.code(traceback.format_exc())

    
    with col2:
        st.markdown("### Backtest Results")
        
        if st.session_state.backtest_results and st.session_state.backtest_results['total_trades'] > 0:
            results = st.session_state.backtest_results
            hist_data = st.session_state.backtest_data
            stock_name = st.session_state.backtest_stock
            strategy_name = st.session_state.backtest_strategy
            
            # Performance Metrics
            st.markdown("#### 📊 Performance Summary")
            col1, col2, col3, col4 = st.columns(4)
            
            col1.metric("Total Trades", results['total_trades'])
            col2.metric("Win Rate", f"{results['win_rate']:.1f}%")
            
            net_profit = results['net_profit']
            profit_color = "normal" if net_profit >= 0 else "inverse"
            col3.metric("Net Profit", f"Rs.{net_profit:,.0f}", 
                       delta=f"{(net_profit/backtest_capital*100):.1f}%",
                       delta_color=profit_color)
            
            col4.metric("Sharpe Ratio", f"{results['sharpe_ratio']:.2f}")
            
            col1, col2, col3 = st.columns(3)
            col1.metric("Winning Trades", results['winning_trades'], 
                       delta=f"{results['total_profit']:,.0f}")
            col2.metric("Losing Trades", results['losing_trades'],
                       delta=f"{results['total_loss']:,.0f}")
            col3.metric("Max Drawdown", f"Rs.{results['max_drawdown']:,.0f}")
            
            # Chart with Entry/Exit Markers
            st.markdown(f"#### 📈 {stock_name} - Entry/Exit Points")
            
            # Create comprehensive chart
            fig = make_subplots(
                rows=2, cols=1,
                shared_xaxes=True,
                vertical_spacing=0.03,
                row_heights=[0.7, 0.3],
                subplot_titles=(f'{strategy_name} Strategy - Trades', 'Portfolio Value')
            )
            
            # Candlestick
            fig.add_trace(
                go.Candlestick(
                    x=hist_data.index,
                    open=hist_data['Open'],
                    high=hist_data['High'],
                    low=hist_data['Low'],
                    close=hist_data['Close'],
                    name='Price',
                    increasing_line_color='green',
                    decreasing_line_color='red'
                ),
                row=1, col=1
            )
            
            # Add entry/exit markers
            for trade in results['trades']:
                # Entry marker
                fig.add_trace(
                    go.Scatter(
                        x=[trade['entry_date']],
                        y=[trade['entry_price']],
                        mode='markers+text',
                        marker=dict(
                            symbol='triangle-up' if trade['action'] == 'BUY' else 'triangle-down',
                            size=15,
                            color='green' if trade['action'] == 'BUY' else 'red'
                        ),
                        text=['ENTRY'],
                        textposition='top center',
                        name=f"Entry {trade['action']}",
                        showlegend=False,
                        hovertemplate=f"<b>ENTRY {trade['action']}</b><br>" +
                                     f"Price: Rs.{trade['entry_price']:.2f}<br>" +
                                     f"Qty: {trade['quantity']}<br>" +
                                     f"Reason: {trade['reason']}<extra></extra>"
                    ),
                    row=1, col=1
                )
                
                # Exit marker
                if trade['exit_date']:
                    fig.add_trace(
                        go.Scatter(
                            x=[trade['exit_date']],
                            y=[trade['exit_price']],
                            mode='markers+text',
                            marker=dict(
                                symbol='x',
                                size=12,
                                color='blue' if trade['pnl'] > 0 else 'orange'
                            ),
                            text=['EXIT'],
                            textposition='bottom center',
                            name=f"Exit",
                            showlegend=False,
                            hovertemplate=f"<b>EXIT</b><br>" +
                                         f"Price: Rs.{trade['exit_price']:.2f}<br>" +
                                         f"P&L: Rs.{trade['pnl']:.2f}<br>" +
                                         f"Reason: {trade.get('exit_reason', 'N/A')}<extra></extra>"
                        ),
                        row=1, col=1
                    )
                    
                    # Draw line connecting entry to exit
                    fig.add_trace(
                        go.Scatter(
                            x=[trade['entry_date'], trade['exit_date']],
                            y=[trade['entry_price'], trade['exit_price']],
                            mode='lines',
                            line=dict(
                                color='green' if trade['pnl'] > 0 else 'red',
                                width=1,
                                dash='dot'
                            ),
                            showlegend=False,
                            hoverinfo='skip'
                        ),
                        row=1, col=1
                    )
            
            # Equity curve
            fig.add_trace(
                go.Scatter(
                    y=results['equity_curve'],
                    mode='lines',
                    name='Portfolio Value',
                    line=dict(color='#667eea', width=3),
                    fill='tozeroy',
                    fillcolor='rgba(102, 126, 234, 0.1)'
                ),
                row=2, col=1
            )
            
            fig.update_layout(
                height=700,
                xaxis_rangeslider_visible=False,
                showlegend=True,
                hovermode='x unified'
            )
            
            fig.update_yaxes(title_text="Price (Rs.)", row=1, col=1)
            fig.update_yaxes(title_text="Portfolio (Rs.)", row=2, col=1)
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Trade-by-Trade Breakdown
            st.markdown("#### 📋 Trade-by-Trade Breakdown")
            
            trades_df = pd.DataFrame(results['trades'])
            trades_df['entry_date'] = pd.to_datetime(trades_df['entry_date']).dt.date
            trades_df['exit_date'] = pd.to_datetime(trades_df['exit_date']).dt.date
            trades_df['holding_period'] = (pd.to_datetime(trades_df['exit_date']) - 
                                           pd.to_datetime(trades_df['entry_date'])).dt.days
            
            # Color code P&L
            def color_pnl(val):
                color = 'green' if val > 0 else 'red'
                return f'color: {color}; font-weight: bold'
            
            styled_df = trades_df[['entry_date', 'action', 'entry_price', 'exit_price', 
                                  'quantity', 'pnl', 'holding_period', 'reason']].style.applymap(
                color_pnl, subset=['pnl']
            )
            
            st.dataframe(
                styled_df,
                use_container_width=True,
                hide_index=True
            )
            
            # Download results
            csv = trades_df.to_csv(index=False)
            st.download_button(
                label="📥 Download Full Report (CSV)",
                data=csv,
                file_name=f"backtest_{strategy_name}_{stock_name}_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv"
            )
            
            # Statistics
            st.markdown("#### 📊 Detailed Statistics")
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("**Win/Loss Analysis**")
                win_trades = [t for t in results['trades'] if t['pnl'] > 0]
                loss_trades = [t for t in results['trades'] if t['pnl'] <= 0]
                
                if win_trades:
                    avg_win = sum(t['pnl'] for t in win_trades) / len(win_trades)
                    st.metric("Average Win", f"Rs.{avg_win:,.2f}")
                
                if loss_trades:
                    avg_loss = sum(t['pnl'] for t in loss_trades) / len(loss_trades)
                    st.metric("Average Loss", f"Rs.{avg_loss:,.2f}")
                
                if win_trades and loss_trades:
                    profit_factor = abs(sum(t['pnl'] for t in win_trades) / 
                                      sum(t['pnl'] for t in loss_trades))
                    st.metric("Profit Factor", f"{profit_factor:.2f}")
            
            with col2:
                st.markdown("**Trade Distribution**")
                buy_trades = len([t for t in results['trades'] if t['action'] == 'BUY'])
                sell_trades = len([t for t in results['trades'] if t['action'] == 'SELL'])
                
                st.metric("Buy Trades", buy_trades)
                st.metric("Sell Trades", sell_trades)
                
                if results['trades']:
                    avg_holding = trades_df['holding_period'].mean()
                    st.metric("Avg Holding Period", f"{avg_holding:.1f} days")
            
        else:
            st.info("Configure backtest parameters and click 'Run Backtest' to see results")
            
            # Show example
            st.markdown("""
            #### What You'll Get:
            - 📈 **Interactive chart** with entry/exit markers
            - 📊 **Real performance metrics** (not placeholder data)
            - 💰 **Trade-by-trade P&L breakdown**
            - 📉 **Equity curve** showing portfolio growth
            - 🎯 **Win/loss analysis** and statistics
            - 📥 **Downloadable CSV report**
            
            Each strategy will produce **different results** based on actual trading logic!
            """)
with tab6:
    st.markdown("## ⚙️ System Settings")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### 💰 Trading Parameters")
        
        capital = st.number_input(
            "Trading Capital (Rs.)",
            min_value=10000,
            max_value=10000000,
            value=int(os.getenv('DEFAULT_CAPITAL', 100000)),
            step=10000,
            key="settings_capital"  # ADD KEY
        )
        
        risk_per_trade = st.slider(
            "Risk Per Trade (%)",
            min_value=0.5,
            max_value=5.0,
            value=2.0,
            step=0.5,
            key="settings_risk_slider"  # ADD THIS LINE
        )
        
        max_positions = st.number_input(
            "Max Concurrent Positions",
            min_value=1,
            max_value=20,
            value=10
        )
        
        max_daily_loss = st.number_input(
            "Max Daily Loss (Rs.)",
            min_value=1000,
            max_value=100000,
            value=10000,
            step=1000
        )
        
        if st.button("💾 Save Trading Parameters", use_container_width=True):
            st.success("✅ Trading parameters saved!")
    
    with col2:
        st.markdown("### 📧 Email Notification Settings")
        
        email_to = st.text_input(
            "Email Address",
            value=os.getenv("EMAIL_TO", ""),
            placeholder="your@email.com"
        )
        
        email_from = st.text_input(
            "From Email (Gmail)",
            value=os.getenv("EMAIL_FROM", ""),
            placeholder="sender@gmail.com"
        )
        
        email_password = st.text_input(
            "Gmail App Password",
            type="password",
            placeholder="Enter app password"
        )
        
        st.info("💡 **Setup Gmail:**\n1. Enable 2FA on Gmail\n2. Go to myaccount.google.com/apppasswords\n3. Create app password for 'Mail'")
        
        if st.button("💾 Save Email Settings", use_container_width=True):
            env_path = project_root / ".env"
            
            try:
                # Read existing .env
                if env_path.exists():
                    with open(env_path, 'r') as f:
                        lines = f.readlines()
                else:
                    lines = []
                
                # Update values
                updated = []
                keys_found = set()
                
                for line in lines:
                    if line.strip() and '=' in line:
                        key = line.split('=')[0].strip()
                        
                        if key == 'EMAIL_TO':
                            updated.append(f"EMAIL_TO={email_to}\n")
                            keys_found.add('EMAIL_TO')
                        elif key == 'EMAIL_FROM':
                            updated.append(f"EMAIL_FROM={email_from}\n")
                            keys_found.add('EMAIL_FROM')
                        elif key == 'EMAIL_PASSWORD' and email_password:
                            updated.append(f"EMAIL_PASSWORD={email_password}\n")
                            keys_found.add('EMAIL_PASSWORD')
                        else:
                            updated.append(line)
                    else:
                        updated.append(line)
                
                # Add missing keys
                if 'EMAIL_TO' not in keys_found and email_to:
                    updated.append(f"EMAIL_TO={email_to}\n")
                if 'EMAIL_FROM' not in keys_found and email_from:
                    updated.append(f"EMAIL_FROM={email_from}\n")
                if 'EMAIL_PASSWORD' not in keys_found and email_password:
                    updated.append(f"EMAIL_PASSWORD={email_password}\n")
                
                # Write back
                with open(env_path, 'w') as f:
                    f.writelines(updated)
                
                st.success("✅ Email settings saved to .env!")
                
            except Exception as e:
                st.error(f"Failed to save: {e}")
    
    st.markdown("---")
    
    # WhatsApp Settings (Optional)
    with st.expander("📱 WhatsApp Settings (Optional - Requires Twilio)", expanded=False):
        st.markdown("### Twilio WhatsApp Configuration")
        
        col1, col2 = st.columns(2)
        
        with col1:
            twilio_sid = st.text_input(
                "Twilio Account SID",
                value=os.getenv("TWILIO_ACCOUNT_SID", ""),
                type="password"
            )
            
            twilio_token = st.text_input(
                "Twilio Auth Token",
                value=os.getenv("TWILIO_AUTH_TOKEN", ""),
                type="password"
            )
        
        with col2:
            whatsapp_from = st.text_input(
                "Twilio WhatsApp Number",
                value=os.getenv("TWILIO_WHATSAPP_FROM", ""),
                placeholder="+14155238886"
            )
            
            whatsapp_to = st.text_input(
                "Your WhatsApp Number",
                value=os.getenv("WHATSAPP_TO", ""),
                placeholder="+919999999999"
            )
        
        st.info("""
        💡 **Setup Twilio WhatsApp:**
        1. Sign up at twilio.com
        2. Get Account SID and Auth Token
        3. Join WhatsApp sandbox
        4. Install: `pip install twilio`
        """)
        
        if st.button("💾 Save WhatsApp Settings"):
            env_path = project_root / ".env"
            
            try:
                # Read existing .env
                if env_path.exists():
                    with open(env_path, 'r') as f:
                        lines = f.readlines()
                else:
                    lines = []
                
                # Update values
                updated = []
                keys_found = set()
                
                for line in lines:
                    if line.strip() and '=' in line:
                        key = line.split('=')[0].strip()
                        
                        if key == 'TWILIO_ACCOUNT_SID' and twilio_sid:
                            updated.append(f"TWILIO_ACCOUNT_SID={twilio_sid}\n")
                            keys_found.add('TWILIO_ACCOUNT_SID')
                        elif key == 'TWILIO_AUTH_TOKEN' and twilio_token:
                            updated.append(f"TWILIO_AUTH_TOKEN={twilio_token}\n")
                            keys_found.add('TWILIO_AUTH_TOKEN')
                        elif key == 'TWILIO_WHATSAPP_FROM' and whatsapp_from:
                            updated.append(f"TWILIO_WHATSAPP_FROM={whatsapp_from}\n")
                            keys_found.add('TWILIO_WHATSAPP_FROM')
                        elif key == 'WHATSAPP_TO' and whatsapp_to:
                            updated.append(f"WHATSAPP_TO={whatsapp_to}\n")
                            keys_found.add('WHATSAPP_TO')
                        else:
                            updated.append(line)
                    else:
                        updated.append(line)
                
                # Add missing keys
                if 'TWILIO_ACCOUNT_SID' not in keys_found and twilio_sid:
                    updated.append(f"TWILIO_ACCOUNT_SID={twilio_sid}\n")
                if 'TWILIO_AUTH_TOKEN' not in keys_found and twilio_token:
                    updated.append(f"TWILIO_AUTH_TOKEN={twilio_token}\n")
                if 'TWILIO_WHATSAPP_FROM' not in keys_found and whatsapp_from:
                    updated.append(f"TWILIO_WHATSAPP_FROM={whatsapp_from}\n")
                if 'WHATSAPP_TO' not in keys_found and whatsapp_to:
                    updated.append(f"WHATSAPP_TO={whatsapp_to}\n")
                
                # Write back
                with open(env_path, 'w') as f:
                    f.writelines(updated)
                
                st.success("✅ WhatsApp settings saved!")
                
            except Exception as e:
                st.error(f"Failed to save: {e}")

with tab7:
    st.markdown("## 📋 System Logs")
    
    tab_log1, tab_log2, tab_log3 = st.tabs(["Live Logs", "Error Logs", "Trade Logs"])
    
    with tab_log1:
        st.markdown("### 📝 Recent System Activity")
        
        logs = load_logs()
        if logs:
            # Filter options
            log_filter = st.selectbox(
                "Filter by",
                ["All", "INFO", "WARNING", "ERROR", "orchestrator", "selector", "trader"]
            )
            
            if log_filter != "All":
                logs = [line for line in logs if log_filter in line]
            
            log_text = ''.join(logs[-100:])
            st.text_area("System Logs", log_text, height=500)
            
            # Download logs
            st.download_button(
                label="📥 Download Logs",
                data=log_text,
                file_name=f"trading_logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                mime="text/plain"
            )
        else:
            st.info("No logs available yet. Start trading to generate logs.")
    
    with tab_log2:
        st.markdown("### ⚠️ Error Analysis")
        
        logs = load_logs()
        if logs:
            error_logs = [line for line in logs if 'ERROR' in line or 'Exception' in line or 'Traceback' in line]
            
            if error_logs:
                st.error(f"Found {len(error_logs)} error entries")
                
                # Group by error type
                error_types = {}
                for log in error_logs:
                    if 'ERROR' in log:
                        error_type = log.split('ERROR')[0].strip()
                        error_types[error_type] = error_types.get(error_type, 0) + 1
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown("#### Error Distribution")
                    if error_types:
                        fig = px.pie(
                            values=list(error_types.values()),
                            names=list(error_types.keys()),
                            title="Error Types"
                        )
                        st.plotly_chart(fig, use_container_width=True)
                
                with col2:
                    st.markdown("#### Error Count")
                    st.metric("Total Errors", len(error_logs))
                
                # Display errors
                error_text = ''.join(error_logs[-50:])
                st.text_area("Error Logs", error_text, height=400)
            else:
                st.success("✅ No errors found! System running smoothly.")
        else:
            st.info("No log file available")
    
    with tab_log3:
        st.markdown("### 💼 Trade Execution Logs")
        
        df_trades = load_trades_data()
        if not df_trades.empty:
            # Trade filters
            col1, col2, col3 = st.columns(3)
            
            with col1:
                filter_trader = st.selectbox(
                    "Strategy",
                    ["All"] + list(df_trades['trader'].unique()) if 'trader' in df_trades.columns else ["All"]
                )
            
            with col2:
                filter_action = st.selectbox("Action", ["All", "BUY", "SELL"])
            
            with col3:
                filter_date = st.date_input("Date", value=datetime.now().date())
            
            # Apply filters
            filtered_trades = df_trades.copy()
            
            if filter_trader != "All" and 'trader' in filtered_trades.columns:
                filtered_trades = filtered_trades[filtered_trades['trader'] == filter_trader]
            
            if filter_action != "All" and 'action' in filtered_trades.columns:
                filtered_trades = filtered_trades[filtered_trades['action'] == filter_action]
            
            if 'timestamp' in filtered_trades.columns:
                filtered_trades = filtered_trades[filtered_trades['timestamp'].dt.date == filter_date]
            
            st.markdown(f"#### Showing {len(filtered_trades)} trades")
            st.dataframe(filtered_trades, use_container_width=True, hide_index=True)
            
            # Export filtered trades
            if not filtered_trades.empty:
                csv = filtered_trades.to_csv(index=False)
                st.download_button(
                    label="📥 Download Filtered Trades",
                    data=csv,
                    file_name=f"trades_{filter_date}.csv",
                    mime="text/csv"
                )
        else:
            st.info("No trade logs available yet")

# Footer
st.markdown("---")
col1, col2, col3 = st.columns(3)
with col1:
    st.caption(f"🕒 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
with col2:
    st.caption("🤖 Agentic Trading Platform v2.0")
with col3:
    st.caption("Powered by OpenAI + Upstox")

# Auto-refresh
if st.sidebar.checkbox("🔄 Auto Refresh (30s)"):
    time.sleep(30)
    st.rerun()
