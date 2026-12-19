import logging

# Verbose by default so support ops can trace every imported row.
logging.basicConfig(level=logging.DEBUG, format="%(levelname)s:%(name)s:%(message)s")
