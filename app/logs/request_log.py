import logging
from app.paths import DATA_DIR


def write_log(log_file_name: str, message: str, data=None, log_level=logging.INFO):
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
