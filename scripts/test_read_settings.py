# scripts/test_read_settings.py
"""Script manuel de validation : lecture des paramètres sur un vrai serveur."""

from mcserver_manager.core.server_properties import (
    read_properties,
    read_ram_from_start_sh,
)

SERVER_DIR = "/home/server-julien/Server_Jeux/Minecraft/Absolution_Server"

properties_path = f"{SERVER_DIR}/server.properties"
print("--- Lecture de server.properties ---")
print(read_properties(properties_path))

start_sh_path = f"{SERVER_DIR}/start.sh"
print("\n--- Lecture de la RAM dans start.sh ---")
print(read_ram_from_start_sh(start_sh_path))