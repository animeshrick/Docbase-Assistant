import logging
from app.paths import DATA_DIR


def _debug_enabled():
    # Imported here, not at the top, because config.py imports this module.
    from app.config import get_setting
    return get_setting("DEBUG", "False").strip().lower() == "true"


def write_log(log_file_name: str, message: str, data=None, log_level=logging.INFO):
    # INFO is written only when DEBUG=True in .env. WARNING and ERROR are always written.
    if log_level == logging.INFO and not _debug_enabled():
        return

    log_dir = DATA_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    file_name = log_file_name if log_file_name != "" else "request.log"

    logger = logging.getLogger(file_name)
    if not logger.handlers:
        handler = logging.FileHandler(log_dir / file_name, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False

    text = message if data is None else f"{message} | {data}"
    logger.log(log_level, text)
