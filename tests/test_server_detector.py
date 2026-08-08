import os
from mcserver_manager.core.server_detector import detect_server_config


def test_detecte_start_sh_en_priorite(tmp_path):
    (tmp_path / "start.sh").write_text("#!/bin/bash\n")
    (tmp_path / "server.jar").write_bytes(b"0" * 1000)

    result = detect_server_config(str(tmp_path))

    assert result["start_sh"] == "start.sh"
    assert "server_jar" not in result


def test_detecte_run_sh_si_pas_de_start_sh(tmp_path):
    (tmp_path / "run.sh").write_text("#!/bin/bash\n")

    result = detect_server_config(str(tmp_path))

    assert result["start_sh"] == "run.sh"


def test_detecte_le_plus_gros_jar(tmp_path):
    (tmp_path / "small_lib.jar").write_bytes(b"0" * 100)
    (tmp_path / "server.jar").write_bytes(b"0" * 100_000)

    result = detect_server_config(str(tmp_path))

    assert result["server_jar"] == "server.jar"
    assert "start_sh" not in result


def test_exclut_les_jars_installer(tmp_path):
    (tmp_path / "forge-installer.jar").write_bytes(b"0" * 500_000)  # plus gros mais exclu
    (tmp_path / "server.jar").write_bytes(b"0" * 100_000)

    result = detect_server_config(str(tmp_path))

    assert result["server_jar"] == "server.jar"


def test_aucun_jar_ni_script_trouve_ne_leve_pas_exception(tmp_path):
    result = detect_server_config(str(tmp_path))

    assert "start_sh" not in result
    assert "server_jar" not in result
    assert "name" in result
    assert "screen_name" in result


def test_name_utilise_le_nom_du_dossier(tmp_path):
    server_dir = tmp_path / "MonServeurDawnCraft"
    server_dir.mkdir()

    result = detect_server_config(str(server_dir))

    assert result["name"] == "MonServeurDawnCraft"


def test_screen_name_est_slugifie(tmp_path):
    server_dir = tmp_path / "Mon Serveur DawnCraft!"
    server_dir.mkdir()

    result = detect_server_config(str(server_dir))

    assert result["screen_name"] == "mon_serveur_dawncraft"