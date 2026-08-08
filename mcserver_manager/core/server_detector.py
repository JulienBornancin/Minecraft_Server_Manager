# mcserver_manager/core/server_detector.py
"""
Auto-détection de la configuration d'un serveur Minecraft déjà installé,
à partir de son dossier, pour pré-remplir le formulaire d'ajout dans l'UI.
"""

import os
import re

# Scripts de lancement courants, par ordre de préférence
START_SCRIPT_CANDIDATES = ["start.sh", "run.sh", "start.bash"]

# Fragments de nom de fichier à exclure d'une détection de .jar serveur
# (installeurs, pas de vrais jars de serveur exécutables directement)
JAR_EXCLUDE_PATTERNS = ["installer", "-installer", "_installer"]


def detect_server_config(server_dir: str) -> dict:
    """
    Analyse un dossier de serveur Minecraft déjà installé et retourne
    un dict avec les champs détectables pré-remplis :
    - name : nom du dossier
    - screen_name : slug unique dérivé du nom
    - start_sh OU server_jar : selon ce qui est trouvé (start_sh prioritaire)

    Les champs non détectables (minecraft_dir, java_exec, min_ram, max_ram)
    ne sont pas inclus ici : à l'appelant de les compléter avec ses propres
    valeurs par défaut ou ce que l'utilisateur choisit dans le formulaire.

    Ne lève pas d'exception si rien n'est trouvé : retourne un dict partiel,
    à l'utilisateur de compléter manuellement les champs manquants.
    """
    server_dir = os.path.abspath(server_dir)
    folder_name = os.path.basename(server_dir.rstrip(os.sep))

    result = {
        "name": folder_name,
        "screen_name": _slugify(folder_name),
    }

    start_sh = _detect_start_script(server_dir)
    if start_sh:
        result["start_sh"] = start_sh
    else:
        server_jar = _detect_server_jar(server_dir)
        if server_jar:
            result["server_jar"] = server_jar

    return result


def _slugify(name: str) -> str:
    """
    Convertit un nom en identifiant simple utilisable comme nom de session
    screen : minuscules, espaces/caractères spéciaux remplacés par des
    underscores, pas de caractères accentués ou non-ASCII.
    """
    slug = name.strip().lower()
    slug = re.sub(r"[^a-z0-9_-]+", "_", slug)
    slug = re.sub(r"_+", "_", slug).strip("_")
    return slug or "server"


def _detect_start_script(server_dir: str) -> str | None:
    """Retourne le nom du premier script de lancement trouvé, sinon None."""
    for candidate in START_SCRIPT_CANDIDATES:
        if os.path.isfile(os.path.join(server_dir, candidate)):
            return candidate
    return None


def _detect_server_jar(server_dir: str) -> str | None:
    """
    Retourne le nom du .jar le plus probable pour lancer le serveur,
    en excluant les jars d'installeurs. Heuristique : le plus gros
    fichier .jar à la racine du dossier (un jar de serveur complet
    pèse généralement plusieurs dizaines de Mo, contrairement à un
    petit jar utilitaire ou un installeur).
    """
    try:
        entries = os.listdir(server_dir)
    except OSError:
        return None

    jar_candidates = []
    for entry in entries:
        if not entry.lower().endswith(".jar"):
            continue
        if any(pattern in entry.lower() for pattern in JAR_EXCLUDE_PATTERNS):
            continue
        full_path = os.path.join(server_dir, entry)
        if os.path.isfile(full_path):
            jar_candidates.append((entry, os.path.getsize(full_path)))

    if not jar_candidates:
        return None

    # Le plus gros jar est le candidat le plus probable
    jar_candidates.sort(key=lambda item: item[1], reverse=True)
    return jar_candidates[0][0]