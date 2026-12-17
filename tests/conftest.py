"""Testes nunca acessam a internet nem gravam log na pasta do aplicativo."""
import os
import socket

import pytest

os.environ.setdefault('PRICE_LOG','0')
LOCAL={'localhost','127.0.0.1','::1',None,''}
_getaddrinfo=socket.getaddrinfo


class NetworkBlocked(OSError):
 pass


def _blocked(host,*args,**kwargs):
 if host in LOCAL:return _getaddrinfo(host,*args,**kwargs)
 raise NetworkBlocked('Acesso a internet bloqueado durante os testes: '+str(host))


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
 monkeypatch.setattr(socket,'getaddrinfo',_blocked)
 # Sem proxy: a conexao iria ao proxy local e escaparia do bloqueio.
 for name in ['HTTPS_PROXY','HTTP_PROXY','ALL_PROXY','https_proxy','http_proxy','all_proxy']:monkeypatch.delenv(name,raising=False)
 yield
