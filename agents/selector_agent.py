# agents/selector_agent.py
import json
import logging
import os
from tools.data_fetcher import read_tickers, fetch_realtime_data, get_historical_data
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("selector")
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def score_anomalies(ticker, current_data, hist_data=None):
    """Score market anomalies for stock selection"""
    scores = {}
    
    try:
        # Gap analysis
        if hist_data is not None and not hist_data.empty and len(hist_data) > 1:
            prev_close = hist_data.iloc[-2]['Close']
            current_price = current_data.get('price', prev_close)
            
            if prev_close and current_price:
                gap_pct = ((current_price - prev_close) / prev_close) * 100
                scores['gap_pct'] = gap_pct
            else:
                scores['gap_pct'] = 0
            
            # Volume spike detection
            if len(hist_data) >= 10:
                avg_volume = hist_data['Volume'].tail(10).mean()
                current_volume = current_data.get('volume', 0)
                
                if avg_volume > 0 and current_volume:
                    volume_ratio = current_volume / avg_volume
                    scores['volume_spike'] = volume_ratio > 2.0
                    scores['volume_ratio'] = volume_ratio
                else:
                    scores['volume_spike'] = False
                    scores['volume_ratio'] = 1.0
            
            # Volatility analysis
            if len(hist_data) >= 5:
                returns = hist_data['Close'].pct_change().dropna()
                volatility = returns.std() * 100  # Daily volatility %
                scores['volatility'] = volatility
            else:
                scores['volatility'] = 0
        else:
            scores.update({
                'gap_pct': 0,
                'volume_spike': False,
                'volume_ratio': 1.0,
                'volatility': 0
            })
        
        # Price momentum
        scores['price_change'] = current_data.get('change', 0)
        
    except Exception as e:
        logger.exception("Anomaly scoring error for %s: %s", ticker, e)
        scores = {
            'gap_pct': 0,
            'volume_spike': False,
            'volume_ratio': 1.0,
            'volatility': 0,
            'price_change': 0
        }
    
    return scores

def run_selector(stocks_file="data/stocks.txt", top_n=10):
    """Select top stocks based on anomalies and market conditions"""
    tickers = read_tickers(stocks_file)
    live_data = fetch_realtime_data(tickers)
    
    # Score all tickers
    scored_tickers = []
    for ticker in tickers:
        current_data = live_data.get(ticker, {})
        
        if not current_data.get('price'):
            continue
        
        # Get historical data for analysis
        hist_data = get_historical_data(ticker, period="1mo")
        scores = score_anomalies(ticker, current_data, hist_data)
        
        ticker_data = {
            "ticker": ticker,
            "price": current_data.get("price"),
            "volume": current_data.get("volume"),
            "change": current_data.get("change", 0),
            "scores": scores
        }
        scored_tickers.append(ticker_data)
    
    # Use AI to select best opportunities
    prompt = f"""
    You are an expert stock screener for Indian F&O markets. Analyze the following stock data and select the top {top_n} stocks for intraday trading.

    Consider these factors:
    1. gap_pct: Price gap from previous close (>1% or <-1% is significant)
    2. volume_spike: Unusual volume activity (true if volume is 2x average)
    3. volatility: Recent price volatility
    4. price_change: Current session price change

    For each selected stock, provide:
    - ticker: Stock symbol
    - reason: Brief explanation (max 2 lines)
    - anomaly_tags: List of detected anomalies
    - trade_score: Score from 1-100 based on trading potential

    Return only valid JSON array format.

    Stock Data:
    {json.dumps(scored_tickers, indent=2)}
    """
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            timeout=30  # Add 30 second timeout
        )
        
        picks = json.loads(response.choices[0].message.content)
        
        # Validate and sanitize response
        if not isinstance(picks, list):
            picks = []
        
        # Fallback selection if AI fails
        if not picks:
            logger.warning("AI selection failed, using fallback selection")
            picks = fallback_selection(scored_tickers, top_n)
        
    except Exception as e:
        logger.exception("AI stock selection failed: %s", e)
        picks = fallback_selection(scored_tickers, top_n)
    
    return picks

def fallback_selection(scored_tickers, top_n):
    """Fallback stock selection based on simple scoring"""
    def calculate_score(ticker_data):
        scores = ticker_data.get('scores', {})
        score = 0
        
        # Gap score
        gap = abs(scores.get('gap_pct', 0))
        if gap > 1:
            score += gap * 10
        
        # Volume score
        if scores.get('volume_spike', False):
            score += 20
        
        # Volatility score
        volatility = scores.get('volatility', 0)
        score += min(volatility * 2, 30)
        
        return score
    
    # Sort by score and select top N
    sorted_tickers = sorted(scored_tickers, key=calculate_score, reverse=True)
    
    picks = []
    for ticker_data in sorted_tickers[:top_n]:
        if ticker_data.get('price'):
            picks.append({
                "ticker": ticker_data["ticker"],
                "reason": f"Gap: {ticker_data['scores'].get('gap_pct', 0):.1f}%, Vol spike: {ticker_data['scores'].get('volume_spike', False)}",
                "anomaly_tags": ["gap" if abs(ticker_data['scores'].get('gap_pct', 0)) > 1 else "volume"],
                "trade_score": min(calculate_score(ticker_data), 100)
            })
    
    return picks
