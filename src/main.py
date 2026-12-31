"""
Starts analysis, trading strategy, downloader or tests
"""
import sys

import analyze
import fetch_data
import tests
import trading


def main(cur):
    """
    pre: cur is "", "trade", "download" or "test"
    post: runs what cur asks
    """
    if cur == "":
        analyze.run()
    elif cur == "trade":
        trading.run()
    elif cur == "download":
        fetch_data.run()
    elif cur == "test":
        tests.runAll()
    else:
        raise ValueError("Command must be trade, download or test")


if __name__ == "__main__":
    cur = ""
    if len(sys.argv) > 1:
        cur = sys.argv[1]
    main(cur)
