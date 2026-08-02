import pytest
from mcserver_manager.core.log_tailer import LogTailer, STATUS_READY_PATTERN


# ----------------------------------------------------------------
# Tests sur le pattern de détection "serveur prêt"
# ----------------------------------------------------------------

@pytest.mark.parametrize("ligne_log", [
    "[12:00:07] [Server thread/INFO]: Done (6.432s)! For help, type \"help\"",
    "Server took 12.3s to start",
    "Dedicated server took 8 seconds to load",
    "DEDICATED SERVER TOOK 8 SECONDS TO LOAD",  # insensible à la casse
])
def test_pattern_detecte_serveur_pret(ligne_log):
    assert STATUS_READY_PATTERN.search(ligne_log) is not None


@pytest.mark.parametrize("ligne_log", [
    "[12:00:00] [Server thread/INFO]: Starting minecraft server version 1.20.1",
    "<Steve> Done avec mes devoirs",  # contient "Done" mais pas le bon format
    "Julien joined the game",
])
def test_pattern_ne_detecte_pas_sur_lignes_normales(ligne_log):
    assert STATUS_READY_PATTERN.search(ligne_log) is None


# ----------------------------------------------------------------
# Tests sur _find_start_of_last_lines
# ----------------------------------------------------------------

def test_find_start_fichier_vide_retourne_zero(tmp_path):
    log_file = tmp_path / "latest.log"
    log_file.write_text("")

    tailer = LogTailer(str(log_file))
    assert tailer._find_start_of_last_lines(n_lines=50) == 0


def test_find_start_fichier_inexistant_retourne_zero(tmp_path):
    tailer = LogTailer(str(tmp_path / "n_existe_pas.log"))
    assert tailer._find_start_of_last_lines(n_lines=50) == 0


def test_find_start_moins_de_n_lignes_retourne_zero(tmp_path):
    log_file = tmp_path / "latest.log"
    log_file.write_text("ligne1\nligne2\nligne3\n")

    tailer = LogTailer(str(log_file))
    # Seulement 3 lignes dans le fichier, on en demande 50 -> tout lire depuis le début
    assert tailer._find_start_of_last_lines(n_lines=50) == 0


def test_find_start_plus_de_n_lignes_coupe_correctement(tmp_path):
    log_file = tmp_path / "latest.log"
    lignes = [f"ligne{i}" for i in range(100)]
    log_file.write_text("\n".join(lignes) + "\n")

    tailer = LogTailer(str(log_file))
    position = tailer._find_start_of_last_lines(n_lines=10)

    # Ce qui reste à partir de `position` doit être exactement les 10 dernières lignes
    with open(log_file, "rb") as f:
        f.seek(position)
        contenu_restant = f.read().decode()

    lignes_restantes = [l for l in contenu_restant.splitlines() if l]
    assert lignes_restantes == [f"ligne{i}" for i in range(90, 100)]


# ----------------------------------------------------------------
# Tests sur _read_available (émission des signaux)
# ----------------------------------------------------------------

def test_read_available_emet_new_lines(tmp_path):
    log_file = tmp_path / "latest.log"
    log_file.write_text("premiere ligne\ndeuxieme ligne\n")

    tailer = LogTailer(str(log_file))
    lignes_recues = []
    tailer.new_lines.connect(lambda lines: lignes_recues.append(lines))

    tailer._read_available(emit_ready_check=False)

    assert len(lignes_recues) == 1
    assert lignes_recues[0] == ["premiere ligne", "deuxieme ligne"]


def test_read_available_detecte_serveur_pret(tmp_path):
    log_file = tmp_path / "latest.log"
    log_file.write_text("Done (5.2s)! For help, type \"help\"\n")

    tailer = LogTailer(str(log_file))
    ready_events = []
    tailer.server_ready.connect(lambda: ready_events.append(True))

    tailer._read_available(emit_ready_check=True)

    assert len(ready_events) == 1


def test_read_available_ne_redetecte_pas_si_emit_ready_check_false(tmp_path):
    log_file = tmp_path / "latest.log"
    log_file.write_text("Done (5.2s)! For help, type \"help\"\n")

    tailer = LogTailer(str(log_file))
    ready_events = []
    tailer.server_ready.connect(lambda: ready_events.append(True))

    tailer._read_available(emit_ready_check=False)

    assert len(ready_events) == 0


def test_read_available_gere_fichier_tronque(tmp_path):
    """
    Simule une rotation de logs : le fichier est plus petit qu'avant
    (car recréé/vidé), la lecture doit repartir de 0 sans planter.
    """
    log_file = tmp_path / "latest.log"
    log_file.write_text("ancien contenu tres long qui va etre tronque\n")

    tailer = LogTailer(str(log_file))
    tailer._position = 10_000  # position bien au-delà de la taille réelle du fichier

    lignes_recues = []
    tailer.new_lines.connect(lambda lines: lignes_recues.append(lines))

    tailer._read_available(emit_ready_check=False)

    assert tailer._position < 10_000  # la position a bien été réinitialisée
    assert len(lignes_recues) == 1  # le contenu a bien été relu depuis le début


def test_read_available_fichier_inexistant_ne_plante_pas(tmp_path):
    tailer = LogTailer(str(tmp_path / "n_existe_pas.log"))
    # Ne doit lever aucune exception
    tailer._read_available(emit_ready_check=True)