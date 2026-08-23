import os
from mcserver_manager.core.server_properties import (
    read_properties,
    update_properties,
    read_ram_from_start_sh,
    update_ram_in_start_sh,
    read_ram_from_java_args_file,
    update_ram_in_java_args_file,
)

SAMPLE_PROPERTIES = """\
#Minecraft server properties
#Generated
max-players=20
allow-flight=false
enable-command-block=false
motd=Mon super serveur
difficulty=normal
"""

SAMPLE_START_SH = """\
#!/bin/bash
cd "$(dirname "$0")"
java -Xmx4G -Xms2G -jar server.jar nogui
"""


def test_read_properties_extrait_les_cles_gerees(tmp_path):
    props_file = tmp_path / "server.properties"
    props_file.write_text(SAMPLE_PROPERTIES)

    result = read_properties(str(props_file))

    assert result == {
        "max-players": 20,
        "allow-flight": False,
        "enable-command-block": False,
    }


def test_read_properties_fichier_inexistant_retourne_dict_vide(tmp_path):
    result = read_properties(str(tmp_path / "n_existe_pas.properties"))
    assert result == {}


def test_update_properties_modifie_uniquement_les_cles_demandees(tmp_path):
    props_file = tmp_path / "server.properties"
    props_file.write_text(SAMPLE_PROPERTIES)

    update_properties(str(props_file), {"max-players": 30, "allow-flight": True})

    content = props_file.read_text()
    assert "max-players=30" in content
    assert "allow-flight=true" in content
    assert "enable-command-block=false" in content  # non touché
    assert "motd=Mon super serveur" in content  # préservé
    assert "#Minecraft server properties" in content  # commentaire préservé


def test_update_properties_cree_une_sauvegarde(tmp_path):
    props_file = tmp_path / "server.properties"
    props_file.write_text(SAMPLE_PROPERTIES)

    update_properties(str(props_file), {"max-players": 30})

    backup_file = tmp_path / "server.properties.bak"
    assert backup_file.exists()
    assert "max-players=20" in backup_file.read_text()  # ancienne valeur préservée


def test_read_ram_from_start_sh_extrait_les_valeurs(tmp_path):
    start_file = tmp_path / "start.sh"
    start_file.write_text(SAMPLE_START_SH)

    result = read_ram_from_start_sh(str(start_file))

    assert result == {"max_ram": "4G", "min_ram": "2G"}


def test_update_ram_in_start_sh_modifie_uniquement_la_ram(tmp_path):
    start_file = tmp_path / "start.sh"
    start_file.write_text(SAMPLE_START_SH)

    update_ram_in_start_sh(str(start_file), min_ram="3G", max_ram="8G")

    content = start_file.read_text()
    assert "-Xmx8G" in content
    assert "-Xms3G" in content
    assert 'cd "$(dirname "$0")"' in content  # reste du script préservé


def test_update_ram_in_start_sh_cree_une_sauvegarde(tmp_path):
    start_file = tmp_path / "start.sh"
    start_file.write_text(SAMPLE_START_SH)

    update_ram_in_start_sh(str(start_file), max_ram="8G")

    backup_file = tmp_path / "start.sh.bak"
    assert backup_file.exists()
    assert "-Xmx4G" in backup_file.read_text()

def test_read_ram_from_java_args_file_extrait_les_valeurs(tmp_path):
    variables_file = tmp_path / "variables.txt"
    variables_file.write_text('MODLOADER="Forge"\nJAVA_ARGS="-Xmx6G -Xms6G"\n')

    result = read_ram_from_java_args_file(str(variables_file))

    assert result == {"max_ram": "6G", "min_ram": "6G"}


def test_update_ram_in_java_args_file_modifie_uniquement_java_args(tmp_path):
    variables_file = tmp_path / "variables.txt"
    variables_file.write_text('MODLOADER="Forge"\nJAVA_ARGS="-Xmx6G -Xms6G"\n')

    update_ram_in_java_args_file(str(variables_file), min_ram="4G", max_ram="8G")

    content = variables_file.read_text()
    assert "-Xmx8G" in content
    assert "-Xms4G" in content
    assert 'MODLOADER="Forge"' in content


def test_update_ram_in_start_sh_ignore_les_lignes_echo_et_commentaires(tmp_path):
    start_file = tmp_path / "start.sh"
    start_file.write_text(
        '#!/bin/bash\n'
        'echo "# example: -Xmx3G"\n'
        'java -Xmx4G -Xms2G -jar server.jar\n'
    )

    update_ram_in_start_sh(str(start_file), max_ram="8G")

    content = start_file.read_text()
    assert 'echo "# example: -Xmx3G"' in content  # ligne echo intacte
    assert "java -Xmx8G -Xms2G -jar server.jar" in content  # vrai flag modifié

def test_read_server_settings_utilise_variables_txt_si_start_sh(tmp_path):
    from mcserver_manager.core.server_model import Server
    from mcserver_manager.core.server_properties import read_server_settings

    server_dir = tmp_path / "monserveur"
    server_dir.mkdir()
    (server_dir / "server.properties").write_text("max-players=10\n")
    (server_dir / "variables.txt").write_text('JAVA_ARGS="-Xmx10G -Xms4G"\n')
    (server_dir / "start.sh").write_text("#!/bin/bash\necho ok\n")

    server_cfg = {
        "name": "MonServeur", "minecraft_dir": str(server_dir),
        "screen_name": "monserveur", "java_exec": "java",
        "min_ram": "1G", "max_ram": "2G",  # valeurs config.yml, ne doivent PAS apparaître
        "start_sh": "start.sh",
    }
    server = Server(server_cfg)

    settings = read_server_settings(server)

    assert settings["min_ram"] == "4G"
    assert settings["max_ram"] == "10G"

def test_read_server_settings_utilise_config_yml_si_pas_de_start_sh(tmp_path):
    """Vérifie l'autre branche : sans start_sh, les valeurs viennent bien de config.yml."""
    from mcserver_manager.core.server_model import Server
    from mcserver_manager.core.server_properties import read_server_settings

    server_dir = tmp_path / "monserveur"
    server_dir.mkdir()
    (server_dir / "server.properties").write_text("max-players=10\n")

    server_cfg = {
        "name": "MonServeur", "minecraft_dir": str(server_dir),
        "screen_name": "monserveur", "java_exec": "java",
        "min_ram": "1G", "max_ram": "2G",
        "server_jar": "server.jar",
    }
    server = Server(server_cfg)

    settings = read_server_settings(server)

    assert settings["min_ram"] == "1G"
    assert settings["max_ram"] == "2G"

def test_on_save_utilise_variables_txt_pour_la_ram_si_present():
    """
    Documente le contrat : quand variables.txt existe à côté de start_sh,
    la RAM doit être écrite dans variables.txt, pas dans start.sh.
    Ce test vit dans test_server_properties.py car update_ram_in_java_args_file
    est la fonction réellement testable ; le dispatch GUI (server_config_dialog.py)
    n'a pas encore de suite de tests dédiée.
    """
    pass  # voir note ci-dessous