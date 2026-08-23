import pytest
import os 
from mcserver_manager.core.server_model import Server


def make_config(minecraft_dir, **overrides):
    config = {
        "name": "TestServer",
        "minecraft_dir": str(minecraft_dir),
        "screen_name": "test_screen",
        "java_exec": "java",
        "server_jar": "server.jar",
        "min_ram": "1G",
        "max_ram": "2G",
    }
    config.update(overrides)
    return config


class FakeCompletedProcess:
    def __init__(self, stdout=""):
        self.stdout = stdout


# ----------------------------------------------------------------
# start()
# ----------------------------------------------------------------

def test_start_lance_popen_avec_la_bonne_commande_java(tmp_path, mocker):
    mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout=""),  # utilisé par cleanup_screens
    )
    mocker.patch.object(Server, "_find_java_pids", return_value=[])
    mocker.patch.object(Server, "start_status_watcher")  # on ne teste pas le watcher ici
    popen_mock = mocker.patch("mcserver_manager.core.server_model.subprocess.Popen")

    server = Server(make_config(tmp_path))
    server.start()

    popen_mock.assert_called_once()
    commande = popen_mock.call_args.args[0]
    assert "java" in commande
    assert "-Xmx2G" in commande
    assert "-Xms1G" in commande
    assert "server.jar" in commande
    assert popen_mock.call_args.kwargs["cwd"] == str(tmp_path)

def test_start_utilise_start_sh_si_defini(tmp_path, mocker):
    mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout=""),
    )
    mocker.patch.object(Server, "_find_java_pids", return_value=[])
    mocker.patch.object(Server, "start_status_watcher")
    popen_mock = mocker.patch("mcserver_manager.core.server_model.subprocess.Popen")

    server = Server(make_config(tmp_path, start_sh="start.sh"))
    server.start()

    commande = popen_mock.call_args.args[0]
    assert "screen -dmS test_screen bash ./start.sh" == commande
    assert popen_mock.call_args.kwargs["cwd"] == str(tmp_path)

def test_start_refuse_si_deja_en_cours(tmp_path, mocker):
    mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout=""),
    )
    mocker.patch.object(Server, "_find_java_pids", return_value=[999])  # déjà un process actif
    popen_mock = mocker.patch("mcserver_manager.core.server_model.subprocess.Popen")

    server = Server(make_config(tmp_path))
    server.start()

    popen_mock.assert_not_called()


def test_start_met_le_statut_a_starting(tmp_path, mocker):
    mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout=""),
    )
    mocker.patch.object(Server, "_find_java_pids", return_value=[])
    mocker.patch.object(Server, "start_status_watcher")
    mocker.patch("mcserver_manager.core.server_model.subprocess.Popen")

    server = Server(make_config(tmp_path))
    server.start()

    assert server._status == "starting"
    assert server._just_started is not None


# ----------------------------------------------------------------
# stop()
# ----------------------------------------------------------------

def test_stop_envoie_la_commande_stop_a_la_session(tmp_path, mocker):
    mocker.patch("mcserver_manager.core.server_model.time.sleep")  # évite le vrai sleep(3)

    # Séquence des appels subprocess.run dans stop() :
    # 1) screen -ls (trouve la session)  2) stuff "stop\n"  3) screen -ls à nouveau (session encore là)  4) quit
    run_mock = mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        side_effect=[
            FakeCompletedProcess(stdout="111.test_screen\t(Detached)\n"),
            FakeCompletedProcess(stdout=""),
            FakeCompletedProcess(stdout="111.test_screen\t(Detached)\n"),
            FakeCompletedProcess(stdout=""),
        ],
    )

    server = Server(make_config(tmp_path))
    server.stop()

    stuff_calls = [c for c in run_mock.call_args_list if "stuff" in c.args[0]]
    assert len(stuff_calls) == 1
    assert "stop\n" in stuff_calls[0].args[0]


def test_stop_ne_fait_rien_si_aucune_session(tmp_path, mocker):
    mocker.patch("mcserver_manager.core.server_model.time.sleep")
    run_mock = mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout=""),  # aucune session trouvée
    )

    server = Server(make_config(tmp_path))
    server.stop()

    # Un seul appel : le "screen -ls" initial, rien d'autre
    assert run_mock.call_count == 1


# ----------------------------------------------------------------
# cleanup_screens()
# ----------------------------------------------------------------

def test_cleanup_screens_ferme_les_sessions_du_serveur(tmp_path, mocker):
    run_mock = mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout="111.test_screen\t(Detached)\n"),
    )

    server = Server(make_config(tmp_path))
    server.cleanup_screens()

    quit_calls = [c for c in run_mock.call_args_list if "quit" in c.args[0]]
    assert len(quit_calls) == 1


# ----------------------------------------------------------------
# get_cpu_ram()
# ----------------------------------------------------------------

class FakePsutilProcess:
    def __init__(self, cpu, ram_bytes, pid=123):
        self.pid = pid
        self._cpu = cpu
        self._ram_bytes = ram_bytes

    def cpu_percent(self, interval=None):
        return self._cpu

    def memory_info(self):
        class MemInfo:
            rss = self._ram_bytes
        return MemInfo()


