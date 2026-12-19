"""Run the whole project: python src/run_all.py   (add --refresh to redownload data)"""
import sys

import get_data
import taylor_rule
import event_study
import signal_test

if __name__ == "__main__":
    get_data.main(refresh="--refresh" in sys.argv)
    taylor_rule.main()
    event_study.main()
    signal_test.main()
    print("\ndone. tables are in results/, charts in results/charts/")
