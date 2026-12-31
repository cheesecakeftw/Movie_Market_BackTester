"""
Holds for prices to settle after reviews and then offers to buy low and sells high
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import analyze
from analyze import BLUE, CENTS_PER_DOLLAR, DAY, HOUR, ORANGE

MINUTES = range(0, DAY + 1)
MAX_MARGIN = 30  # arbitrary
# prices are in cents
MIN_PRICE = 5
MAX_PRICE = 95
PAYOUT = 100


class Market:
    """
    prices[i][j], highs[i][j] and lows[i][j] are for contract i at
    minute j and payouts[i] is contract i's payout
    """

    def __init__(self, prices, highs, lows, payouts, movies):
        """
        pre: prices, highs and lows have same dimensions
        post: creates Market object
        """
        if prices.shape != highs.shape or prices.shape != lows.shape:
            raise ValueError("prices, highs and lows must be the same size")
        self.prices = prices
        self.highs = highs
        self.lows = lows
        self.payouts = payouts
        self.movies = movies


def getPayouts(contracts):
    """
    pre: none
    post: returns 100 for every contract where final score's above its
          number and 0 otherwise
    """
    movieTable = pd.read_csv("data/movies.csv", index_col="code")
    finalScores = movieTable["final_score"]
    movies = contracts.get_level_values("movie")
    tickers = contracts.get_level_values("ticker")
    numbers = tickers.str.split("-").str[2].astype(float)  # KXRT-DUNE-80 means above 80
    isAbove = movies.map(finalScores) > numbers
    res = PAYOUT * isAbove
    return res


def getMarket(trades):
    """
    pre: none
    post: returns Market with all contracts in trades
    """
    cents = (CENTS_PER_DOLLAR * trades["price"]).round()
    trades = trades.assign(price=cents)
    buys = trades["taker_buys_yes"]
    contracts = analyze.getGrid(trades, MINUTES, "last").index

    asks = analyze.getGrid(trades[buys], MINUTES, "last").reindex(contracts)
    bids = analyze.getGrid(trades[~buys], MINUTES, "last").reindex(contracts)
    highs = analyze.getGrid(trades[buys], MINUTES, "max").reindex(contracts)
    lows = analyze.getGrid(trades[~buys], MINUTES, "min").reindex(contracts)

    # price is avg of latest ask and bid
    asks = asks.ffill(axis=1)
    bids = bids.ffill(axis=1)
    prices = (asks + bids) / 2

    movies = contracts.get_level_values("movie")
    payouts = getPayouts(contracts)
    return Market(
        prices.to_numpy(),
        highs.to_numpy(),
        lows.to_numpy(),
        payouts,
        movies
    )


def runTrade(market, margin, start, end):
    """
    pre: margin > 0, 0 <= start < end <= DAY
    post: trades every contract and returns
          each movie's profit and number of orders
    """
    if margin <= 0 or start < 0 or start >= end or end > DAY:
        raise ValueError("Illegal margin, start or end")
    n = len(market.movies)
    held = np.zeros(n)  # 1 if we own contract and -1 if we sold it
    cash = np.zeros(n)
    numOrders = np.zeros(n)

    for min in range(start, end):
        curPrices = market.prices[:, min]
        isUndecided = (curPrices >= MIN_PRICE) & (curPrices <= MAX_PRICE)
        buyPrices = np.floor(curPrices - margin)
        sellPrices = np.ceil(curPrices + margin)

        nextLows = market.lows[:, min + 1]
        nextHighs = market.highs[:, min + 1]
        canBuy = isUndecided & (held < 1)
        canSell = isUndecided & (held > -1)
        buys = canBuy & (nextLows < buyPrices)
        sells = canSell & (nextHighs > sellPrices)
        cash[buys] -= buyPrices[buys]
        cash[sells] += sellPrices[sells]
        held[buys] += 1
        held[sells] -= 1
        numOrders[buys] += 1
        numOrders[sells] += 1

    profit = cash + held * market.payouts
    return getMovieTotals(market.movies, profit, numOrders)


def getMovieTotals(movies, profit, numOrders):
    """
    pre: none
    post: returns total profit for each movie that had order
    """
    curTable = pd.DataFrame({"profit": profit, "orders": numOrders})
    tot = curTable.groupby(movies).sum()
    return tot[tot["orders"] > 0]


def getBestMargin(market):
    """
    pre: none
    post: returns margin with most profit
    """
    bestMargin = 0
    bestProfit = -np.inf
    for margin in range(1, MAX_MARGIN + 1):
        results = runTrade(market, margin, HOUR, DAY)
        curProfit = results["profit"].sum()
        if curProfit > bestProfit:
            bestProfit = curProfit
            bestMargin = margin
    return bestMargin


def printResults(name, results):
    """
    pre: none
    post: prints profit per order, orders, movies that made money
    """
    profit = results["profit"]
    numOrders = results["orders"].sum()
    perOrder = profit.sum() / numOrders
    numWon = (profit > 0).sum()
    tStat = profit.mean() / profit.sem()  # every movie counts as one result
    print("\n" + name)
    print("  Profit per order:", round(perOrder, 1), "cents from", int(numOrders), "orders")
    print("  Made money on", numWon, "of", len(results), "movies, t-stat", round(tStat, 1))


def getTotals(results, movies):
    """
    pre: none
    post: returns total profit in dollars after each movie
    """
    profit = results["profit"].reindex(movies).fillna(0)
    return profit.cumsum() / CENTS_PER_DOLLAR


def drawProfit(waited, early, movies):
    """
    pre: none
    post: saves chart of total profit over test movies
    """
    figure, axes = plt.subplots(figsize=(9, 4.8))
    numMovies = range(1, len(movies) + 1)
    earlyTot = getTotals(early, movies)
    waitedTot = getTotals(waited, movies)
    axes.plot(numMovies, earlyTot, color=ORANGE, lw=2, label="Trade in the first hour")
    waitedLabel = "Trade after waiting an hour"
    axes.plot(numMovies, waitedTot, color=BLUE, lw=2, label=waitedLabel)
    axes.axhline(0, color="black", lw=0.8)

    title = "Total profit on the test movies (one contract at a time)"
    xLabel = "Movies (order of release)"
    analyze.saveChart(figure, axes, title, xLabel, "upper left", "profit.png")


def run():
    """
    pre: none
    post: picks margin with first half of movies and then tests it on second half
          and saves chart
    """
    trades = analyze.getTrades()
    curTable = pd.read_csv("data/movies.csv")
    curTable = curTable.sort_values("first_score")
    movies = curTable["code"].tolist()
    halfIdx = len(movies) // 2
    testMovies = movies[:halfIdx]
    actualMovies = movies[halfIdx:]
    test = getMarket(trades[trades["movie"].isin(testMovies)])
    actual = getMarket(trades[trades["movie"].isin(actualMovies)])

    margin = getBestMargin(test)
    testRes = runTrade(test, margin, HOUR, DAY)
    waited = runTrade(actual, margin, HOUR, DAY)
    before = runTrade(actual, margin, 0, HOUR)
    print("Best margin:", margin, "cents")
    printResults("Testing movies", testRes)
    printResults("Test movies waiting an hour", waited)
    printResults("Test movies only the first hour", before)
    drawProfit(waited, before, actualMovies)
