"""Test network supervisor client."""

from ipaddress import IPv4Address, IPv4Interface
import json

from aiointercept import aiointercept
import pytest
from yarl import URL

from aiohasupervisor import SupervisorClient
from aiohasupervisor.models import (
    AuthMethod,
    InterfaceAddrGenMode,
    InterfaceIp6Privacy,
    InterfaceMethod,
    IPv4Config,
    IPv6Config,
    MulticastDnsMode,
    NetworkInterfaceConfig,
    VlanConfig,
    WifiConfig,
    WifiMode,
)

from . import load_fixture
from .const import SUPERVISOR_URL


async def test_network_info(
    responses: aiointercept, supervisor_client: SupervisorClient
) -> None:
    """Test network info API."""
    responses.get(
        f"{SUPERVISOR_URL}/network/info",
        status=200,
        body=load_fixture("network_info.json"),
    )
    result = await supervisor_client.network.info()
    assert result.interfaces[0].interface == "end0"
    assert result.interfaces[0].type == "ethernet"
    assert result.interfaces[0].enabled is True
    assert result.interfaces[0].mac == "00:11:22:33:44:55"
    assert result.interfaces[0].ipv4.method == "static"
    assert result.interfaces[0].ipv4.address[0].with_prefixlen == "192.168.1.2/24"
    assert result.interfaces[0].ipv4.nameservers[0].compressed == "192.168.1.1"
    assert result.interfaces[0].ipv4.gateway.compressed == "192.168.1.1"
    assert result.interfaces[0].ipv4.ready is True
    assert result.interfaces[0].ipv4.route_metric == 100
    assert result.interfaces[0].ipv6.method == "disabled"
    assert (
        result.interfaces[0].ipv6.address[0].with_prefixlen
        == "fe80::819d:c479:d712:7a77/64"
    )
    assert result.interfaces[0].ipv6.gateway is None
    assert result.interfaces[0].ipv6.route_metric is None
    assert result.interfaces[0].ipv6.addr_gen_mode is InterfaceAddrGenMode.DEFAULT
    assert result.interfaces[0].ipv6.ip6_privacy is InterfaceIp6Privacy.DEFAULT
    assert result.interfaces[0].wifi is None
    assert result.interfaces[0].vlan is None
    assert result.interfaces[0].mdns is MulticastDnsMode.DEFAULT
    assert result.interfaces[0].llmnr is MulticastDnsMode.DEFAULT

    assert result.interfaces[1].interface == "end0.10"
    assert result.interfaces[1].type == "vlan"
    assert result.interfaces[1].enabled is False
    assert result.interfaces[1].ipv4 is None
    assert result.interfaces[1].ipv6 is None
    assert result.interfaces[1].mdns is None
    assert result.interfaces[1].llmnr is None

    assert result.docker.interface == "hassio"
    assert result.docker.address.compressed == "172.30.32.0/23"
    assert result.docker.gateway.compressed == "172.30.32.1"
    assert result.docker.dns.compressed == "172.30.32.3"
    assert result.host_internet is True
    assert result.supervisor_internet is True


async def test_network_reload(
    responses: aiointercept, supervisor_client: SupervisorClient
) -> None:
    """Test network reload API."""
    responses.post(f"{SUPERVISOR_URL}/network/reload", status=200)
    assert await supervisor_client.network.reload() is None
    assert responses.requests.keys() == {
        ("POST", URL(f"{SUPERVISOR_URL}/network/reload"))
    }


async def test_network_interface_info(
    responses: aiointercept, supervisor_client: SupervisorClient
) -> None:
    """Test network interface info API."""
    responses.get(
        f"{SUPERVISOR_URL}/network/interface/end0/info",
        status=200,
        body=load_fixture("network_interface_info.json"),
    )
    result = await supervisor_client.network.interface_info("end0")
    assert result.interface == "end0"
    assert result.type == "ethernet"
    assert result.enabled is True
    assert result.mac == "00:11:22:33:44:55"
    assert result.ipv4.method == "static"
    assert result.ipv4.address[0].with_prefixlen == "192.168.1.2/24"
    assert result.ipv4.nameservers[0].compressed == "192.168.1.1"
    assert result.ipv4.gateway.compressed == "192.168.1.1"
    assert result.ipv4.ready is True
    assert result.ipv4.route_metric == 100
    assert result.ipv6.method == "disabled"
    assert result.ipv6.address[0].with_prefixlen == "fe80::819d:c479:d712:7a77/64"
    assert result.ipv6.gateway is None
    assert result.ipv6.route_metric is None
    assert result.ipv6.addr_gen_mode is InterfaceAddrGenMode.DEFAULT
    assert result.ipv6.ip6_privacy is InterfaceIp6Privacy.DEFAULT
    assert result.wifi is None
    assert result.vlan is None
    assert result.mdns is MulticastDnsMode.ANNOUNCE
    assert result.llmnr is MulticastDnsMode.ANNOUNCE


