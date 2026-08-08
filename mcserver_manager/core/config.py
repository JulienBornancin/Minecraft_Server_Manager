# mcserver_manager/core/config.py
import yaml
import os

class ConfigError(Exception):
    """Erreur levée si la configuration est invalide."""
    pass

# Clés strictement obligatoires : Server ne peut pas fonctionner sans elles,
# aucune valeur par défaut sensée n'existe.
REQUIRED_KEYS = ["name", "minecraft_dir", "screen_name", "java_exec", "server_jar"]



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
        for key in REQUIRED_KEYS:
             if key not in s:
                 raise ConfigError(f"Le serveur {s.get('name', '?')} n'a pas la clé '{key}'.")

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

    for key in REQUIRED_KEYS:
        if key not in server_entry:
            raise ConfigError(f"Le nouveau serveur n'a pas la clé obligatoire '{key}'.")

    servers.append(server_entry)

    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, allow_unicode=True, sort_keys=False, default_flow_style=False)