import pytest
from mcserver_manager.core.config import load_config, ConfigError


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