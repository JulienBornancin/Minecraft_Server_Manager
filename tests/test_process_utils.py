import pytest
from mcserver_manager.core import process_utils


class FakeCompletedProcess:
    def __init__(self, stdout="", stderr=""):
        self.stdout = stdout
        self.stderr = stderr


class FakeProcess:
    def __init__(self, pid, name, cmdline=None):
        self.pid = pid
        self.info = {"pid": pid, "name": name, "cmdline": cmdline or []}


# ----------------------------------------------------------------
# screen_session_exists
# ----------------------------------------------------------------

def test_screen_session_exists_trouve_la_session(mocker):
    mocker.patch(
        "mcserver_manager.core.process_utils.subprocess.run",
        return_value=FakeCompletedProcess(stdout="123.mon_serveur\t(Detached)\n"),
    )
    assert process_utils.screen_session_exists("mon_serveur") is True


def test_screen_session_exists_ne_trouve_rien(mocker):
    mocker.patch(
        "mcserver_manager.core.process_utils.subprocess.run",
        return_value=FakeCompletedProcess(stdout="123.autre_session\t(Detached)\n"),
    )
    assert process_utils.screen_session_exists("mon_serveur") is False


def test_screen_session_exists_gere_exception(mocker):
    mocker.patch(
        "mcserver_manager.core.process_utils.subprocess.run",
        side_effect=OSError("screen non installé"),
    )
    assert process_utils.screen_session_exists("mon_serveur") is False


# ----------------------------------------------------------------
# find_java_pids
# ----------------------------------------------------------------

def test_find_java_pids_filtre_par_dossier(mocker):
    fake_procs = [
        FakeProcess(pid=1, name="java", cmdline=["java", "-jar", "/srv/minecraft/server.jar"]),
        FakeProcess(pid=2, name="java", cmdline=["java", "-jar", "/autre/dossier/server.jar"]),
        FakeProcess(pid=3, name="bash", cmdline=["bash"]),
    ]
    mocker.patch(
        "mcserver_manager.core.process_utils.psutil.process_iter",
        return_value=fake_procs,
    )
    assert process_utils.find_java_pids("/srv/minecraft") == [1]


def test_find_java_pids_aucun_match(mocker):
    mocker.patch(
        "mcserver_manager.core.process_utils.psutil.process_iter",
        return_value=[],
    )
    assert process_utils.find_java_pids("/srv/minecraft") == []


# ----------------------------------------------------------------
# get_proc_info
# ----------------------------------------------------------------

class FakePsutilProcess:
    def __init__(self, cpu, ram_bytes):
        self._cpu = cpu
        self._ram_bytes = ram_bytes

    def oneshot(self):
        return self  # utilisé comme context manager

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cpu_percent(self, interval=None):
        return self._cpu

    def memory_info(self):
        class MemInfo:
            rss = self._ram_bytes
        return MemInfo()


def test_get_proc_info_retourne_cpu_et_ram(mocker):
    fake_proc = FakePsutilProcess(cpu=25.5, ram_bytes=512 * 1024 * 1024)  # 512 Mo
    mocker.patch(
        "mcserver_manager.core.process_utils.psutil.Process",
        return_value=fake_proc,
    )

    result = process_utils.get_proc_info(1234)

    assert result["cpu"] == 25.5
    assert result["ram"] == pytest.approx(512.0)


def test_get_proc_info_process_inexistant_retourne_none(mocker):
    import psutil
    mocker.patch(
        "mcserver_manager.core.process_utils.psutil.Process",
        side_effect=psutil.NoSuchProcess(1234),
    )
    assert process_utils.get_proc_info(1234) is None


# ----------------------------------------------------------------
# cleanup_screens
# ----------------------------------------------------------------

def test_cleanup_screens_ferme_les_sessions_matchant_le_prefix(mocker):
    run_mock = mocker.patch(
        "mcserver_manager.core.process_utils.subprocess.run",
        return_value=FakeCompletedProcess(
            stdout="111.dawncraft_1\t(Detached)\n222.autre_serveur\t(Detached)\n333.dawncraft_2\t(Detached)\n"
        ),
    )

    process_utils.cleanup_screens("dawncraft")

    # 1 appel pour "screen -ls" + 2 appels "screen -S ... -X quit" (dawncraft_1 et dawncraft_2)
    quit_calls = [c for c in run_mock.call_args_list if "-X" in c.args[0] and "quit" in c.args[0]]
    assert len(quit_calls) == 2


def test_cleanup_screens_aucune_session_ne_fait_aucun_quit(mocker):
    run_mock = mocker.patch(
        "mcserver_manager.core.process_utils.subprocess.run",
        return_value=FakeCompletedProcess(stdout="111.autre_serveur\t(Detached)\n"),
    )

    process_utils.cleanup_screens("dawncraft")

    quit_calls = [c for c in run_mock.call_args_list if "-X" in c.args[0]]
    assert len(quit_calls) == 0


# ----------------------------------------------------------------
# run_command
# ----------------------------------------------------------------

def test_run_command_execute_et_retourne_le_resultat(mocker):
    mocker.patch(
        "mcserver_manager.core.process_utils.subprocess.run",
        return_value=FakeCompletedProcess(stdout="ok", stderr=""),
    )
    result = process_utils.run_command("echo test")
    assert result.stdout == "ok"


def test_run_command_gere_erreur_avec_check_true(mocker):
    import subprocess as real_subprocess
    error = real_subprocess.CalledProcessError(returncode=1, cmd="fail_cmd", stderr="erreur")
    mocker.patch(
        "mcserver_manager.core.process_utils.subprocess.run",
        side_effect=error,
    )
    result = process_utils.run_command("fail_cmd", check=True)
    # run_command() ne doit jamais laisser fuiter l'exception : elle est
    # convertie en un vrai CompletedProcess, cohérent avec le cas de succès.
    assert isinstance(result, real_subprocess.CompletedProcess)
    assert result.returncode == 1
    assert result.stderr == "erreur"

def test_open_folder_lance_xdg_open(tmp_path, mocker):
    popen_mock = mocker.patch("mcserver_manager.core.process_utils.subprocess.Popen")

    result = process_utils.open_folder_in_file_manager(str(tmp_path))

    assert result is True
    popen_mock.assert_called_once_with(["xdg-open", str(tmp_path)])


def test_open_folder_dossier_inexistant_retourne_false(mocker):
    popen_mock = mocker.patch("mcserver_manager.core.process_utils.subprocess.Popen")

    result = process_utils.open_folder_in_file_manager("/chemin/qui/n_existe/pas")

    assert result is False
    popen_mock.assert_not_called()


def test_open_folder_xdg_open_absent_retourne_false(tmp_path, mocker):
    mocker.patch(
        "mcserver_manager.core.process_utils.subprocess.Popen",
        side_effect=FileNotFoundError("xdg-open non trouvé"),
    )

    result = process_utils.open_folder_in_file_manager(str(tmp_path))

    assert result is False