@pytest.mark.parametrize(
    "auth",
    [
        AuthMethod.OPEN,
        AuthMethod.WEP,
        AuthMethod.WPA_PSK,
        AuthMethod.SAE,
        "unsupported",
    ],
)
async def test_network_interface_info_wifi_auth(
    responses: aiointercept,
    supervisor_client: SupervisorClient,
    auth: AuthMethod | str,
) -> None:
    """Test auth methods are parsed, and unknown ones are kept as strings."""
    data = json.loads(load_fixture("network_interface_info.json"))
    data["data"] |= {
        "interface": "wlan0",
        "type": "wireless",
        "wifi": {
            "mode": "infrastructure",
            "auth": str(auth),
            "ssid": "MyNetwork",
            "signal": 74,
        },
    }
    responses.get(
        f"{SUPERVISOR_URL}/network/interface/wlan0/info",
        status=200,
        body=json.dumps(data),
    )
    result = await supervisor_client.network.interface_info("wlan0")
    assert result.wifi.auth == auth
    assert type(result.wifi.auth) is type(auth)
    assert result.wifi.ssid == "MyNetwork"
    assert result.wifi.signal == 74


async def test_network_update_interface(
    responses: aiointercept, supervisor_client: SupervisorClient
) -> None:
    """Test network interface update API."""
    responses.post(f"{SUPERVISOR_URL}/network/interface/end0/update", status=200)
    config = NetworkInterfaceConfig(
        ipv4=IPv4Config(
            method=InterfaceMethod.STATIC,
            address=[IPv4Interface("192.168.1.2/24")],
            gateway=IPv4Address("192.168.1.1"),
            nameservers=[IPv4Address("192.168.1.1")],
            route_metric=100,
        ),
        ipv6=IPv6Config(
            method=InterfaceMethod.AUTO,
            addr_gen_mode=InterfaceAddrGenMode.STABLE_PRIVACY,
            ip6_privacy=InterfaceIp6Privacy.ENABLED,
        ),
        mdns=MulticastDnsMode.OFF,
    )
    assert (
        await supervisor_client.network.update_interface("end0", config=config) is None
    )

    request_key = ("POST", URL(f"{SUPERVISOR_URL}/network/interface/end0/update"))
    assert responses.requests.keys() == {request_key}

    assert len(responses.requests[request_key]) == 1
    assert responses.requests[request_key][0].kwargs["json"] == {
        "ipv4": {
            "address": ["192.168.1.2/24"],
            "gateway": "192.168.1.1",
            "method": "static",
            "nameservers": ["192.168.1.1"],
            "route_metric": 100,
        },
        "ipv6": {
            "method": "auto",
            "addr_gen_mode": "stable-privacy",
            "ip6_privacy": "enabled",
        },
        "mdns": "off",
    }


async def test_network_update_interface_wifi(
    responses: aiointercept, supervisor_client: SupervisorClient
) -> None:
    """Test wifi config is sent with the field names Supervisor expects."""
    responses.post(f"{SUPERVISOR_URL}/network/interface/wlan0/update", status=200)
    config = NetworkInterfaceConfig(
        wifi=WifiConfig(
            mode=WifiMode.INFRASTRUCTURE,
            auth=AuthMethod.SAE,
            ssid="MyNetwork",
            psk="test-password",
        ),
    )
    assert (
        await supervisor_client.network.update_interface("wlan0", config=config) is None
    )

    request_key = ("POST", URL(f"{SUPERVISOR_URL}/network/interface/wlan0/update"))
    assert responses.requests.keys() == {request_key}

    assert len(responses.requests[request_key]) == 1
    assert responses.requests[request_key][0].kwargs["json"] == {
        "wifi": {
            "mode": "infrastructure",
            "auth": "sae",
            "ssid": "MyNetwork",
            "psk": "test-password",
        },
    }


async def test_network_access_points(
    responses: aiointercept, supervisor_client: SupervisorClient
) -> None:
    """Test network access points API."""
    responses.get(
        f"{SUPERVISOR_URL}/network/interface/end0/accesspoints",
        status=200,
        body=load_fixture("network_access_points.json"),
    )
    result = await supervisor_client.network.access_points("end0")
    assert result[0].mode == "infrastructure"
    assert result[0].ssid == "UPC4814466"
    assert result[0].frequency == 2462
    assert result[0].signal == 47
    assert result[0].mac == "AA:BB:CC:DD:EE:FF"
    assert result[1].ssid == "VQ@35(55720"


@pytest.mark.parametrize(
    "config",
    [
        None,
        NetworkInterfaceConfig(ipv4=IPv4Config(method=InterfaceMethod.AUTO)),
        NetworkInterfaceConfig(mdns=MulticastDnsMode.OFF),
    ],
)
async def test_network_save_vlan(
    responses: aiointercept,
    supervisor_client: SupervisorClient,
    config: NetworkInterfaceConfig | None,
) -> None:
    """Test network save vlan API."""
    responses.post(f"{SUPERVISOR_URL}/network/interface/end0/vlan/1", status=200)
    assert await supervisor_client.network.save_vlan("end0", 1, config=config) is None
    assert responses.requests.keys() == {
        ("POST", URL(f"{SUPERVISOR_URL}/network/interface/end0/vlan/1"))
    }


async def test_network_configs_cannot_be_empty() -> None:
    """Test network config instances require at least one field specified."""
    # Network interface config for update calls
    with pytest.raises(ValueError, match="At least one field must have a value"):
        NetworkInterfaceConfig()

    # Vlan config for save vlan calls
    with pytest.raises(ValueError, match="At least one field must have a value"):
        VlanConfig()
