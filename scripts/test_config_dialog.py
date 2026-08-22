# scripts/test_config_dialog.py
import sys
from PySide6.QtWidgets import QApplication
from mcserver_manager.core.server_model import Server
from mcserver_manager.core.config import load_config
from mcserver_manager.gui.server_config_dialog import ServerConfigDialog

app = QApplication(sys.argv)
config_data = load_config("config.yml")
server_cfg = next(s for s in config_data["servers"] if s["name"] == "Absolution_Server")
server = Server(server_cfg)

dialog = ServerConfigDialog(server, config_path="config.yml")
dialog.exec()
print("Déplacé vers :", dialog.moved_to)