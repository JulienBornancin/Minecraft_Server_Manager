import yaml
import pytest
from mcserver_manager.core.config import load_config, ConfigError, add_server_to_config, move_server_folder, remove_server_from_config, delete_server_folder

VALID_SERVER = {
    "name": "TestServer",
    "minecraft_dir": "/tmp/fake",
    "screen_name": "test_screen",
    "java_exec": "java",
    "server_jar": "server.jar",
    "max_ram": "2G",
    "min_ram": "1G",
    "backup_dir": "/tmp/fake/backups",
    "start_sh": None,
}


def write_yaml(tmp_path, content: str):
    """Crée un config.yml temporaire avec le contenu donné, retourne son chemin."""
    config_file = tmp_path / "config.yml"
    config_file.write_text(content, encoding="utf-8")
    return str(config_file)


def test_fichier_inexistant_leve_configerror():
    with pytest.raises(ConfigError, match="introuvable"):
        load_config("/chemin/qui/n_existe/pas.yml")


def test_yaml_invalide_leve_configerror(tmp_path):
    path = write_yaml(tmp_path, "servers: [\n  - name: incomplet")  # YAML cassé volontairement
    with pytest.raises(ConfigError, match="syntaxe"):
        load_config(path)


def test_cle_servers_absente_leve_configerror(tmp_path):
    path = write_yaml(tmp_path, "autre_cle: 123")
    with pytest.raises(ConfigError, match="servers"):
        load_config(path)


def test_servers_vide_leve_configerror(tmp_path):
    path = write_yaml(tmp_path, "servers: []")
    with pytest.raises(ConfigError, match="liste non vide"):
        load_config(path)


def test_servers_n_est_pas_une_liste_leve_configerror(tmp_path):
    path = write_yaml(tmp_path, "servers: \"pas une liste\"")
    with pytest.raises(ConfigError, match="liste non vide"):
        load_config(path)


@pytest.mark.parametrize("cle_manquante", [
    "name", "minecraft_dir", "screen_name", "java_exec", "server_jar",
])
def test_cle_obligatoire_manquante_leve_configerror(tmp_path, cle_manquante):
    """Vérifie que CHAQUE clé obligatoire est bien contrôlée, une par une."""
    server_incomplet = {k: v for k, v in VALID_SERVER.items() if k != cle_manquante}
    import yaml
    content = yaml.dump({"servers": [server_incomplet]})
    path = write_yaml(tmp_path, content)
    with pytest.raises(ConfigError, match=cle_manquante):
        load_config(path)

@pytest.mark.parametrize("cle_optionnelle", [
    "max_ram", "min_ram", "backup_dir", "start_sh",
])
def test_cle_optionnelle_manquante_ne_leve_pas_configerror(tmp_path, cle_optionnelle):
    """Ces clés ont un défaut sensé dans Server.__init__, elles ne doivent
    pas être exigées par la validation de config.py."""
    server_incomplet = {k: v for k, v in VALID_SERVER.items() if k != cle_optionnelle}
    import yaml
    content = yaml.dump({"servers": [server_incomplet]})
    path = write_yaml(tmp_path, content)
    result = load_config(path)  # ne doit pas lever d'exception
    assert result["servers"][0]["name"] == "TestServer"
    
def test_config_valide_est_chargee_correctement(tmp_path):
    import yaml
    content = yaml.dump({"servers": [VALID_SERVER]})
    path = write_yaml(tmp_path, content)

    result = load_config(path)

    assert "servers" in result
    assert len(result["servers"]) == 1
    assert result["servers"][0]["name"] == "TestServer"

# ----------------------------------------------------------------
# add_server_to_config()
# ----------------------------------------------------------------

def test_add_server_ajoute_une_entree(tmp_path):
    content = yaml.dump({"servers": [VALID_SERVER]})
    path = write_yaml(tmp_path, content)

    nouveau_serveur = {**VALID_SERVER, "name": "Serveur2", "screen_name": "screen2"}
    add_server_to_config(nouveau_serveur, path)

    result = load_config(path)
    assert len(result["servers"]) == 2
    assert result["servers"][1]["name"] == "Serveur2"


