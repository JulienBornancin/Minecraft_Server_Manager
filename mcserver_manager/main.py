# mcserver_manager/main.py
# -*- coding: utf-8 -*-
"""
Point d'entrée de JulienCraft Manager v2
"""

import sys
from PySide6.QtWidgets import QApplication
from mcserver_manager.gui.main_window import MainWindow
from mcserver_manager.core.config import load_config
from mcserver_manager.core.server_model import Server

def main():
    # 1️⃣ Initialisation de l'application Qt
    app = QApplication(sys.argv)

    # 2️⃣ Chargement de la configuration
    try:
        config_data = load_config("config.yml")
        server_configs = config_data["servers"]
    except Exception as e:
        print(f"❌ Erreur lors du chargement de la configuration : {e}")
        sys.exit(1)

    # 3️⃣ Création des objets Server
    servers = [Server(cfg) for cfg in server_configs]

    if not servers:
        print("❌ Aucun serveur défini dans config.yml")
        sys.exit(1)

    # 4️⃣ Lancement de la GUI
    window = MainWindow(servers)
    window.show()

    # 5️⃣ Boucle principale
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
