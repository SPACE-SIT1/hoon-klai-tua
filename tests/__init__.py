import os

# Other tests call the API many times from one fake visitor; keep the rate limits
# out of their way (tests/test_ratelimit.py sets its own small limits).
os.environ.setdefault("HOON_RATE_ASK", "100000/60")
os.environ.setdefault("HOON_RATE_EVENT", "100000/60")
# Never reach CP ALL's website from tests; tests/test_news.py passes its own fetcher.
os.environ.setdefault("HOON_NEWS_OFFLINE", "1")
