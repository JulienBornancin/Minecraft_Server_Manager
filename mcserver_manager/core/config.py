# mcserver_manager/core/config.py
import yaml
import os
import shutil

class ConfigError(Exception):
    """Erreur levée si la configuration est invalide."""
    pass

# Clés strictement obligatoires : Server ne peut pas fonctionner sans elles,
 # aucune valeur par défaut sensée n'existe.
STRICT_REQUIRED_KEYS = ["name", "minecraft_dir", "screen_name", "java_exec"]

def _validate_server_entry(s: dict) -> None:
    """
    Valide qu'un serveur a bien toutes les clés strictement obligatoires,
    et qu'il définit au moins un moyen de lancement : server_jar OU start_sh
    (les deux sont mutuellement possibles, Server.start() choisit l'un
    ou l'autre selon ce qui est présent).
    """
    for key in STRICT_REQUIRED_KEYS:
        if key not in s:
            raise ConfigError(f"Le serveur {s.get('name', '?')} n'a pas la clé '{key}'.")

    if not s.get("server_jar") and not s.get("start_sh"):
        raise ConfigError(
            f"Le serveur {s.get('name', '?')} doit définir soit 'server_jar' soit 'start_sh'."
        )


def load_config(config_path: str = "config.yml") -> dict:
    """
    Charge et valide le fichier YAML de configuration.
    Retourne un dictionnaire Python structuré.
    """

    if not os.path.exists(config_path):
        raise ConfigError(f"Fichier de configuration introuvable : {config_path}")

    with open(config_path, "r", encoding="utf-8") as f:
        try:
            data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ConfigError(f"Erreur de syntaxe dans le fichier YAML : {e}")

    if not data or "servers" not in data:
        raise ConfigError("Le fichier config.yml doit contenir une clé 'servers'.")

    servers = data.get("servers")
    if not isinstance(servers, list) or len(servers) == 0:
        raise ConfigError("La clé 'servers' doit être une liste non vide.")

    for s in servers:
        _validate_server_entry(s)

    return data

def add_server_to_config(server_entry: dict, config_path: str = "config.yml") -> None:
    """
    Ajoute une nouvelle entrée serveur au fichier config.yml existant.
    Lève ConfigError si le fichier est invalide, si le nom ou le screen_name
    sont déjà utilisés par un autre serveur.
    """
    data = load_config(config_path)  # réutilise la validation existante
    servers = data["servers"]

    existing_names = {s["name"] for s in servers}
    existing_screen_names = {s["screen_name"] for s in servers}

    if server_entry.get("name") in existing_names:
        raise ConfigError(f"Un serveur nommé '{server_entry.get('name')}' existe déjà.")

    if server_entry.get("screen_name") in existing_screen_names:
        raise ConfigError(
            f"Le nom de session screen '{server_entry.get('screen_name')}' est déjà utilisé."
        )

    _validate_server_entry(server_entry)
    
    servers.append(server_entry)

    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, allow_unicode=True, sort_keys=False, default_flow_style=False)

def remove_server_from_config(server_name: str, config_path: str = "config.yml") -> None:
    """
    Retire l'entrée d'un serveur du fichier config.yml.
    Ne touche à aucun fichier du serveur lui-même — uniquement la config.
    Lève ConfigError si le serveur n'existe pas dans la configuration.
    """
    data = load_config(config_path)
    servers = data["servers"]

    server_entry = next((s for s in servers if s["name"] == server_name), None)
    if server_entry is None:
        raise ConfigError(f"Aucun serveur nommé '{server_name}' trouvé dans la configuration.")

    servers.remove(server_entry)

    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, allow_unicode=True, sort_keys=False, default_flow_style=False)

def delete_server_folder(server_name: str, config_path: str = "config.yml") -> None:
    """
    Supprime physiquement le dossier d'un serveur (minecraft_dir).
    Ne touche pas à config.yml — à appeler séparément avec
    remove_server_from_config() une fois la suppression physique confirmée.

    Lève ConfigError si le serveur n'existe pas dans la configuration,
    ou si le dossier n'existe pas.
    """
    data = load_config(config_path)
    servers = data["servers"]

    server_entry = next((s for s in servers if s["name"] == server_name), None)
    if server_entry is None:
        raise ConfigError(f"Aucun serveur nommé '{server_name}' trouvé dans la configuration.")

    minecraft_dir = server_entry["minecraft_dir"]

    if not os.path.isdir(minecraft_dir):
        raise ConfigError(f"Le dossier du serveur est introuvable : {minecraft_dir}")

    try:
        shutil.rmtree(minecraft_dir)
    except OSError as e:
        raise ConfigError(f"Échec de la suppression du dossier : {e}")

        
def move_server_folder(server_name: str, new_parent_dir: str, config_path: str = "config.yml") -> str:
    """
    Déplace physiquement le dossier d'un serveur vers un nouveau dossier parent,
    puis met à jour minecraft_dir dans config.yml en conséquence.

    Le déplacement crée un sous-dossier du même nom dans new_parent_dir
    (ex: déplacer "MonServeur" installé dans /a/MonServeur vers /b/
    donne /b/MonServeur).

    Retourne le nouveau chemin complet du dossier serveur.
    Lève ConfigError si le serveur n'existe pas, si le dossier de
    destination existe déjà, ou si la destination n'est pas accessible.
    """
    data = load_config(config_path)
    servers = data["servers"]

    server_entry = next((s for s in servers if s["name"] == server_name), None)
    if server_entry is None:
        raise ConfigError(f"Aucun serveur nommé '{server_name}' trouvé dans la configuration.")

    old_dir = server_entry["minecraft_dir"]
    folder_name = os.path.basename(old_dir.rstrip(os.sep))
    new_dir = os.path.join(new_parent_dir, folder_name)

    if not os.path.isdir(old_dir):
        raise ConfigError(f"Le dossier source est introuvable : {old_dir}")

    if os.path.exists(new_dir):
        raise ConfigError(f"Un dossier existe déjà à la destination : {new_dir}")

    if not os.path.isdir(new_parent_dir):
        raise ConfigError(f"Le dossier de destination est introuvable : {new_parent_dir}")

    try:
        shutil.move(old_dir, new_dir)
    except (OSError, shutil.Error) as e:
        raise ConfigError(f"Échec du déplacement : {e}")

    server_entry["minecraft_dir"] = new_dir

    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, allow_unicode=True, sort_keys=False, default_flow_style=False)

    return new_dir