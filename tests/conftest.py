import os

# The test session must not write log files to the developer's profile directory.
# Tests of file logging pass an explicit temporary directory to configure_logging.
os.environ.setdefault("BI_LOG_TO_FILE", "false")