def test_add_server_refuse_nom_deja_utilise(tmp_path):
    content = yaml.dump({"servers": [VALID_SERVER]})
    path = write_yaml(tmp_path, content)

    doublon = {**VALID_SERVER, "screen_name": "autre_screen"}  # même "name"
    with pytest.raises(ConfigError, match="existe déjà"):
        add_server_to_config(doublon, path)


def test_add_server_refuse_screen_name_deja_utilise(tmp_path):
    content = yaml.dump({"servers": [VALID_SERVER]})
    path = write_yaml(tmp_path, content)

    doublon = {**VALID_SERVER, "name": "AutreNom"}  # même "screen_name"
    with pytest.raises(ConfigError, match="screen"):
        add_server_to_config(doublon, path)


def test_add_server_refuse_cle_obligatoire_manquante(tmp_path):
    content = yaml.dump({"servers": [VALID_SERVER]})
    path = write_yaml(tmp_path, content)

    incomplet = {"name": "Incomplet"}  # il manque minecraft_dir, screen_name, etc.
    with pytest.raises(ConfigError, match="minecraft_dir"):
        add_server_to_config(incomplet, path)


def test_add_server_preserve_les_serveurs_existants(tmp_path):
    server1 = {**VALID_SERVER, "name": "Premier", "screen_name": "screen1"}
    content = yaml.dump({"servers": [server1]})
    path = write_yaml(tmp_path, content)

    server2 = {**VALID_SERVER, "name": "Deuxieme", "screen_name": "screen2"}
    add_server_to_config(server2, path)

    result = load_config(path)
    noms = {s["name"] for s in result["servers"]}
    assert noms == {"Premier", "Deuxieme"}

def test_add_server_refuse_si_ni_server_jar_ni_start_sh(tmp_path):
    content = yaml.dump({"servers": [VALID_SERVER]})
    path = write_yaml(tmp_path, content)

    sans_lancement = {k: v for k, v in VALID_SERVER.items() if k not in ("server_jar", "start_sh")}
    sans_lancement["name"] = "SansLancement"
    sans_lancement["screen_name"] = "sans_lancement_screen"

    with pytest.raises(ConfigError, match="server_jar.*start_sh|start_sh.*server_jar"):
        add_server_to_config(sans_lancement, path)


def test_add_server_accepte_start_sh_sans_server_jar(tmp_path):
    content = yaml.dump({"servers": [VALID_SERVER]})
    path = write_yaml(tmp_path, content)

    avec_start_sh = {k: v for k, v in VALID_SERVER.items() if k != "server_jar"}
    avec_start_sh["name"] = "AvecStartSh"
    avec_start_sh["screen_name"] = "avec_start_sh_screen"
    avec_start_sh["start_sh"] = "start.sh"

    add_server_to_config(avec_start_sh, path)

    result = load_config(path)
    noms = {s["name"] for s in result["servers"]}
    assert "AvecStartSh" in noms

def test_move_server_folder_deplace_et_met_a_jour_config(tmp_path):
    source_parent = tmp_path / "source"
    source_parent.mkdir()
    server_dir = source_parent / "MonServeur"
    server_dir.mkdir()
    (server_dir / "server.jar").write_text("fake jar")

    dest_parent = tmp_path / "destination"
    dest_parent.mkdir()

    server_entry = {**VALID_SERVER, "name": "MonServeur", "minecraft_dir": str(server_dir)}
    content = yaml.dump({"servers": [server_entry]})
    config_path = write_yaml(tmp_path, content)

    new_path = move_server_folder("MonServeur", str(dest_parent), config_path)

    assert new_path == str(dest_parent / "MonServeur")
    assert (dest_parent / "MonServeur" / "server.jar").exists()
    assert not server_dir.exists()

    result = load_config(config_path)
    assert result["servers"][0]["minecraft_dir"] == str(dest_parent / "MonServeur")


def test_move_server_folder_refuse_si_serveur_inconnu(tmp_path):
    content = yaml.dump({"servers": [VALID_SERVER]})
    config_path = write_yaml(tmp_path, content)

    with pytest.raises(ConfigError, match="Aucun serveur"):
        move_server_folder("ServeurInexistant", str(tmp_path), config_path)


