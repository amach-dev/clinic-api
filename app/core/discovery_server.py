import asyncio
import json
import logging
import os

logger = logging.getLogger(__name__)

DISCOVERY_MESSAGE = b"MCLINIC_DISCOVER_V1"


class ClinicDiscoveryProtocol(asyncio.DatagramProtocol):

    def __init__(self, api_port: int):
        self.api_port = api_port
        self.transport = None

    def connection_made(self, transport):
        self.transport = transport
        logger.info("m-clinic discovery server started")

    def datagram_received(self, data: bytes, addr):
        # Ignore messages that do not belong to m-clinic
        if data != DISCOVERY_MESSAGE:
            return

        response = {
            "service": "m-clinic",
            "protocol": 1,
            "api_port": self.api_port,
        }

        try:
            response_bytes = json.dumps(response).encode("utf-8")

            self.transport.sendto(response_bytes, addr)

            logger.info(
                "Discovery response sent to %s",
                addr[0],
            )

        except Exception:
            logger.exception("Failed to send discovery response")

    def error_received(self, exc):
        logger.error("Discovery UDP error: %s", exc)


async def start_discovery_server():
    discovery_port = int(
        os.getenv("DISCOVERY_PORT", "45871")
    )

    api_port = int(
        os.getenv("API_PORT", "8000")
    )

    if not (1 <= discovery_port <= 65535):
        raise ValueError("Invalid DISCOVERY_PORT")

    if not (1 <= api_port <= 65535):
        raise ValueError("Invalid API_PORT")

    loop = asyncio.get_running_loop()

    transport, _ = await loop.create_datagram_endpoint(
        lambda: ClinicDiscoveryProtocol(api_port),
        local_addr=("0.0.0.0", discovery_port),
    )

    logger.info(
        "m-clinic discovery listening on UDP port %s",
        discovery_port,
    )

    return transport