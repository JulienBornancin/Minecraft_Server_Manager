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
    Vérifie en priorité le répertoire de travail (cwd) du processus,
    plus fiable que la ligne de commande seule.
    """
    pids = []
    server_path = os.path.abspath(minecraft_dir)
    for proc in psutil.process_iter(['pid', 'name', 'cmdline', 'cwd']):        
        try:
            name = (proc.info.get('name') or '').lower()
            if 'java' not in name:
                continue

            cwd = proc.info.get('cwd')
            cmdline = proc.info.get('cmdline') or []
            if not isinstance(cmdline, (list, tuple)):
                cmdline = [str(cmdline)]

            if cwd and os.path.abspath(cwd).startswith(server_path):
                pids.append(proc.pid)
                continue
    
            if server_path in " ".join(cmdline):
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
    """
    Retourne les infos CPU/RAM d'un processus donné.

    ATTENTION : cpu_percent() nécessite deux mesures espacées dans le temps
    pour être significatif. Cette fonction étant stateless (pas d'instance
    Process conservée entre deux appels), le CPU retourné ici est calculé
    depuis le dernier appel cpu_percent() sur CE PID par n'importe quel
    appelant du process courant (comportement global de psutil par PID).
    Un premier appel sur un PID jamais mesuré retournera cpu=0.0.
    """
    try:
        proc = psutil.Process(pid)
        with proc.oneshot():
            cpu = proc.cpu_percent(interval=None)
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
    """
    Exécute une commande shell avec gestion d'erreurs.
    Retourne toujours un subprocess.CompletedProcess, même en cas d'erreur
    avec check=True (returncode non nul reflète alors l'échec, à vérifier
    par l'appelant plutôt que de laisser fuiter l'exception).
    """
    try:
        result = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, check=check)
        if result.stdout:
            logger.debug(result.stdout.strip())
        if result.stderr:
            logger.warning(result.stderr.strip())
        return result
    except subprocess.CalledProcessError as e:
        logger.error(f"Erreur à l'exécution de la commande '{cmd}': {e.stderr}")
        return subprocess.CompletedProcess(
            args=cmd, returncode=e.returncode, stdout=e.stdout, stderr=e.stderr
        )

def open_folder_in_file_manager(folder_path: str) -> bool:
    """
    Ouvre le dossier donné dans le gestionnaire de fichiers système par défaut.
    Retourne True si la commande a pu être lancée, False sinon (dossier
    inexistant, ou xdg-open indisponible sur le système).
    """
    if not os.path.isdir(folder_path):
        logger.warning(f"Impossible d'ouvrir le dossier, introuvable : {folder_path}")
        return False

    try:
        subprocess.Popen(["xdg-open", folder_path])
        return True
    except FileNotFoundError:
        logger.error("xdg-open introuvable sur ce système.")
        return False