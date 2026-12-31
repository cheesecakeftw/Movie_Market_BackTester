"""
Tests to check the price grid, speed and trading system on small examples
"""
import numpy as np
import pandas as pd
import analyze
import trading

results = {"passed": 0, "failed": 0}


def runAll():
    """
    pre: none
    post: runs tests and prints how many passed
    """
    testGrid()
    testSpeed()
    testTrades()
    tot = results["passed"] + results["failed"]
    print("\npassed:", results["passed"], "/", tot)


def check(actual, expected, cur):
    """
    pre: none
    post: prints if actual equals expected
    """
    if actual == expected:
        results["passed"] += 1
        print("PASSED: " + cur)
    else:
        results["failed"] += 1
        print("FAILED:", cur + ": expected", str(expected) + ", actual", actual)


def testGrid():
    """
    pre: none
    post: tests prices in the grid
    """
    print("\nGrid")
    trades = pd.DataFrame({
        "movie": "A",
        "ticker": "KXRT-A-50",
        "minute": [-5, 1, 1, 1, 3],
        "price": [0.4, 0.7, 0.5, 0.6, 0.8]
    })
    mins = range(0, 3)
    last = analyze.getGrid(trades, mins, "last").iloc[0]
    low = analyze.getGrid(trades, mins, "min").iloc[0]
    high = analyze.getGrid(trades, mins, "max").iloc[0]
    check(last[1], 0.6, "last price in a min")
    check(low[1], 0.5, "lowest price in a min")
    check(high[1], 0.7, "highest price in a min")
    check(last[0], 0.4, "older trades in the first column")
    check(bool(np.isnan(last[2])), True, "no trades in a min")


def testSpeed():
    """
    pre: none
    post: tests half time with one price that increases and other that decreases
    """
    print("\nSpeed")
    contracts = [("A", "up"), ("B", "down")]
    index = pd.MultiIndex.from_tuples(contracts, names=["movie", "ticker"])
    prices = pd.DataFrame(0.5, index=index, columns=analyze.MINUTES)
    prices.loc[("A", "up"), 10:] = 0.75
    prices.loc[("A", "up"), 30:] = 1.0
    prices.loc[("B", "down"), 10:] = 0.25
    prices.loc[("B", "down"), 30:] = 0.0
    progress = analyze.getProgress(prices)
    halfTime = int(analyze.getHalfTime(progress))
    check(halfTime, 10, "half time")

    shareBefore = float(analyze.getAmtDone(progress)[9])
    check(shareBefore, 0.0, "no move before price moves")


def getProfit(low, high, payout):
    """
    pre: none
    post: returns profit and number of orders after 3 minutes with price at 50
          and margin of 10
    """
    prices = np.full((1, 4), 50.0)
    lows = np.full((1, 4), low)
    highs = np.full((1, 4), high)
    payouts = np.array([payout])
    movies = pd.Index(["A"])
    curMarket = trading.Market(prices, highs, lows, payouts, movies)
    ans = trading.runTrade(curMarket, 10, 0, 3)
    if len(ans) == 0:
        return 0, 0
    return int(ans["profit"].iloc[0]), int(ans["orders"].iloc[0])


def testTrades():
    """
    pre: none
    post: tests when orders go through and their profit
    """
    noTrades = np.nan
    check(getProfit(39.0, noTrades, 100), (60, 1), "buys at 40 and earns 100")
    check(getProfit(39.0, noTrades, 0), (-40, 1), "buys at 40 and earns 0")
    check(getProfit(noTrades, 61.0, 0), (60, 1), "sells at 60 and pays 0")
    check(getProfit(40.0, 60.0, 100), (0, 0), "no order")
    bothSides = getProfit(39.0, 61.0, 100)
    check(bothSides, (60, 6), "buys and sells every min for 20 each")