def test_move_server_folder_refuse_si_destination_existe_deja(tmp_path):
    source_parent = tmp_path / "source"
    source_parent.mkdir()
    server_dir = source_parent / "MonServeur"
    server_dir.mkdir()

    dest_parent = tmp_path / "destination"
    dest_parent.mkdir()
    (dest_parent / "MonServeur").mkdir()  # existe déjà !

    server_entry = {**VALID_SERVER, "name": "MonServeur", "minecraft_dir": str(server_dir)}
    content = yaml.dump({"servers": [server_entry]})
    config_path = write_yaml(tmp_path, content)

    with pytest.raises(ConfigError, match="existe déjà"):
        move_server_folder("MonServeur", str(dest_parent), config_path)


def test_move_server_folder_refuse_si_dossier_source_introuvable(tmp_path):
    dest_parent = tmp_path / "destination"
    dest_parent.mkdir()

    server_entry = {**VALID_SERVER, "name": "MonServeur", "minecraft_dir": str(tmp_path / "n_existe_pas")}
    content = yaml.dump({"servers": [server_entry]})
    config_path = write_yaml(tmp_path, content)

    with pytest.raises(ConfigError, match="introuvable"):
        move_server_folder("MonServeur", str(dest_parent), config_path)

def test_remove_server_from_config_retire_l_entree(tmp_path):
    server1 = {**VALID_SERVER, "name": "Premier", "screen_name": "screen1"}
    server2 = {**VALID_SERVER, "name": "Deuxieme", "screen_name": "screen2"}
    content = yaml.dump({"servers": [server1, server2]})
    config_path = write_yaml(tmp_path, content)

    remove_server_from_config("Premier", config_path)

    result = load_config(config_path)
    noms = {s["name"] for s in result["servers"]}
    assert noms == {"Deuxieme"}


def test_remove_server_from_config_refuse_si_serveur_inconnu(tmp_path):
    content = yaml.dump({"servers": [VALID_SERVER]})
    config_path = write_yaml(tmp_path, content)

    with pytest.raises(ConfigError, match="Aucun serveur"):
        remove_server_from_config("ServeurInexistant", config_path)


def test_remove_server_from_config_ne_touche_pas_aux_autres_serveurs(tmp_path):
    server1 = {**VALID_SERVER, "name": "Premier", "screen_name": "screen1"}
    server2 = {**VALID_SERVER, "name": "Deuxieme", "screen_name": "screen2"}
    content = yaml.dump({"servers": [server1, server2]})
    config_path = write_yaml(tmp_path, content)

    remove_server_from_config("Premier", config_path)

    result = load_config(config_path)
    assert result["servers"][0]["name"] == "Deuxieme"
    assert result["servers"][0]["minecraft_dir"] == server2["minecraft_dir"]

def test_delete_server_folder_supprime_le_dossier(tmp_path):
    server_dir = tmp_path / "MonServeur"
    server_dir.mkdir()
    (server_dir / "server.jar").write_text("fake")

    server_entry = {**VALID_SERVER, "name": "MonServeur", "minecraft_dir": str(server_dir)}
    content = yaml.dump({"servers": [server_entry]})
    config_path = write_yaml(tmp_path, content)

    delete_server_folder("MonServeur", config_path)

    assert not server_dir.exists()
    # config.yml n'a pas été touché, l'entrée est toujours là
    result = load_config(config_path)
    assert result["servers"][0]["name"] == "MonServeur"


def test_delete_server_folder_refuse_si_serveur_inconnu(tmp_path):
    content = yaml.dump({"servers": [VALID_SERVER]})
    config_path = write_yaml(tmp_path, content)

    with pytest.raises(ConfigError, match="Aucun serveur"):
        delete_server_folder("ServeurInexistant", config_path)


def test_delete_server_folder_refuse_si_dossier_introuvable(tmp_path):
    server_entry = {**VALID_SERVER, "name": "MonServeur", "minecraft_dir": str(tmp_path / "n_existe_pas")}
    content = yaml.dump({"servers": [server_entry]})
    config_path = write_yaml(tmp_path, content)

    with pytest.raises(ConfigError, match="introuvable"):
        delete_server_folder("MonServeur", config_path)