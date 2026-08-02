import os
import time
import subprocess
import psutil
import re
import threading
import logging
from PySide6.QtCore import QThread
from mcserver_manager.core.log_tailer import LogTailer

logger = logging.getLogger(__name__)

class Server:
    def __init__(self, config):
        self.name = config['name']
        self.minecraft_dir = config['minecraft_dir']
        self.screen_name = config['screen_name']
        self.server_jar = config['server_jar']
        self.java_exec = config['java_exec']
        self.min_ram = config.get('min_ram', '1G')
        self.max_ram = config.get('max_ram', '2G')
        self.start_sh = config.get('start_sh', None)
        self.backup_dir = config.get('backup_dir', os.path.join(self.minecraft_dir, "backups"))

        self._just_started = None
        self._status = "stopped"
        self._log_thread = None
        self._log_tailer = None
        self._psutil_proc = None

    # -------------------
    # Watcher log intégré
    # -------------------
    def _get_log_path(self):
        """
        Retourne le chemin vers le fichier log du serveur.
        Si le serveur est Vanilla/Forge/Fabric, on peut ajuster ici.
        """
        # Par défaut Forge/Fabric : latest.log
        log_dir = os.path.join(self.minecraft_dir, "logs")
        candidates = ["latest.log", "server.log"]  # si jamais un serveur vanilla ou plugin
        for fname in candidates:
            path = os.path.join(log_dir, fname)
            if os.path.exists(path):
                logger.debug(f"[{self.name}] Fichier log détecté : {path}")
                return path
        fallback = os.path.join(log_dir, "latest.log")
        logger.debug(f"[{self.name}] Aucun log trouvé, fallback : {fallback}")
        return fallback
            
    def start_status_watcher(self):
        """Démarre le LogTailer sur son propre QThread pour détecter 'running'."""
        if self._log_thread and self._log_thread.isRunning():
            return

        log_path = self._get_log_path()
        self._log_tailer = LogTailer(log_path)
        self._log_thread = QThread()
        self._log_tailer.moveToThread(self._log_thread)

        self._log_tailer.server_ready.connect(self._on_server_ready)
        self._log_thread.started.connect(self._log_tailer.start)

        self._log_thread.start()

    def stop_status_watcher(self):
        """Arrête proprement le QThread du watcher de statut."""
        if self._log_tailer:
            self._log_tailer.stop()
        if self._log_thread:
            self._log_thread.quit()
            self._log_thread.wait(2000)
        self._log_thread = None
        self._log_tailer = None

    def _on_server_ready(self):
        self._status = "running"    

    

    # -------------------
    # Status serveur
    # -------------------
    def get_status(self):
        """
        Retourne le statut actuel du serveur :
        - "starting" : serveur en cours de démarrage
        - "running"  : serveur en ligne
        - "stopped"  : serveur arrêté
        """

        java_pids = self._find_java_pids()
        screen_active = self._screen_active()

        # Cas serveur qui vient juste de démarrer
        if self._just_started and time.time() - self._just_started < 5:
            return "starting"
        elif self._just_started:
            self._just_started = None

        # Serveur actif si un processus java ou screen est trouvé
        if java_pids or screen_active:
            log_path = self._get_log_path()
            if os.path.exists(log_path):
                try:
                    # On lit les derniers octets pour déterminer si le serveur est prêt
                    with open(log_path, 'r', errors='ignore') as f:
                        f.seek(max(0, os.path.getsize(log_path) - 8192))
                        last_lines = f.read()

                    # Détection via message classique de démarrage terminé
                    if re.search(r"(Done \(|Server took .* to start|Dedicated server took .* seconds to load)", 
                                last_lines, re.IGNORECASE):
                        self._status = "running"
                        return "running"
                    else:
                        return "starting"
                except Exception as e:
                    logger.error(f"{self.name} get_status erreur: {e}")
                    return "starting"
            else:
                return "starting"

        # Aucun processus détecté => serveur arrêté
        return "stopped"



    # -------------------
    # Commandes serveur
    # -------------------
    def start(self):
        self.cleanup_screens()
        if self._find_java_pids():
            logger.warning(f"{self.name} déjà en cours d'exécution.")
            return

        if self.start_sh:
            cmd = f"screen -dmS {self.screen_name} bash ./{self.start_sh}"
        else:
            cmd = f"{self.java_exec} -Xmx{self.max_ram} -Xms{self.min_ram} -jar {self.server_jar} nogui"

        subprocess.Popen(cmd, shell=True, cwd=self.minecraft_dir)
        logger.info(f"{self.name} démarrage lancé...")
        self._just_started = time.time()
        self._status = "starting"
        self.start_status_watcher()

    def stop(self):
        try:
            result = subprocess.run(["screen", "-ls"], capture_output=True, text=True)
            sessions = [line.strip().split()[0] for line in result.stdout.splitlines() if self.screen_name in line]
            if not sessions:
                logger.info(f"{self.name} n'est pas en cours d'exécution.")
                return
            for sess in sessions:
                subprocess.run(["screen", "-S", sess, "-p", "0", "-X", "stuff", "stop\n"], check=True)
                logger.info(f"{self.name} : arrêt demandé...")

            # 🕒 Attendre un peu que le serveur s'arrête (sinon le screen reste)
            time.sleep(3)

            # 💥 Ferme les sessions screen restantes
            result = subprocess.run(["screen", "-ls"], capture_output=True, text=True)
            sessions = [line.strip().split()[0] for line in result.stdout.splitlines() if self.screen_name in line]
            for sess in sessions:
                subprocess.run(["screen", "-S", sess, "-X", "quit"])
                logger.info(f"{self.name} : session screen fermée ({sess})")

        except Exception as e:
            logger.error(f"{self.name} : erreur lors de l'arrêt: {e}")



    def restart(self):
        """
        Lance uniquement l'arrêt. Le redémarrage effectif est piloté
        de façon asynchrone par la GUI (voir restart_clicked / _check_restart_progress),
        pour ne pas bloquer le thread principal en attendant l'arrêt complet.
        """
        self.stop()

    # -------------------
    # Screens et processus
    # -------------------
    def cleanup_screens(self):
        try:
            result = subprocess.run(["screen", "-ls"], capture_output=True, text=True)
            for line in result.stdout.splitlines():
                if self.screen_name in line:
                    session = line.strip().split()[0]
                    subprocess.run(["screen", "-S", session, "-X", "quit"])
                    logger.info(f"{self.name} : ancienne session {session} fermée")
        except Exception as e:
            logger.error(f"{self.name} : erreur nettoyage screens: {e}")

    def _find_java_pids(self):
        java_pids = []
        server_path = os.path.abspath(self.minecraft_dir)
        for proc in psutil.process_iter(['pid', 'name', 'cmdline', 'cwd']):
            try:
                if proc.info['name'] != 'java':
                    continue
                cwd = proc.info.get('cwd')
                cmdline_list = proc.info.get('cmdline') or []
                if cwd and os.path.abspath(cwd).startswith(server_path):
                    java_pids.append(proc.info['pid'])
                    continue
                if server_path in " ".join(cmdline_list):
                    java_pids.append(proc.info['pid'])
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return java_pids

    def _screen_active(self):
        try:
            result = subprocess.run(["screen", "-ls"], capture_output=True, text=True)
            for line in result.stdout.splitlines():
                if self.screen_name in line:
                    return True
        except Exception as e:
            logger.error(f"{self.name} : erreur detection screen: {e}")
        return False

    # -------------------
    # CPU / RAM
    # -------------------
    def get_cpu_ram(self):
        java_pids = self._find_java_pids()
        if not java_pids:
            return 0, 0
        try:
            pid = java_pids[0]
            if self._psutil_proc is None or self._psutil_proc.pid != pid:
                # Nouveau process (ou premier appel) : on initialise la mesure
                self._psutil_proc = psutil.Process(pid)
                self._psutil_proc.cpu_percent(interval=None)  # amorce, valeur ignorée
                return 0, 0
            ram = self._psutil_proc.memory_info().rss / 1024 / 1024
            cpu = self._psutil_proc.cpu_percent(interval=None)
            return ram, cpu
        except psutil.NoSuchProcess:
            self._psutil_proc = None
            return 0, 0