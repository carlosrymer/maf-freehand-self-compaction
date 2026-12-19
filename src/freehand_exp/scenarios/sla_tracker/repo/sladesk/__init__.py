import logging

# Verbose by default so on-call can see every row that was parsed.
logging.basicConfig(level=logging.DEBUG, format="%(levelname)s:%(name)s:%(message)s")
