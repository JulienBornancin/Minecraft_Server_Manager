# test_log_writer.py
"""
Simule un serveur Minecraft qui écrit dans son latest.log,
pour tester le LogTailer sans vrai serveur.
"""
import time

LOG_PATH = "/tmp/fake_minecraft_server/logs/latest.log"

STARTUP_LINES = [
    "[12:00:00] [Server thread/INFO]: Starting minecraft server version 1.20.1",
    "[12:00:01] [Server thread/INFO]: Loading properties",
    "[12:00:02] [Server thread/INFO]: Preparing level \"world\"",
    "[12:00:05] [Server thread/INFO]: Preparing spawn area: 50%",
    "[12:00:07] [Server thread/INFO]: Done (6.432s)! For help, type \"help\"",
]

CHAT_LINES = [
    "[12:0{}:00] [Server thread/INFO]: <Steve> Salut tout le monde",
    "[12:0{}:05] [Server thread/INFO]: Julien joined the game",
    "[12:0{}:10] [Server thread/INFO]: [Server] Sauvegarde en cours...",
]

with open(LOG_PATH, "w") as f:
    pass  # fichier vide au départ

print("Écriture des lignes de démarrage...")
for line in STARTUP_LINES:
    with open(LOG_PATH, "a") as f:
        f.write(line + "\n")
    print(f"  -> écrit: {line}")
    time.sleep(1)

print("\nServeur 'prêt'. Écriture de lignes de chat en continu (Ctrl+C pour arrêter)...")
i = 1
while True:
    line = CHAT_LINES[i % len(CHAT_LINES)].format(i % 60)
    with open(LOG_PATH, "a") as f:
        f.write(line + "\n")
    print(f"  -> écrit: {line}")
    i += 1
    time.sleep(2)