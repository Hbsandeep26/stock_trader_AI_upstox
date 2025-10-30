# agents/trader_base.py
import logging
import json
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
logger = logging.getLogger("trader_base")

class TraderBase:
    def __init__(self, name, capital=100000, model="gpt-4o-mini"):
        self.name = name
        self.capital = capital
        self.model = model

    def decide(self, picks, market_snapshot):
        """
        picks: list of {ticker, reason,...}
        market_snapshot: dict ticker->price/vol...
        returns: list of trade dicts -> {ticker, action, qty, price, reason}
        """
        raise NotImplementedError

    def run_and_log(self, picks, market_snapshot):
        trades = self.decide(picks, market_snapshot)
        # post-process trades: ensure numbers, risk checks
        for t in trades:
            logger.info("%s decision: %s", self.name, json.dumps(t))
        return trades
