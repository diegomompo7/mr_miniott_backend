import logging

APP_LOGGER = "mr_miniott_backend"
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def configure_logging(level: str) -> None:
    """Print the app's log messages in the console, from `level` upwards."""
    logging.basicConfig(format=LOG_FORMAT)
    logging.getLogger(APP_LOGGER).setLevel(level)
