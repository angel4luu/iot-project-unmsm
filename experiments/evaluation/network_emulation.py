"""Isolate MQTT packet shaping and port blocking in a disposable Linux namespace."""

import os
import socket
import subprocess
from contextlib import contextmanager
from uuid import uuid4

BROKER = "unmsm-energy-mosquitto-1"
NETWORK = "unmsm-energy_edge"
INTERFACE = "eth0"
PORT = 8883
WIFI_LAB = ("delay", "20ms", "10ms", "distribution", "normal", "loss", "1%")
CLOCK_NOTE = "The simulator and stack share the host time basis; no NTP error is represented."


def output(*command: str) -> str:
    result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    if result.returncode:
        raise RuntimeError(f"{command[0]} {command[1]}: {result.stderr.strip()}")
    return result.stdout.strip()


@contextmanager
def mqtt_route(profile: str, evidence: dict):
    """DNAT and masquerade TCP without terminating TLS or splitting the TCP stream."""
    name = f"simulation-mqtt-{uuid4().hex[:12]}"
    ip_format = '{{(index .NetworkSettings.Networks "' + NETWORK + '").IPAddress}}'
    broker = output("docker", "inspect", "-f", ip_format, BROKER)
    image = output("docker", "inspect", "-f", "{{.Image}}", "unmsm-energy-ingestion-1")
    evidence.update(
        profile=profile,
        mqtt_port=PORT,
        interface=INTERFACE,
        docker_network=NETWORK,
        router_image_id=image,
        topology="loopback-published Docker router; bidirectional IPv4 forwarding on eth0",
        clock=CLOCK_NOTE,
    )
    if profile == "wifi-lab":
        evidence.update(
            tc_arguments=list(WIFI_LAB),
            netem_seed=None,
            netem_randomness="Linux netem stochastic traffic impairment",
        )
    output(
        "docker",
        "run",
        "--detach",
        "--name",
        name,
        "--network",
        NETWORK,
        "--publish",
        f"127.0.0.1::{PORT}",
        "--sysctl",
        "net.ipv4.ip_forward=1",
        "--entrypoint",
        "sleep",
        image,
        "infinity",
    )
    try:
        pid = output("docker", "inspect", "-f", "{{.State.Pid}}", name)
        target = output("docker", "port", name, f"{PORT}/tcp")
        host_port = int(target.rsplit(":", 1)[1])
        namespace = ("colima", "ssh", "--", "sudo", "nsenter", "-t", pid, "-n", "--")
        ipt = (*namespace, "/usr/sbin/iptables", "-w")
        tcp_port = ("-p", "tcp", "--dport", str(PORT))
        output(
            *ipt,
            "-t",
            "nat",
            "-A",
            "PREROUTING",
            *tcp_port,
            "-j",
            "DNAT",
            "--to-destination",
            f"{broker}:{PORT}",
        )
        output(*ipt, "-t", "nat", "-A", "POSTROUTING", "-d", broker, *tcp_port, "-j", "MASQUERADE")

        tc = (*namespace, "/usr/sbin/tc")
        if profile == "wifi-lab":
            evidence["kernel"] = output(*namespace, "uname", "-r")
            evidence["tc_version"] = output(*tc, "-V")
            output(*tc, "qdisc", "replace", "dev", INTERFACE, "root", "netem", *WIFI_LAB)
            evidence["tc_qdisc_show"] = output(*tc, "qdisc", "show", "dev", INTERFACE)
            if "root" not in evidence["tc_qdisc_show"] or "netem" not in evidence["tc_qdisc_show"]:
                raise RuntimeError("netem root qdisc was not installed")
        with socket.create_connection(("127.0.0.1", host_port), timeout=5):
            pass
        yield {
            "SIMULATION_MQTT_PORT": str(host_port),
            "SIMULATION_MQTT_NAMESPACE_PID": pid,
            "SIMULATION_MQTT_BROKER_IPV4": broker,
        }
    finally:
        try:
            if "tc_qdisc_show" in evidence:
                evidence["tc_qdisc_stats_after"] = output(
                    *tc, "-s", "qdisc", "show", "dev", INTERFACE
                )
        finally:
            output("docker", "rm", "-f", name)


@contextmanager
def block_mqtt_port(evidence: dict):
    """Block and verify port 8883 only on this experiment's router."""
    pid = os.environ["SIMULATION_MQTT_NAMESPACE_PID"]
    broker = os.environ["SIMULATION_MQTT_BROKER_IPV4"]
    port = int(os.environ["SIMULATION_MQTT_PORT"])
    namespace = ("colima", "ssh", "--", "sudo", "nsenter", "-t", pid, "-n", "--")
    ipt = (*namespace, "/usr/sbin/iptables", "-w")
    rule = (
        "FORWARD",
        "-p",
        "tcp",
        "-d",
        broker,
        "--dport",
        str(PORT),
        "-j",
        "REJECT",
        "--reject-with",
        "tcp-reset",
    )
    output(*ipt, "-I", *rule)
    try:
        evidence["rule"] = output(*ipt, "-S", "FORWARD").replace(broker, "<lab-broker>")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=5):
                pass
        except OSError as exc:
            evidence["blocked_tcp_probe"] = type(exc).__name__
        else:
            # Docker's userland proxy can accept TCP locally and then immediately close it.
            with socket.create_connection(("127.0.0.1", port), timeout=5) as probe:
                try:
                    received = probe.recv(1)
                except ConnectionResetError:
                    received = b""
                if received:
                    raise RuntimeError("port 8883 is reachable during the outage")
                evidence["blocked_tcp_probe"] = "forwarded connection closed before TLS"
        yield
    finally:
        output(*ipt, "-D", *rule)
        with socket.create_connection(("127.0.0.1", port), timeout=5):
            evidence["restored_tcp_probe"] = "connected"
