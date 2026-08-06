# mcserver_manager/core/config.py
import yaml
import os

class ConfigError(Exception):
    """Erreur levée si la configuration est invalide."""
    pass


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

    # Validation minimale
    # Clés strictement obligatoires : Server ne peut pas fonctionner sans elles,
    # aucune valeur par défaut sensée n'existe.
    REQUIRED_KEYS = ["name", "minecraft_dir", "screen_name", "java_exec", "server_jar"]

    for s in servers:
        for key in REQUIRED_KEYS:
             if key not in s:
                 raise ConfigError(f"Le serveur {s.get('name', '?')} n'a pas la clé '{key}'.")

    return data
