
    import sys
    from pathlib import Path
    project_root = Path(__file__).parent.parent
    sys.path.insert(0, str(project_root))

    from tools.data_fetcher import read_tickers, fetch_realtime_data

    print("Testing trading system...")
    tickers = read_tickers()[:3]  # Only 3 stocks
    print(f"[OK] Loaded {len(tickers)} tickers: {tickers}")

    data = fetch_realtime_data(tickers)
    valid = [t for t, d in data.items() if d.get('price')]
    print(f"[OK] Fetched data for {len(valid)} stocks")

    if valid:
        print("[SUCCESS] System is working!")
        print(f"Sample data: {data[valid[0]]}")
    else:
        print("[ERROR] No valid data fetched")
    