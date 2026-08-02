from mcserver_manager.core.config import load_config
from mcserver_manager.core.server_model import Server

class ServerManager:
    def __init__(self, config_path="config.yml"):
        self.servers = [Server(s) for s in load_config(config_path)['servers']]
        self.active_server = None

    def set_active_server(self, name):
        for s in self.servers:
            if s.name == name:
                self.active_server = s
                return