def test_get_cpu_ram_retourne_les_valeurs_du_process(tmp_path, mocker):
    mocker.patch.object(Server, "_find_java_pids", return_value=[123])
    mocker.patch(
        "mcserver_manager.core.server_model.psutil.Process",
        return_value=FakePsutilProcess(cpu=42.0, ram_bytes=256 * 1024 * 1024),
    )

    server = Server(make_config(tmp_path))
    # Premier appel : amorce la mesure psutil, retourne toujours (0, 0)
    ram1, cpu1 = server.get_cpu_ram()
    assert (ram1, cpu1) == (0, 0)

    # Deuxième appel : la vraie mesure est disponible
    ram2, cpu2 = server.get_cpu_ram()
    assert cpu2 == 42.0
    assert ram2 == pytest.approx(256.0)


def test_get_cpu_ram_retourne_zero_si_aucun_process(tmp_path, mocker):
    mocker.patch.object(Server, "_find_java_pids", return_value=[])

    server = Server(make_config(tmp_path))
    ram, cpu = server.get_cpu_ram()
    assert (ram, cpu) == (0, 0)


# ----------------------------------------------------------------
# restart()
# ----------------------------------------------------------------

def test_restart_attend_l_arret_puis_relance(tmp_path, mocker):
    """restart() ne fait plus que déclencher l'arrêt ; le redémarrage est
    désormais piloté par la GUI (voir tests GUI le cas échéant)."""
    server = Server(make_config(tmp_path))
    stop_mock = mocker.patch.object(server, "stop")
    start_mock = mocker.patch.object(server, "start")

    server.restart()

    stop_mock.assert_called_once()
    start_mock.assert_not_called()

# ----------------------------------------------------------------
# send_command()
# ----------------------------------------------------------------

def test_send_command_envoie_via_screen_stuff(tmp_path, mocker):
    run_mock = mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        side_effect=[
            FakeCompletedProcess(stdout="111.test_screen\t(Detached)\n"),  # screen -ls
            FakeCompletedProcess(stdout=""),                                # stuff
        ],
    )

    server = Server(make_config(tmp_path))
    server.send_command("say hello")

    stuff_calls = [c for c in run_mock.call_args_list if "stuff" in c.args[0]]
    assert len(stuff_calls) == 1
    assert "say hello\n" in stuff_calls[0].args[0]


def test_send_command_ne_fait_rien_si_serveur_non_actif(tmp_path, mocker):
    run_mock = mocker.patch(
        "mcserver_manager.core.server_model.subprocess.run",
        return_value=FakeCompletedProcess(stdout=""),  # aucune session trouvée
    )

    server = Server(make_config(tmp_path))
    server.send_command("say hello")

    # Un seul appel : le "screen -ls" initial, rien d'autre
    assert run_mock.call_count == 1


# ----------------------------------------------------------------
# backup()
# ----------------------------------------------------------------

def test_backup_sans_dossier_monde_ne_fait_rien(tmp_path, mocker):
    # minecraft_dir existe mais ne contient aucun dossier world*
    server = Server(make_config(tmp_path))
    send_command_mock = mocker.patch.object(server, "send_command")

    server.backup()

    send_command_mock.assert_not_called()


def test_backup_cree_une_archive_zip(tmp_path, mocker):
    # Prépare un faux dossier "world" avec un fichier dedans
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    (world_dir / "level.dat").write_text("fake data")

    mocker.patch.object(Server, "_find_java_pids", return_value=[])  # serveur arrêté

    server = Server(make_config(tmp_path))
    server.backup()

    backup_files = list((tmp_path / "backups").glob("*.zip"))
    assert len(backup_files) == 1
    assert f"{server.name}_save_" in backup_files[0].name


def test_backup_desactive_et_reactive_autosave_si_serveur_actif(tmp_path, mocker):
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    (world_dir / "level.dat").write_text("fake data")

    mocker.patch.object(Server, "_find_java_pids", return_value=[123])  # serveur actif
    mocker.patch("mcserver_manager.core.server_model.time.sleep")  # évite le vrai sleep(2)

    server = Server(make_config(tmp_path))
    send_command_mock = mocker.patch.object(server, "send_command")

    server.backup()

    calls = [c.args[0] for c in send_command_mock.call_args_list]
    assert calls == ["save-off", "save-all", "save-on"]


def test_backup_reactive_autosave_meme_si_erreur_pendant_la_copie(tmp_path, mocker):
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    (world_dir / "level.dat").write_text("fake data")

    mocker.patch.object(Server, "_find_java_pids", return_value=[123])
    mocker.patch("mcserver_manager.core.server_model.time.sleep")
    mocker.patch(
        "mcserver_manager.core.server_model.shutil.copytree",
        side_effect=OSError("disque plein"),
    )

    server = Server(make_config(tmp_path))
    send_command_mock = mocker.patch.object(server, "send_command")

    server.backup()  # ne doit pas lever d'exception, juste logger l'erreur

    calls = [c.args[0] for c in send_command_mock.call_args_list]
    assert calls == ["save-off", "save-all", "save-on"]  # save-on appelé malgré l'erreur

def test_backup_avec_destination_personnalisee(tmp_path, mocker):
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    (world_dir / "level.dat").write_text("fake data")

    mocker.patch.object(Server, "_find_java_pids", return_value=[])

    custom_dest = tmp_path / "mes_sauvegardes"
    server = Server(make_config(tmp_path))
    archive_path = server.backup(destination_dir=str(custom_dest))

    assert archive_path is not None
    assert archive_path.startswith(str(custom_dest))
    assert os.path.exists(archive_path)
    # Le backup_dir par défaut ne doit contenir aucun fichier
    assert not os.path.exists(server.backup_dir)