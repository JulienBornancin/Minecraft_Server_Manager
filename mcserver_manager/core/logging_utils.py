# mcserver_manager/core/logging_utils.py
import logging
import os

def setup_logger(log_file: str = "mcserver_manager.log") -> logging.Logger:
    """
    Initialise un logger avec sortie console + fichier.
    """
    logger = logging.getLogger("mcserver_manager")
    logger.setLevel(logging.DEBUG)

    # Éviter doublons si déjà configuré
    if logger.handlers:
        return logger

    # Création des handlers
    console_handler = logging.StreamHandler()
    file_handler = logging.FileHandler(log_file, encoding="utf-8")

    # Formats
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    console_handler.setFormatter(formatter)
    file_handler.setFormatter(formatter)

    # Niveaux
    console_handler.setLevel(logging.INFO)
    file_handler.setLevel(logging.DEBUG)

    # Ajout des handlers
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    logger.debug("Logger initialisé correctement.")
    return logger
