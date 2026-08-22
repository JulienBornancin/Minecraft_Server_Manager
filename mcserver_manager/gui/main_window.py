# mcserver_manager/gui/main_window.py
# -*- coding: utf-8 -*-
"""
MC Server Manager GUI v2 - Moderne et stable
Dependencies: PySide6, pyqtgraph, psutil
"""

import os
import time
import logging
from collections import deque
from xmlrpc import server

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QTextEdit, QGroupBox, QMessageBox
)
from PySide6.QtCore import QTimer, QThread
from mcserver_manager.core.log_tailer import LogTailer
from PySide6.QtGui import QTextCursor
import pyqtgraph as pg

from mcserver_manager.core.server_model import Server
from mcserver_manager.gui.add_server_dialog import AddServerDialog
from mcserver_manager.gui.server_config_dialog import ServerConfigDialog
from mcserver_manager.core.config import load_config

logger = logging.getLogger(__name__)

# ----------------------
# GUI
# ----------------------
class MainWindow(QWidget):

    def __init__(self, servers: list[Server]):
        super().__init__()

        if not servers:
            raise ValueError("Aucun serveur fourni à la GUI")

        self.servers = servers
        self.current_server = servers[0]

        # --- Logs ---
        self._log_thread = None
        self._log_tailer = None


        # --- Historique CPU/RAM ---
        self.history_length = 120
        self.cpu_history = deque([0]*self.history_length, maxlen=self.history_length)
        self.ram_history = deque([0]*self.history_length, maxlen=self.history_length)

        # --- Fenêtre principale ---
        self.setWindowTitle("MC Server Manager")
        self.resize(1200, 700)
        self.showMaximized()

        # --- Initialisation UI ---
        self.init_ui()  # ici tu configures tous tes widgets et plots

        # --- Watcher logs du serveur courant ---
        if self.current_server:
            logger.debug(f"Lancement du watcher de logs pour {self.current_server.name}")
            self.current_server.start_status_watcher()  # pour la détection d’état (modèle)
            self.start_log_watcher(self.current_server) # pour les logs visuels (UI)

        # --- Timer pour updater CPU/RAM/status ---
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_info)
        self.timer.start(1000)

    # ----------------------
    # UI
    # ----------------------
    def init_ui(self):
        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        # Dropdown serveur
        self.server_dropdown = QComboBox()
        for s in self.servers:
            self.server_dropdown.addItem(s.name)
        self.server_dropdown.currentIndexChanged.connect(self.change_server)

        dropdown_layout = QHBoxLayout()
        dropdown_layout.addWidget(self.server_dropdown, stretch=1)
        self.add_server_btn = QPushButton("➕ Ajouter un serveur")
        self.add_server_btn.setFixedHeight(35)
        self.add_server_btn.clicked.connect(self.add_server_clicked)
        dropdown_layout.addWidget(self.add_server_btn)
        main_layout.addLayout(dropdown_layout)

        # Status label
        self.status_label = QLabel("Status: 🟥 Arrêté | RAM: 0 Mo | CPU: 0%")
        self.status_label.setStyleSheet("font-size: 16px; color: #e0e0e0;")
        main_layout.addWidget(self.status_label)

        # Boutons
        button_layout = QHBoxLayout()
        self.start_btn = QPushButton("▶ Start")
        self.stop_btn = QPushButton("⏹ Stop")
        self.restart_btn = QPushButton("🔄 Restart")
        self.backup_btn = QPushButton("💾 Backup")
        self.config_btn = QPushButton("⚙️ Configuration")
        for btn in [self.start_btn, self.stop_btn, self.restart_btn, self.backup_btn, self.config_btn]:
            btn.setFixedHeight(35)
            button_layout.addWidget(btn)

        self.start_btn.clicked.connect(self.start_clicked)
        self.stop_btn.clicked.connect(self.stop_clicked)
        self.restart_btn.clicked.connect(self.restart_clicked)
        self.backup_btn.clicked.connect(self.backup_clicked)
        self.config_btn.clicked.connect(self.config_clicked)
        main_layout.addLayout(button_layout)

        # Graphiques CPU/RAM
        graph_box = QGroupBox("Statistiques Serveur")
        graph_layout = QHBoxLayout()
        self.graph_widget = pg.GraphicsLayoutWidget()
        self.cpu_plot = self.graph_widget.addPlot(title="CPU (%)")
        self.cpu_curve = self.cpu_plot.plot(pen=pg.mkPen(color='#ff5555', width=2))
        self.cpu_plot.showGrid(x=True, y=True, alpha=0.3)
        self.cpu_plot.setYRange(0, 100)
        self.ram_plot = self.graph_widget.addPlot(title="RAM (Mo)")
        self.ram_curve = self.ram_plot.plot(pen=pg.mkPen(color='#55aaff', width=2))
        self.ram_plot.showGrid(x=True, y=True, alpha=0.3)
        self.ram_plot.setYRange(0, 100)
        graph_layout.addWidget(self.graph_widget)
        graph_box.setLayout(graph_layout)
        main_layout.addWidget(graph_box)

        # Logs
        logs_box = QGroupBox("Logs Minecraft")
        logs_layout = QVBoxLayout()
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        logs_layout.addWidget(self.log_text)
        logs_box.setLayout(logs_layout)
        main_layout.addWidget(logs_box, 1)

        # Commandes
        cmd_box = QGroupBox("Commande Minecraft")
        cmd_layout = QVBoxLayout()
        self.cmd_input = QTextEdit()
        self.cmd_input.setFixedHeight(50)
        self.cmd_send = QPushButton("Envoyer 💬")
        self.cmd_send.setFixedHeight(35)
        self.cmd_send.clicked.connect(self.send_command_clicked)
        cmd_layout.addWidget(self.cmd_input)
        cmd_layout.addWidget(self.cmd_send)
        cmd_box.setLayout(cmd_layout)
        main_layout.addWidget(cmd_box)

        # --- Style global ---
        self.setStyleSheet("""
            QWidget { background-color: #1e1e1e; color: #e0e0e0; font-family: 'JetBrains Mono'; font-size: 13px; }
            QPushButton { background-color: #2196f3; color: white; border-radius: 6px; font-weight: bold; padding: 6px 12px; }
            QPushButton:hover { background-color: #42a5f5; }
            QPushButton:disabled { background-color: #555; color: #aaa; }
            QTextEdit { background-color: #111; color: #00ff00; border: 2px solid #333; border-radius: 6px; font-size: 12px; }
            QGroupBox { border: 1px solid #444; border-radius: 8px; margin-top: 10px; padding-top: 10px; }
            QGroupBox::title { color: #2196f3; left: 10px; padding: 0 4px; }
            QComboBox { background-color: #2c2c2c; border: 1px solid #444; border-radius: 6px; padding: 4px; color: #e0e0e0; font-size: 20px; font-weight: bold; }
        """)

    # ----------------------
    # Gestion serveur
    # ----------------------
    def get_current_server(self) -> Server:
        return self.current_server

    def change_server(self, index):
        if 0 <= index < len(self.servers):
            # 🔸 Stoppe le watcher de logs du serveur précédent
            self.stop_log_watcher()

            # 🔹 Change le serveur courant
            self.current_server = self.servers[index]
            self.log_text.clear()

            # 🔹 Relance le watcher de logs pour le nouveau serveur
            self.start_log_watcher(self.current_server)

    def add_server_clicked(self):
        dialog = AddServerDialog(config_path="config.yml", parent=self)
        if dialog.exec() and dialog.new_server_entry:
            self._reload_servers()

    def _reload_servers(self):
        """Recharge la liste des serveurs depuis config.yml et met à jour le dropdown."""
        try:
            config_data = load_config("config.yml")
        except Exception as e:
            logger.error(f"Erreur rechargement config après ajout : {e}")
            return

        existing_names = {s.name for s in self.servers}
        for cfg in config_data["servers"]:
            if cfg["name"] not in existing_names:
                new_server = Server(cfg)
                self.servers.append(new_server)
                self.server_dropdown.addItem(new_server.name)

        logger.info(f"Liste des serveurs rechargée ({len(self.servers)} au total)")

    # ----------------------
    # Logs watcher
    # ----------------------
    def start_log_watcher(self, server: Server):
        """Démarre le LogTailer sur son propre QThread pour l'affichage des logs."""
        self.stop_log_watcher()  # sécurité : ferme l'ancien si présent

        log_path = server._get_log_path()

        self._log_tailer = LogTailer(log_path)
        self._log_thread = QThread()
        self._log_tailer.moveToThread(self._log_thread)

        self._log_tailer.new_lines.connect(self.append_log_lines)
        self._log_thread.started.connect(self._log_tailer.start)

        self._log_thread.start()

    def stop_log_watcher(self):
        """Arrête proprement le QThread d'affichage des logs."""
        if self._log_tailer:
            self._log_tailer.stop()
        if self._log_thread:
            self._log_thread.quit()
            self._log_thread.wait(2000)
        self._log_thread = None
        self._log_tailer = None

    def append_log_lines(self, lines):
        """Ajoute les lignes de log dans la zone de texte."""
        if not lines:
            return

        logger.debug(f"append_log_lines reçu {len(lines)} lignes")

        # Prépare le texte à insérer
        text = ''.join(line.rstrip() + '\n' for line in lines[-500:])  # max 500 lignes à la fois

        # Empêche les scroll glitches
        scrollbar = self.log_text.verticalScrollBar()
        at_bottom = scrollbar.value() >= scrollbar.maximum() - 5

        cursor = self.log_text.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(text)
        self.log_text.setTextCursor(cursor)

        # Scroll auto si on était en bas
        if at_bottom:
            scrollbar.setValue(scrollbar.maximum())


    # ----------------------
    # Boutons
    # ----------------------
    def start_clicked(self):
        self.current_server.start()
        self.update_info()

    def stop_clicked(self):
        self.current_server.stop()

    def restart_clicked(self):
        server = self.current_server
        self.restart_btn.setEnabled(False)
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.status_label.setText(f"Status: 🔄 Redémarrage en cours (arrêt de {server.name}...)")

        server.restart()  # équivaut à server.stop(), voir Server.restart()

        self._restart_target_server = server
        self._restart_start_time = time.time()
        self._restart_timer = QTimer()
        self._restart_timer.timeout.connect(self._check_restart_progress)
        self._restart_timer.start(500)  # vérifie toutes les 500ms, sans bloquer

    def _check_restart_progress(self):
        server = self._restart_target_server
        elapsed = time.time() - self._restart_start_time
        timeout = 60

        if server.get_status() == "stopped":
            self._restart_timer.stop()
            self.status_label.setText(f"Status: 🔄 Redémarrage en cours (relance de {server.name}...)")
            server.start()
            self.update_info()
        elif elapsed > timeout:
            self._restart_timer.stop()
            logger.warning(f"{server.name} : redémarrage dépassé {timeout}s, relance forcée")
            server.start()
            self.update_info()

    def backup_clicked(self):
        self.current_server.backup()
        QMessageBox.information(self, "Backup", f"Backup créé pour {self.current_server.name}.")

    def config_clicked(self):
        server = self.current_server
        dialog = ServerConfigDialog(server, config_path="config.yml", parent=self)
        dialog.exec()

        if dialog.moved_to:
            server.minecraft_dir = dialog.moved_to
            logger.info(f"{server.name} : minecraft_dir mis à jour -> {dialog.moved_to}")
            # Les watchers dépendent de minecraft_dir (chemin des logs) : on les relance
            server.stop_status_watcher()
            server.start_status_watcher()
            if server is self.current_server:
                self.start_log_watcher(server)
                
    def send_command_clicked(self):
        cmd = self.cmd_input.toPlainText().strip()
        if cmd:
            self.current_server.send_command(cmd)
            self.cmd_input.clear()

    # ----------------------
    # Update CPU/RAM/status
    # ----------------------

    def update_info(self):
        server = self.get_current_server()
        if not server:
            return

        # Récupère le statut actuel depuis la classe Server
        status = server.get_status()

        # PID et usage CPU/RAM
        pid_list = server._find_java_pids()
        if pid_list:
            ram, cpu = server.get_cpu_ram()
        else:
            ram, cpu = 0, 0

        # Historique
        self.cpu_history.append(cpu)
        self.ram_history.append(ram)

        x = list(range(-len(self.cpu_history)+1, 1))
        self.cpu_curve.setData(x, list(self.cpu_history))
        self.ram_curve.setData(x, list(self.ram_history))

        self.cpu_plot.setXRange(-self.history_length+1, 0)
        self.ram_plot.setXRange(-self.history_length+1, 0)

        self.cpu_plot.setYRange(0, max(120, max(self.cpu_history)*1.2))
        self.ram_plot.setYRange(0, max(100, max(self.ram_history)*1.2))

        # --- Label status ---
        if status == "running":
            pid_str = ', '.join(map(str, pid_list))
            status_text = f"Status: ✅ En ligne | PID: {pid_str} | RAM: {ram:.1f} Mo | CPU: {cpu:.1f}%"
        elif status == "starting":
            status_text = f"Status: ⏳ Démarrage... | RAM: {ram:.1f} Mo | CPU: {cpu:.1f}%"
        else:
            status_text = f"Status: 🟥 Arrêté | RAM: {ram:.1f} Mo | CPU: {cpu:.1f}%"

        self.status_label.setText(status_text)

        # --- Boutons ---
        self.start_btn.setEnabled(status == "stopped")
        self.stop_btn.setEnabled(status == "running")
        self.restart_btn.setEnabled(status in ["running", "stopped"])
        self.backup_btn.setEnabled(True)

        # Relancer le watcher de statut si besoin (ex: il s'est arrêté suite à une erreur)
        if not server._watcher_restart_in_progress and (
            server._log_thread is None or not server._log_thread.isRunning()
        ):
            server.start_status_watcher()

    # ----------------------
    # Fermeture des threads
    # ----------------------
    
    def closeEvent(self, event):
        """Stoppe les threads proprement à la fermeture."""
        logger.debug("Fermeture de la fenêtre — arrêt des watchers")
        try:
            self.stop_log_watcher()
            for s in self.servers:
                s.stop_status_watcher()
        finally:
            event.accept()

