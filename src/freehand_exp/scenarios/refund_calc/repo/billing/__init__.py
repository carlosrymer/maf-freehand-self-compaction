import logging

# Verbose by default so finance ops can audit every record that was priced.
logging.basicConfig(level=logging.DEBUG, format="%(levelname)s:%(name)s:%(message)s")
