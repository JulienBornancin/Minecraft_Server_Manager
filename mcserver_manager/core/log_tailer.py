# mcserver_manager/core/log_tailer.py
"""
Composant unique de lecture continue d'un fichier log (façon tail -f).
Conçu pour tourner sur un QThread dédié via moveToThread().
"""

import os
import re
import time
import logging
from PySide6.QtCore import QObject, Signal, Slot

logger = logging.getLogger(__name__)

STATUS_READY_PATTERN = re.compile(
    r"(Done \(|Server took .* to start|Dedicated server took .* seconds to load)",
    re.IGNORECASE
)


class LogTailer(QObject):
    """
    Surveille un fichier log en continu et émet :
    - new_lines(list[str])  : chaque nouveau paquet de lignes lues
    - server_ready()        : dès que le message de démarrage terminé est détecté
    - error(str)            : en cas d'erreur de lecture

    Cette classe ne doit PAS être instanciée directement dans le thread GUI
    puis utilisée telle quelle : elle doit être déplacée via moveToThread().
    """

    new_lines = Signal(list)
    server_ready = Signal()
    error = Signal(str)

    def __init__(self, log_path: str, poll_interval: float = 0.3):
        super().__init__()
        self._log_path = log_path
        self._poll_interval = poll_interval
        self._running = False
        self._position = 0
        self._ready_signaled = False

    @Slot()
    def start(self):
        """
        Point d'entrée de la boucle. Doit être appelé APRES moveToThread(),
        typiquement connecté au signal `started` du QThread.
        """
        self._running = True
        self._position = self._find_start_of_last_lines(n_lines=50)
        self._read_available(emit_ready_check=True)

        while self._running:
            time.sleep(self._poll_interval)
            if not self._running:
                break
            self._read_available(emit_ready_check=not self._ready_signaled)

    @Slot()
    def stop(self):
        """Signale l'arrêt de la boucle. Thread-safe : simple flag booléen."""
        self._running = False

    # ------------------------------------------------------------------
    # Logique interne
    # ------------------------------------------------------------------

    def _read_available(self, emit_ready_check: bool):
        if not os.path.exists(self._log_path):
            return
        try:
            current_size = os.path.getsize(self._log_path)
            if current_size < self._position:
                # Fichier tronqué ou tourné (rotation de logs) : repartir du début
                self._position = 0

            with open(self._log_path, 'rb') as f:
                f.seek(self._position)
                data = f.read()
                self._position = f.tell()

            if not data:
                return

            text = data.decode(errors='ignore')
            lines = [line.rstrip() for line in text.splitlines() if line.strip()]
            if not lines:
                return

            self.new_lines.emit(lines)

            if emit_ready_check and STATUS_READY_PATTERN.search(text):
                self._ready_signaled = True
                self.server_ready.emit()

        except Exception as e:
            logger.error(f"Erreur lecture log {self._log_path}: {e}")
            self.error.emit(str(e))

    def _find_start_of_last_lines(self, n_lines: int, read_bytes: int = 64 * 1024) -> int:
        """Calcule la position de départ pour ne lire que les n dernières lignes."""
        try:
            if not os.path.exists(self._log_path):
                return 0
            size = os.path.getsize(self._log_path)
            if size == 0:
                return 0
            with open(self._log_path, 'rb') as f:
                if size <= read_bytes:
                    f.seek(0)
                else:
                    f.seek(-read_bytes, os.SEEK_END)
                data = f.read()
            lines = data.splitlines(keepends=True)
            if len(lines) <= n_lines:
                return 0
            tail = b''.join(lines[-n_lines:])
            return size - len(tail)
        except Exception:
            return 0