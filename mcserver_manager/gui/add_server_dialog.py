# mcserver_manager/gui/add_server_dialog.py
"""
Fenêtre (QDialog) permettant d'ajouter un serveur Minecraft déjà installé
manuellement, en le liant à l'application via config.yml.
"""

import os
import logging

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QHBoxLayout,
    QLineEdit, QPushButton, QLabel, QMessageBox,
    QToolButton, QWidget, QFileDialog
)
from PySide6.QtCore import Qt

from mcserver_manager.core.server_detector import detect_server_config
from mcserver_manager.core.config import add_server_to_config, ConfigError
from mcserver_manager.core.server_properties import read_ram_from_start_sh
from mcserver_manager.core.server_properties import read_ram_from_start_sh

logger = logging.getLogger(__name__)


class AddServerDialog(QDialog):
    """
    Dialogue d'ajout d'un serveur existant. Retourne (via self.new_server_entry)
    le dict prêt à être ajouté à config.yml, ou None si l'utilisateur annule.
    """

    def __init__(self, config_path: str = "config.yml", parent=None):
        super().__init__(parent)
        self.config_path = config_path
        self.new_server_entry = None

        self.setWindowTitle("Ajouter un serveur")
        self.resize(480, 360)
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        # --- Sélection du dossier ---
        folder_layout = QHBoxLayout()
        self.folder_input = QLineEdit()
        self.folder_input.setReadOnly(True)
        self.folder_input.setPlaceholderText("Choisis le dossier de ton serveur...")
        browse_btn = QPushButton("📁 Parcourir...")
        browse_btn.clicked.connect(self._on_browse_clicked)
        folder_layout.addWidget(self.folder_input)
        folder_layout.addWidget(browse_btn)
        main_layout.addLayout(folder_layout)

        # --- Champs pré-remplissables ---
        form_layout = QFormLayout()
        self.name_input = QLineEdit()
        self.screen_name_input = QLineEdit()
        form_layout.addRow("Nom du serveur :", self.name_input)
        form_layout.addRow("Nom de session (screen) :", self.screen_name_input)
        main_layout.addLayout(form_layout)

        # --- Info sur ce qui a été détecté (jar / start.sh) ---
        self.detection_label = QLabel("")
        self.detection_label.setWordWrap(True)
        main_layout.addWidget(self.detection_label)

        # --- Options avancées, repliables ---
        self.advanced_toggle = QToolButton()
        self.advanced_toggle.setText("▸ Options avancées")
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.setStyleSheet("QToolButton { border: none; }")
        self.advanced_toggle.clicked.connect(self._toggle_advanced)
        main_layout.addWidget(self.advanced_toggle)

        self.advanced_widget = QWidget()
        advanced_layout = QFormLayout()
        self.advanced_widget.setLayout(advanced_layout)
        self.java_exec_input = QLineEdit("java")
        self.min_ram_input = QLineEdit("1G")
        self.max_ram_input = QLineEdit("2G")
        advanced_layout.addRow("Exécutable Java :", self.java_exec_input)
        advanced_layout.addRow("RAM minimale :", self.min_ram_input)
        advanced_layout.addRow("RAM maximale :", self.max_ram_input)
        self.advanced_widget.setVisible(False)
        main_layout.addWidget(self.advanced_widget)

        # --- Boutons de validation ---
        button_layout = QHBoxLayout()
        cancel_btn = QPushButton("Annuler")
        cancel_btn.clicked.connect(self.reject)
        add_btn = QPushButton("➕ Ajouter")
        add_btn.clicked.connect(self._on_add_clicked)
        button_layout.addWidget(cancel_btn)
        button_layout.addWidget(add_btn)
        main_layout.addLayout(button_layout)

        self._detected_extra_fields = {}  # start_sh ou server_jar, selon détection

    def _toggle_advanced(self):
        expanded = self.advanced_toggle.isChecked()
        self.advanced_widget.setVisible(expanded)
        self.advanced_toggle.setText("▾ Options avancées" if expanded else "▸ Options avancées")

    def _on_browse_clicked(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Choisis le dossier de ton serveur Minecraft"
        )
        if not folder:
            return

        self.folder_input.setText(folder)
        detected = detect_server_config(folder)

        self.name_input.setText(detected.get("name", ""))
        self.screen_name_input.setText(detected.get("screen_name", ""))

        self._detected_extra_fields = {}
        if "start_sh" in detected:
            self._detected_extra_fields["start_sh"] = detected["start_sh"]
            self.detection_label.setText(f"✅ Script de lancement détecté : {detected['start_sh']}")

            start_sh_full_path = os.path.join(folder, detected["start_sh"])
            ram_info = read_ram_from_start_sh(start_sh_full_path)
            if "min_ram" in ram_info:
                self.min_ram_input.setText(ram_info["min_ram"])
            if "max_ram" in ram_info:
                self.max_ram_input.setText(ram_info["max_ram"])
        elif "server_jar" in detected:
            self._detected_extra_fields["server_jar"] = detected["server_jar"]
            self.detection_label.setText(f"✅ Fichier .jar détecté : {detected['server_jar']}")
        else:
            self.detection_label.setText(
                "⚠️ Aucun script de lancement ni .jar détecté automatiquement. "
                "Tu peux compléter ça manuellement dans les options avancées."
            )

    def _on_add_clicked(self):
        minecraft_dir = self.folder_input.text().strip()
        name = self.name_input.text().strip()
        screen_name = self.screen_name_input.text().strip()

        if not minecraft_dir:
            QMessageBox.warning(self, "Champ manquant", "Choisis d'abord un dossier de serveur.")
            return
        if not name:
            QMessageBox.warning(self, "Champ manquant", "Le nom du serveur est obligatoire.")
            return
        if not screen_name:
            QMessageBox.warning(self, "Champ manquant", "Le nom de session (screen) est obligatoire.")
            return

        server_entry = {
            "name": name,
            "minecraft_dir": minecraft_dir,
            "screen_name": screen_name,
            "java_exec": self.java_exec_input.text().strip() or "java",
            "min_ram": self.min_ram_input.text().strip() or "1G",
            "max_ram": self.max_ram_input.text().strip() or "2G",
        }
        server_entry.update(self._detected_extra_fields)

        if "server_jar" not in server_entry and "start_sh" not in server_entry:
            QMessageBox.warning(
                self, "Configuration incomplète",
                "Aucun .jar ni script de lancement n'a été détecté ou renseigné. "
                "Vérifie le dossier choisi."
            )
            return

        try:
            add_server_to_config(server_entry, self.config_path)
        except ConfigError as e:
            QMessageBox.critical(self, "Erreur", str(e))
            return

        self.new_server_entry = server_entry
        self.accept()