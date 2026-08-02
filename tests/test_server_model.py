import os
import pytest
from mcserver_manager.core.server_model import Server


def make_config(minecraft_dir):
    """Config minimale valide pour instancier un Server dans les tests."""
    return {
        "name": "TestServer",
        "minecraft_dir": str(minecraft_dir),
        "screen_name": "test_screen",
        "java_exec": "java",
        "server_jar": "server.jar",
        "min_ram": "1G",
        "max_ram": "2G",
    }


# ----------------------------------------------------------------
# _get_log_path
# ----------------------------------------------------------------

def test_get_log_path_prefere_latest_log(tmp_path):
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    (logs_dir / "latest.log").write_text("contenu")
    (logs_dir / "server.log").write_text("contenu")

    server = Server(make_config(tmp_path))
    assert server._get_log_path() == str(logs_dir / "latest.log")


def test_get_log_path_fallback_sur_server_log(tmp_path):
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    (logs_dir / "server.log").write_text("contenu")
    # pas de latest.log ici

    server = Server(make_config(tmp_path))
    assert server._get_log_path() == str(logs_dir / "server.log")


def test_get_log_path_fallback_si_aucun_fichier(tmp_path):
    # dossier logs/ n'existe même pas
    server = Server(make_config(tmp_path))
    expected = str(tmp_path / "logs" / "latest.log")
    assert server._get_log_path() == expected


# ----------------------------------------------------------------
# _find_java_pids (psutil mocké)
# ----------------------------------------------------------------

class FakeProcess:
    """Simule un psutil.Process pour process_iter(), sans vrai processus système."""
    def __init__(self, pid, name, cmdline=None, cwd=None):
        self.pid = pid
        self.info = {"pid": pid, "name": name, "cmdline": cmdline or [], "cwd": cwd}


def test_find_java_pids_detecte_par_cwd(tmp_path, mocker):
    server_dir = str(tmp_path)
    fake_procs = [
        FakeProcess(pid=111, name="java", cwd=server_dir),
        FakeProcess(pid=222, name="bash", cwd=server_dir),  # pas java -> ignoré
        FakeProcess(pid=333, name="java", cwd="/autre/dossier"),  # java mais mauvais dossier
    ]
    mocker.patch(
        "mcserver_manager.core.server_model.psutil.process_iter",
        return_value=fake_procs,
    )

    server = Server(make_config(tmp_path))
    assert server._find_java_pids() == [111]


def test_find_java_pids_detecte_par_cmdline_si_pas_de_cwd(tmp_path, mocker):
    server_dir = str(tmp_path)
    fake_procs = [
        FakeProcess(pid=444, name="java", cwd=None, cmdline=["java", "-jar", f"{server_dir}/server.jar"]),
    ]
    mocker.patch(
        "mcserver_manager.core.server_model.psutil.process_iter",
        return_value=fake_procs,
    )

    server = Server(make_config(tmp_path))
    assert server._find_java_pids() == [444]


def test_find_java_pids_aucun_process_retourne_liste_vide(tmp_path, mocker):
    mocker.patch(
        "mcserver_manager.core.server_model.psutil.process_iter",
        return_value=[],
    )

    server = Server(make_config(tmp_path))
    assert server._find_java_pids() == []


# ----------------------------------------------------------------
# _screen_active (subprocess mocké)
# ----------------------------------------------------------------

class FakeCompletedProcess:
    """Simule le retour de subprocess.run()."""
    def __init__(self, stdout):
        self.stdout = stdout


def test_screen_active_detecte_session_existante(tmp_path, mocker):
    mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout="12345.test_screen\t(Detached)\n"),
    )

    server = Server(make_config(tmp_path))
    assert server._screen_active() is True


def test_screen_active_aucune_session(tmp_path, mocker):
    mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout="12345.autre_serveur\t(Detached)\n"),
    )

    server = Server(make_config(tmp_path))
    assert server._screen_active() is False


# ----------------------------------------------------------------
# get_status (combinaison process + contenu du log)
# ----------------------------------------------------------------

def test_get_status_stopped_si_aucun_process(tmp_path, mocker):
    mocker.patch("mcserver_manager.core.server_model.psutil.process_iter", return_value=[])
    mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout=""),
    )

    server = Server(make_config(tmp_path))
    assert server.get_status() == "stopped"


def test_get_status_starting_si_process_mais_pas_encore_done(tmp_path, mocker):
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    (logs_dir / "latest.log").write_text("[INFO]: Loading properties\n")

    mocker.patch(
        "mcserver_manager.core.server_model.psutil.process_iter",
        return_value=[FakeProcess(pid=1, name="java", cwd=str(tmp_path))],
    )
    mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout=""),
    )

    server = Server(make_config(tmp_path))
    assert server.get_status() == "starting"


def test_get_status_running_si_process_et_done_dans_le_log(tmp_path, mocker):
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir()
    (logs_dir / "latest.log").write_text("Done (5.2s)! For help, type \"help\"\n")

    mocker.patch(
        "mcserver_manager.core.server_model.psutil.process_iter",
        return_value=[FakeProcess(pid=1, name="java", cwd=str(tmp_path))],
    )
    mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout=""),
    )

    server = Server(make_config(tmp_path))
    assert server.get_status() == "running"