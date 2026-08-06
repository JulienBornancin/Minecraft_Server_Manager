# mcserver_manager/core/process_utils.py
"""
Outils système pour MC Server Manager
---------------------------------------
Ce module gère :
- La détection et gestion des sessions screen
- L’inspection des processus Java (PID, CPU, RAM)
- Des utilitaires pour la stabilité du backend
"""

import subprocess
import os
import psutil
import logging

logger = logging.getLogger("mcserver_manager")


# -----------------------------------------------------------
# 🧠 Vérifie l'existence d'une session screen
# -----------------------------------------------------------
def screen_session_exists(screen_name: str) -> bool:
    """Retourne True si une session screen du nom existe."""
    try:
        result = subprocess.run(["screen", "-ls"], capture_output=True, text=True)
        return screen_name in result.stdout
    except Exception as e:
        logger.error(f"Erreur lors de la vérification des sessions screen: {e}")
        return False


# -----------------------------------------------------------
# 🔎 Trouve les processus Java liés à un dossier Minecraft
# -----------------------------------------------------------

def find_java_pids(minecraft_dir: str):
    """
    Retourne la liste des PIDs java correspondant à un serveur Minecraft.
    """
    pids = []
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            name = (proc.info.get('name') or '').lower()
            cmdline = proc.info.get('cmdline') or []
            if not isinstance(cmdline, (list, tuple)):
                cmdline = [str(cmdline)]

            if 'java' in name and minecraft_dir in " ".join(cmdline):
                pids.append(proc.pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        except Exception as e:
            logger.warning(f"Erreur analyse PID {proc.pid}: {e}")
    return pids



# -----------------------------------------------------------
# ⚙️ Infos CPU / RAM d’un processus
# -----------------------------------------------------------
def get_proc_info(pid: int) -> dict:
    """Retourne les infos CPU/RAM d’un processus donné."""
    try:
        proc = psutil.Process(pid)
        with proc.oneshot():
            cpu = proc.cpu_percent(interval=0.1)
            ram = proc.memory_info().rss / (1024 * 1024)  # en Mo
        return {"cpu": cpu, "ram": ram}
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return None


# -----------------------------------------------------------
# 🧹 Nettoyage manuel des sessions screen obsolètes
# -----------------------------------------------------------
def cleanup_screens(screen_prefix: str):
    """
    Ferme toutes les sessions screen dont le nom commence par screen_prefix.
    Utile pour purger des instances crashées.
    """
    try:
        result = subprocess.run(["screen", "-ls"], capture_output=True, text=True)
        for line in result.stdout.splitlines():
            if screen_prefix in line:
                session = line.strip().split()[0]
                subprocess.run(["screen", "-S", session, "-X", "quit"])
                logger.info(f"Session screen fermée: {session}")
    except Exception as e:
        logger.error(f"Erreur lors du nettoyage des sessions screen: {e}")


# -----------------------------------------------------------
# 🧰 Utilitaire : exécute une commande shell proprement
# -----------------------------------------------------------
def run_command(cmd: str, cwd: str = None, check: bool = False) -> subprocess.CompletedProcess:
    """Exécute une commande shell avec gestion d’erreurs."""
    try:
        result = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, check=check)
        if result.stdout:
            logger.debug(result.stdout.strip())
        if result.stderr:
            logger.warning(result.stderr.strip())
        return result
    except subprocess.CalledProcessError as e:
        logger.error(f"Erreur à l'exécution de la commande '{cmd}': {e.stderr}")
        return e
