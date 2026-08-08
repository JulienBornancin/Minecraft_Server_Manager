# mcserver_manager/main.py
# -*- coding: utf-8 -*-
"""
Point d'entrée de MC Server Manager
"""

import sys
import os
from PySide6.QtWidgets import QApplication
from mcserver_manager.gui.main_window import MainWindow
from mcserver_manager.core.config import load_config
from mcserver_manager.core.server_model import Server
from mcserver_manager.core.logging_utils import setup_logger


def main():
    # 0️⃣ Initialisation du logging (console + fichier), avant tout le reste
    #    pour capturer même les erreurs de chargement de config.
    #    Le fichier de log est toujours écrit à côté de ce fichier main.py,
    #    peu importe le répertoire de travail courant au lancement
    #    (important pour un lancement via raccourci/service).
    
    log_dir = os.path.dirname(os.path.abspath(__file__))
    log_file = os.path.join(log_dir, "mcserver_manager.log")
    logger = setup_logger(log_file=log_file)

    # 1️⃣ Initialisation de l'application Qt
    app = QApplication(sys.argv)

    # 2️⃣ Chargement de la configuration
    try:
        config_data = load_config("config.yml")
        server_configs = config_data["servers"]
    except Exception as e:
        logger.error(f"Erreur lors du chargement de la configuration : {e}")
        sys.exit(1)

    # 3️⃣ Création des objets Server
    servers = [Server(cfg) for cfg in server_configs]

    if not servers:
        logger.error("❌ Aucun serveur défini dans config.yml")
        sys.exit(1)

    # 4️⃣ Lancement de la GUI
    logger.info(f"Lancement de la GUI avec {len(servers)} serveur(s) configuré(s)")
    window = MainWindow(servers)
    window.show()

    # 5️⃣ Boucle principale
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
