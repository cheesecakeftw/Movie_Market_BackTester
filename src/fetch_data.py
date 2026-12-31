"""
Downloads every trade in Kalshi's 2026 Rotten Tomatoes markets
"""
import time

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

API_URL = "https://api.elections.kalshi.com/trade-api/v2"
MARKET_PATHS = ["/historical/markets", "/markets"]  # older data is in historical
TRADE_PATHS = ["/historical/trades", "/markets/trades"]
WAIT_TIME = 0.35  # Kalshi expects 2 reqs/sec
TOO_MANY_REQS_CODE = 429


def getSession():
    """
    pre: none
    post: returns session that waits and tries again if Kalshi says there's
          too many requests
    """
    retry = Retry(
        total=5,
        backoff_factor=1,
        status_forcelist=[TOO_MANY_REQS_CODE]
    )

    adapter = HTTPAdapter(max_retries=retry)

    session = requests.Session()
    session.mount("https://", adapter)
    return session


def getPages(session, path, key, params):
    """
    pre: none
    post: returns items under key from every page of path
    """
    items = []
    ptr = ""
    while ptr is not None:
        time.sleep(WAIT_TIME)

        curURL = API_URL + path
        curParams = params.copy()
        curParams["cursor"] = ptr

        response = session.get(curURL, params=curParams, timeout=60)
        response.raise_for_status()
        page = response.json()
        items += page[key]

        ptr = page.get("cursor")
        if ptr == "":
            ptr = None

    return items


def getTickers(session, movies):
    """
    pre: none
    post: returns names of all contracts on movies
    """
    tickers = set()
    for path in MARKET_PATHS:
        params = {"series_ticker": "KXRT", "limit": 400}
        for market in getPages(session, path, "markets", params):
            curTicker = market["ticker"]
            curMovie = curTicker.split("-")[1]
            if curMovie in movies:
                tickers.add(curTicker)
    return tickers


def addTrades(session, ticker, trades):
    """
    pre: none
    post: adds ticker's trades to trades
    """
    for path in TRADE_PATHS:
        params = {"ticker": ticker, "limit": 1000}
        for trade in getPages(session, path, "trades", params):
            tradeId = trade["trade_id"]
            createdTime = trade["created_time"]
            price = float(trade["yes_price_dollars"])
            buys = trade["taker_side"] == "yes"

            trades[tradeId] = (ticker, createdTime, price, buys)


def noteTrades(trades):
    """
    pre: none
    post: saves trades in data/trades.csv
    """
    columns = ["ticker", "time", "price", "taker_buys_yes"]
    rows = trades.values()
    table = pd.DataFrame(rows, columns=columns)

    # turn the text into times and remove the time zone
    times = pd.to_datetime(table["time"], format="ISO8601")
    table["time"] = times.dt.tz_localize(None)

    table.to_csv("data/trades.csv", index=False)


def run():
    """
    pre: none
    post: saves trades of every movie in data/movies.csv
    """
    moviesTable = pd.read_csv("data/movies.csv")
    movies = set(moviesTable["code"])
    session = getSession()
    tickers = getTickers(session, movies)
    trades = {}
    cnt = 0
    for ticker in tickers:
        addTrades(session, ticker, trades)
        cnt += 1
        print("Downloaded", cnt, "of", len(tickers), "contracts")
    noteTrades(trades)
