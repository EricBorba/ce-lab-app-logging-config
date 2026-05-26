import logging
import structlog


def configure_logging(log_file="/home/ubuntu/app/application.log"):
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format="%(message)s",
    )

    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.stdlib.add_log_level,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
    )
