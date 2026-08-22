# mcserver_manager/core/server_properties.py
"""
Lecture et édition ciblée du fichier server.properties d'un serveur Minecraft,
sans jamais toucher aux lignes/paramètres non gérés par l'application.
"""
from __future__ import annotations
import shutil
import os
import re
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from mcserver_manager.core.server_model import Server

# Clés de server.properties exposées dans l'UI, avec leur type de conversion
MANAGED_PROPERTIES = {
    "max-players": int,
    "allow-flight": lambda v: v.strip().lower() == "true",
    "enable-command-block": lambda v: v.strip().lower() == "true",
    "online-mode": lambda v: v.strip().lower() == "true",
    "view-distance": int,
}
RAM_PATTERN = re.compile(r"-Xm[xs](\d+[GgMm])")

def _backup_before_write(path: str) -> None:
    """Crée une copie .bak avant modification, écrasée à chaque nouvel appel."""
    shutil.copy2(path, path + ".bak")

def read_properties(properties_path: str) -> dict:
    """
    Lit server.properties et retourne uniquement les clés gérées par
    l'application (MANAGED_PROPERTIES), converties dans leur type Python.
    Une clé absente du fichier n'apparaît pas dans le résultat (pas de
    valeur par défaut inventée ici : c'est à l'appelant de décider).
    """
    if not os.path.exists(properties_path):
        return {}

    result = {}
    with open(properties_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            if key in MANAGED_PROPERTIES:
                converter = MANAGED_PROPERTIES[key]
                try:
                    result[key] = converter(value)
                except (ValueError, TypeError):
                    continue  # valeur mal formée dans le fichier : on l'ignore plutôt que planter

    return result

def update_properties(properties_path: str, updates: dict) -> None:
    """
    Met à jour uniquement les clés présentes dans `updates` au sein de
    server.properties, en préservant strictement tout le reste du fichier
    (commentaires, ordre, autres paramètres non gérés).

    `updates` : dict du style {"max-players": 30, "allow-flight": True}
    Les valeurs bool sont converties en "true"/"false" (format Minecraft),
    les autres types en str() simple.
    """
    if not os.path.exists(properties_path):
        raise FileNotFoundError(f"server.properties introuvable : {properties_path}")

    _backup_before_write(properties_path)

    with open(properties_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    remaining_updates = dict(updates)
    new_lines = []

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            new_lines.append(line)
            continue

        key = stripped.split("=", 1)[0].strip()
        if key in remaining_updates:
            value = remaining_updates.pop(key)
            formatted_value = "true" if value is True else "false" if value is False else str(value)
            new_lines.append(f"{key}={formatted_value}\n")
        else:
            new_lines.append(line)

    # Clés demandées mais absentes du fichier d'origine : on les ajoute à la fin
    for key, value in remaining_updates.items():
        formatted_value = "true" if value is True else "false" if value is False else str(value)
        new_lines.append(f"{key}={formatted_value}\n")

    with open(properties_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

def read_ram_from_start_sh(start_sh_path: str) -> dict:
    """
    Cherche les flags -Xmx/-Xms dans un script de lancement.
    Retourne {"min_ram": "...", "max_ram": "..."} pour les valeurs trouvées
    (clé absente si le flag correspondant n'est pas présent dans le script).
    """
    if not os.path.exists(start_sh_path):
        return {}

    result = {}
    with open(start_sh_path, "r", encoding="utf-8") as f:
        content = f.read()

    xmx_match = re.search(r"-Xmx(\d+[GgMm])", content)
    xms_match = re.search(r"-Xms(\d+[GgMm])", content)

    if xmx_match:
        result["max_ram"] = xmx_match.group(1)
    if xms_match:
        result["min_ram"] = xms_match.group(1)

    return result


def update_ram_in_start_sh(start_sh_path: str, min_ram: str = None, max_ram: str = None) -> None:
    """
    Met à jour les flags -Xmx/-Xms dans le script de lancement, en
    préservant tout le reste du script à l'identique. Ne touche qu'aux
    valeurs fournies (min_ram et/ou max_ram peuvent être omis).
    """
    if not os.path.exists(start_sh_path):
        raise FileNotFoundError(f"Script de lancement introuvable : {start_sh_path}")

    _backup_before_write(start_sh_path)

    with open(start_sh_path, "r", encoding="utf-8") as f:
        content = f.read()

    if max_ram:
        content = re.sub(r"-Xmx\d+[GgMm]", f"-Xmx{max_ram}", content)
    if min_ram:
        content = re.sub(r"-Xms\d+[GgMm]", f"-Xms{min_ram}", content)

    with open(start_sh_path, "w", encoding="utf-8") as f:
        f.write(content)

def read_server_settings(server: "Server") -> dict:
    """
    Lit les 4 réglages exposés dans l'UI pour un serveur donné :
    max-players, allow-flight, enable-command-block (server.properties)
    et min_ram/max_ram (start.sh si utilisé, sinon config.yml directement).
    """
    properties_path = os.path.join(server.minecraft_dir, "server.properties")
    settings = read_properties(properties_path)

    if server.start_sh:
        start_sh_path = os.path.join(server.minecraft_dir, server.start_sh)
        settings.update(read_ram_from_start_sh(start_sh_path))
    else:
        settings["min_ram"] = server.min_ram
        settings["max_ram"] = server.max_ram

    return settings


