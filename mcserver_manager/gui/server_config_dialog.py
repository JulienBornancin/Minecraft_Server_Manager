# mcserver_manager/gui/server_config_dialog.py
"""
Fenêtre (QDialog) de configuration d'un serveur existant :
affiche l'état actuel des réglages, permet de les modifier,
et propose un bouton "Déplacer" pour changer le dossier du serveur.
"""

import os
import logging

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QHBoxLayout,
    QLineEdit, QPushButton, QCheckBox, QSpinBox,
    QLabel, QMessageBox, QFileDialog
)

from mcserver_manager.core.server_properties import (
    read_server_settings, update_properties, update_ram_in_start_sh,
)
from mcserver_manager.core.config import move_server_folder, ConfigError

logger = logging.getLogger(__name__)


class ServerConfigDialog(QDialog):
    """
    Dialogue de configuration d'un serveur. `server` doit être l'instance
    Server déjà en mémoire dans MainWindow. Si le serveur est déplacé,
    `self.moved_to` contient le nouveau chemin (à MainWindow de mettre à
    jour server.minecraft_dir en conséquence après fermeture du dialogue).
    """

    def __init__(self, server, config_path: str = "config.yml", parent=None):
        super().__init__(parent)
        self.server = server
        self.config_path = config_path
        self.moved_to = None

        self.setWindowTitle(f"Configuration — {server.name}")
        self.resize(420, 400)
        self._init_ui()
        self._load_current_settings()

    def _init_ui(self):
        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        form = QFormLayout()

        self.min_ram_input = QLineEdit()
        self.max_ram_input = QLineEdit()
        form.addRow("RAM minimale :", self.min_ram_input)
        form.addRow("RAM maximale :", self.max_ram_input)

        self.max_players_input = QSpinBox()
        self.max_players_input.setRange(1, 200)
        form.addRow("Joueurs max :", self.max_players_input)

        self.view_distance_input = QSpinBox()
        self.view_distance_input.setRange(2, 32)
        form.addRow("Distance de rendu :", self.view_distance_input)

        self.allow_flight_checkbox = QCheckBox("Autoriser le vol")
        self.command_block_checkbox = QCheckBox("Autoriser les command blocks")
        self.unofficial_versions_checkbox = QCheckBox("Autoriser les versions non officielles")

        main_layout.addLayout(form)
        main_layout.addWidget(self.allow_flight_checkbox)
        main_layout.addWidget(self.command_block_checkbox)
        main_layout.addWidget(self.unofficial_versions_checkbox)

        # --- Dossier + actions ---
        self.folder_label = QLabel(f"📁 {self.server.minecraft_dir}")
        self.folder_label.setWordWrap(True)
        main_layout.addWidget(self.folder_label)

        folder_actions = QHBoxLayout()
        open_folder_btn = QPushButton("Ouvrir le dossier")
        open_folder_btn.clicked.connect(self._on_open_folder_clicked)
        move_btn = QPushButton("📦 Déplacer")
        move_btn.clicked.connect(self._on_move_clicked)
        folder_actions.addWidget(open_folder_btn)
        folder_actions.addWidget(move_btn)
        main_layout.addLayout(folder_actions)

        # --- Boutons de validation ---
        button_layout = QHBoxLayout()
        cancel_btn = QPushButton("Annuler")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("💾 Enregistrer")
        save_btn.clicked.connect(self._on_save_clicked)
        button_layout.addWidget(cancel_btn)
        button_layout.addWidget(save_btn)
        main_layout.addLayout(button_layout)

    def _load_current_settings(self):
        """Lit l'état actuel des fichiers et pré-remplit tous les champs."""
        settings = read_server_settings(self.server)

        self.min_ram_input.setText(settings.get("min_ram", self.server.min_ram))
        self.max_ram_input.setText(settings.get("max_ram", self.server.max_ram))
        self.max_players_input.setValue(settings.get("max-players", 20))
        self.view_distance_input.setValue(settings.get("view-distance", 10))
        self.allow_flight_checkbox.setChecked(settings.get("allow-flight", False))
        self.command_block_checkbox.setChecked(settings.get("enable-command-block", False))
        # online-mode inversé : coché = versions non officielles autorisées = online-mode False
        self.unofficial_versions_checkbox.setChecked(not settings.get("online-mode", True))

    def _on_open_folder_clicked(self):
        from mcserver_manager.core.process_utils import open_folder_in_file_manager
        open_folder_in_file_manager(self.server.minecraft_dir)

    def _on_move_clicked(self):
        if self.server._find_java_pids() or self.server._screen_active():
            QMessageBox.warning(
                self, "Serveur actif",
                "Arrête le serveur avant de le déplacer."
            )
            return

        new_parent_dir = QFileDialog.getExistingDirectory(
            self, "Choisis le nouveau dossier parent"
        )
        if not new_parent_dir:
            return

        try:
            new_path = move_server_folder(self.server.name, new_parent_dir, self.config_path)
        except ConfigError as e:
            QMessageBox.critical(self, "Erreur de déplacement", str(e))
            return

        self.moved_to = new_path
        self.server.minecraft_dir = new_path
        self.folder_label.setText(f"📁 {new_path}")
        QMessageBox.information(self, "Déplacement réussi", f"Serveur déplacé vers :\n{new_path}")

    def _on_save_clicked(self):
        min_ram = self.min_ram_input.text().strip()
        max_ram = self.max_ram_input.text().strip()
        try:
            from mcserver_manager.core.server_properties import _ram_to_mb
            if _ram_to_mb(min_ram) > _ram_to_mb(max_ram):
                QMessageBox.warning(
                    self, "RAM incohérente",
                    f"La RAM minimale ({min_ram}) ne peut pas dépasser la RAM maximale ({max_ram})."
                )
                return
        except ValueError as e:
            QMessageBox.warning(self, "Format invalide", str(e))
            return
        properties_path = os.path.join(self.server.minecraft_dir, "server.properties")
        updates = {
            "max-players": self.max_players_input.value(),
            "view-distance": self.view_distance_input.value(),
            "allow-flight": self.allow_flight_checkbox.isChecked(),
            "enable-command-block": self.command_block_checkbox.isChecked(),
            # inversion : case cochée -> online-mode False
            "online-mode": not self.unofficial_versions_checkbox.isChecked(),
        }

        try:
            update_properties(properties_path, updates)

            if self.server.start_sh:
                variables_path = os.path.join(self.server.minecraft_dir, "variables.txt")
                if os.path.exists(variables_path):
                    from mcserver_manager.core.server_properties import update_ram_in_java_args_file
                    update_ram_in_java_args_file(variables_path, min_ram=min_ram, max_ram=max_ram)
                else:
                    start_sh_path = os.path.join(self.server.minecraft_dir, self.server.start_sh)
                    update_ram_in_start_sh(start_sh_path, min_ram=min_ram, max_ram=max_ram)
            else:
                self.server.min_ram = min_ram
                self.server.max_ram = max_ram

        except (FileNotFoundError, OSError) as e:
            QMessageBox.critical(self, "Erreur", f"Impossible d'enregistrer : {e}")
            return

        QMessageBox.information(self, "Enregistré", "Configuration mise à jour avec succès.")
        self.accept()