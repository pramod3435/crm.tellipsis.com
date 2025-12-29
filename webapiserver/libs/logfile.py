import logging
from logging.handlers import RotatingFileHandler

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
logger.propagate = False

# Create a rotating file handler
handler = RotatingFileHandler('/var/log/webapiserver/ringoncore.log', maxBytes=5*1024*1024, backupCount=5)
handler.setLevel(logging.DEBUG)

# Create a formatter and add it to the handler
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)

# Add the handler to the logger
logger.addHandler(handler)

def logwrite(text):
    logger.info(f'{text}')
    return 1

