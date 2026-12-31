# Kalshi Movie Markets and a Trading Strategy

Ever since trading apps like Kalshi have become popular, people trade contracts on what a movie's final Rotten Tomatoes score will be. 
Some of the biggest news affecting this market is when critics are first allowed to publicly post their reviews about a movie. This project finds how fast prices react to that news and
if you can profit from it. It consists of:

- A downloader for every trade on 101 movies in 2026 (1.37 million trades overall).
- An analysis of how fast prices move and how trading changes after the reviews are posted.
- A trading strategy where we wait an hour after the reviews and then offer to buy below the current price and
  sell at a higher price. We practice  this on the first 50 movies and test it on the next 51.
## Running
```sh
python src/main.py download   # download the trades (takes roughly an hour)
python src/main.py            # how fast prices react
python src/main.py trade      # trading strategy
python src/main.py test       # run tests to check validity
```

Run these from the project folder. `download` only has to be run once and saves to `data/trades.csv`.

## Speed Results

![Speed](images/speed.png)

Half of the price move is done in 19 minutes (95% confidence interval range is 15 to 25). On the other hand, when we consider the same time but a day earlier, it takes 119 minutes when there's no news. This clearly shows that the reviews are what make the prices move fast.

Averages per contract in the hour before and after the reviews:

![Before and after](images/table.png)

We notice that:
- Each contract gets roughly 3 times as many trades once the reviews are out showing that trades triple.
- Prices move more freqeuently and that each move isn't bigger, showing that volatility has gone up.

A t-stat above 2 means the change probably isn't just based on chance and there's an actual pattern behind it.

### How we measure the speed

- We make a grid with one row per contract and one column per minute and fill it with the last price for each minute. We use pandas and
  NumPy to run calculations on the entire grid at once.
- We then find how much of the total price move over 4 hours is done for each minute.
- To get the range we then pick random movies 2,000 times and find the half time for each pick.

## Trading Results

![Profit](images/profit.png)

![Trading results](images/trading_table.png)

Note: the number of movies is less than 51 in the graph because we only count the movies where at least one of the orders went through.

### How the trading strategy works

1. Firstly, wait an hour after the reviews come out.
2. Then for every minute for the rest of the day, offer to buy 13 cents below the current price and sell 13 cents
   above it. All contracts priced under 5 cents or over 95 cents are skipped since they are pretty much decided.
3. At no point is more than 1 contract held in a market.
4. We hold whatever is left until the final score comes ou and the contract pays out.

The data suggested 13 cents because it was the margin that made the most money on the first 50 movies.

### Why wait?

It was pretty noticeable that:
- Trading in the first hour loses money as other traders may have already read the reviews, allowing them to take advantage of our price.
- Waiting an hour makes money as prices have mostly stabalized by then. If someone accepts our offer which is 13
  cents worse for them than the current price it is probably because they want to trade immediately and not because
  they have new information.

### Limitations

- This is just a simulation and it trades 1 contract at a time and made around $16 in total on the test movies.
- Some orders are missed because an order only counts if someone trades beyond our price.
- The margin matters a lot because 9 cents did nearly as well as 13 on the first 50 movies but only made 1.6 cents per order on the next 51.

Note: It's also important to note that the review times come from the first Wikipedia edit that shows a score, so some of them could be slightly different (possibly becaue of rounding too).
## Tests

The tests check the price grid, the half time and when orders go through using small examples where the answers are self calculated.

([Back to top](#kalshi-movie-markets-and-a-trading-strategy))
