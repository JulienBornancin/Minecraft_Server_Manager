# scripts/test_add_dialog.py
import sys
from PySide6.QtWidgets import QApplication
from mcserver_manager.gui.add_server_dialog import AddServerDialog

app = QApplication(sys.argv)
dialog = AddServerDialog(config_path="/tmp/test_config.yml")
dialog.exec()
print("Résultat :", dialog.new_server_entry)