"""
Analyzes how fast prices react when a movie's reviews come out
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HOUR = 60
DAY = 1440
MINUTES = range(-120, 241)  # minutes since reviews came out
LAST_MINUTE = 240
MIN_PRICE = 0.05  # outside min to max is already decided
MAX_PRICE = 0.95
NUM_SAMPLES = 2000
RANGE_PERCENTILES = [2.5, 97.5]  # middle 95% of the samples
CENTS_PER_DOLLAR = 100

BLUE = "#257de0"
ORANGE = "#eb6834"


def getTrades():
    """
    pre: none
    post: returns trades with movie and minutes since the movie's reviews came out
    """
    movies = pd.read_csv(
        "data/movies.csv",
        index_col="code",
        parse_dates=["first_score"]
    )
    firstScoreTimes = movies["first_score"].dt.tz_localize(None)
    reviewTimes = firstScoreTimes.dt.floor("h")

    trades = pd.read_csv("data/trades.csv")

    trades["time"] = pd.to_datetime(trades["time"], format="ISO8601")
    trades = trades.sort_values("time", kind="stable")

    trades["movie"] = trades["ticker"].str.split("-").str[1]

    tradeReviewTime = trades["movie"].map(reviewTimes)
    timeFromReview = trades["time"] - tradeReviewTime
    oneMin = pd.Timedelta(minutes=1)
    trades["minute"] = np.ceil(timeFromReview / oneMin)
    return trades


def getGrid(trades, minutes, pick):
    """
    pre: none
    post: returns grid of prices with contracts in rows and mins in columns
    """
    lastMin = minutes[-1]
    isInRange = trades["minute"] <= lastMin
    trades = trades[isInRange]

    curMinute = trades["minute"].clip(lower=minutes[0])
    groups = trades.groupby(["movie", "ticker", curMinute])
    curPrices = groups["price"].agg(pick)  # one price for each contract and minute
    grid = curPrices.unstack()
    return grid.reindex(columns=minutes)


def getPrices(trades):
    """
    pre: none
    post: returns price at every min for contracts that weren't decided
          before reviews
    """
    prices = getGrid(trades, MINUTES, "last").ffill(axis=1)
    isUndecided = prices[0].between(MIN_PRICE, MAX_PRICE)
    return prices[isUndecided]


def getProgress(prices):
    """
    pre: none
    post: returns how much each movie's prices has moved towards it's final price
    """
    startPrice = prices[0]
    totMove = prices[LAST_MINUTE] - startPrice
    curMove = prices.sub(startPrice, axis=0)
    dir = np.sign(totMove)

    curProgress = curMove.mul(dir, axis=0)
    return curProgress.groupby("movie").sum() # adds up all contracts


def getAmtDone(progress):
    """
    pre: none
    post: returns fraction of total move that's done by each minute
    """
    tot = progress.sum() # adds up all movies
    return tot / tot[LAST_MINUTE]


def getHalfTime(progress):
    """
    pre: none
    post: returns first min where half of move's done
    """
    amtDone = getAmtDone(progress)
    amtDownAtMin = amtDone.loc[0:]  # skips minutes before reviews
    isHalfDone = amtDownAtMin >= 0.5
    return isHalfDone.idxmax()


def getHalfTimeRange(progress):
    """
    pre: none
    post: returns 95% CI range of half time from random movies
    """
    halfTimes = []
    for i in range(NUM_SAMPLES):
        # use i as seed for consistency
        curSample = progress.sample(frac=1, replace=True, random_state=i)
        halfTimes.append(getHalfTime(curSample))
    return np.percentile(halfTimes, RANGE_PERCENTILES)


def getCounts(trades, prices):
    """
    pre: none
    post: returns number of trades at every minute for contracts in prices
    """
    groups = trades.groupby(["movie", "ticker", "minute"])
    counts = groups.size().unstack()
    return counts.reindex(index=prices.index, columns=MINUTES).fillna(0)


def printSignal(name, before, after):
    """
    pre: none
    post: prints average before and after the reviews where every movie counts equally
    """
    table = pd.DataFrame({"before": before, "after": after})
    table = table.groupby("movie").mean().dropna()
    diff = table["after"] - table["before"]
    tStat = diff.mean() / diff.sem()
    avgBefore = table["before"].mean()
    avgAfter = table["after"].mean()
    rowLayout = "{:20}{:12.2f}{:12.2f}{:8.1f}{:8}"
    numMovies = len(table)
    row = rowLayout.format(name, avgBefore, avgAfter, tStat, numMovies)
    print(row)


def printSignals(trades, prices):
    """
    pre: none
    post: prints trades and volatility for hours before and after reviews
    """
    before = range(1 - HOUR, 1)
    after = range(1, HOUR + 1)
    counts = getCounts(trades, prices)
    changes = CENTS_PER_DOLLAR * prices.diff(axis=1)

    print("\n                     Hour before  Hour after  t-stat  Movies")

    countBefore = counts[before].mean(axis=1)
    countAfter = counts[after].mean(axis=1)
    printSignal("Trades per minute", countBefore, countAfter)

    volatilityBefore = changes[before].std(axis=1)
    volatilityAfter = changes[after].std(axis=1)
    printSignal("Volatility (cents)", volatilityBefore, volatilityAfter)


def saveChart(figure, axes, title, xLabel, legendSpot, fileName):
    """
    pre: none
    post: adds labels to chart and saves it in images
    """
    axes.set_title(title, loc="left")
    axes.set_xlabel(xLabel)
    axes.grid(axis="y", alpha=0.3)
    axes.spines[["top", "right"]].set_visible(False)
    axes.legend(frameon=False, loc=legendSpot)
    figure.savefig("images/" + fileName, dpi=160, bbox_inches="tight")


def drawSpeed(progress, dayEarlier):
    """
    pre: none
    post: saves chart for amount of move at every minute
    """
    figure, axes = plt.subplots(figsize=(9, 4.8))
    percentBefore = 100 * getAmtDone(dayEarlier)
    newsPercent = 100 * getAmtDone(progress)
    axes.plot(percentBefore, color=ORANGE, lw=2, label="Same time a day before")
    axes.plot(newsPercent, color=BLUE, lw=2, label="When reviews come out")

    halfTime = getHalfTime(progress)
    axes.plot(halfTime, 50, "o", ms=8, color=BLUE)
    note = "Half done in " + str(halfTime) + " minutes"
    axes.annotate(note, (halfTime, 50), xytext=(12, -5), textcoords="offset points")
    axes.set_xlim(0, LAST_MINUTE)
    axes.set_xticks(range(0, LAST_MINUTE + 1, 30))
    title = "Amount of the price move completed (%)"
    xLabel = "Minutes since reviews came out"
    saveChart(figure, axes, title, xLabel, "lower right", "speed.png")


def run():
    """
    pre: none
    post: prints how fast prices react and signals change
    """
    trades = getTrades()
    prices = getPrices(trades)
    progress = getProgress(prices)
    low, high = getHalfTimeRange(progress)
    print(len(trades), "trades,", len(progress), "movies,", len(prices), "contracts")
    halfTime = getHalfTime(progress)
    print("Half of the price move takes", halfTime, "minutes after reviews")
    print("95% CI range:", round(low), "to", round(high))

    # same thing on a day without news to compare
    tradesBeforeReviews = trades.assign(minute=trades["minute"] + DAY)
    pricesBeforeReviews = getPrices(tradesBeforeReviews)
    dayEarlier = getProgress(pricesBeforeReviews)
    HalfTimebeforeReviews = getHalfTime(dayEarlier)
    print("With no news it takes", HalfTimebeforeReviews, "minutes")

    printSignals(trades, prices)
    drawSpeed(progress, dayEarlier)
