"""Tests for Spansh API client."""

import httpx
import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from edcg.facts.spansh import (
    SpanshClient,
    SpanshSystem,
    SpanshStation,
    SpanshAPIError,
)


class TestSpanshDataStructures:
    """Tests for Spansh data structures."""

    def test_spansh_system_creation(self):
        """Test SpanshSystem dataclass creation."""
        system = SpanshSystem(
            id64=1234567890123,
            name="Test System Alpha",
            coordinates=[1.0, 2.0, 3.0],
            population=123456,
            government="Feudal",
            allegiance="Independent",
            state="Expansion",
            security="Low",
            primary_economy="Refinery",
            secondary_economy="Industrial",
            controlling_minor_faction="Test Faction",
            stations=[],
            bodies=[],
            updated=datetime(2026, 10, 17, 2, 50, 47, tzinfo=timezone.utc),
        )
        assert system.id64 == 1234567890123
        assert system.name == "Test System Alpha"
        assert system.coordinates == [1.0, 2.0, 3.0]
        assert system.population == 123456
        assert system.government == "Feudal"
        assert system.allegiance == "Independent"
        assert system.state == "Expansion"
        assert system.security == "Low"
        assert system.primary_economy == "Refinery"
        assert system.secondary_economy == "Industrial"
        assert system.controlling_minor_faction == "Test Faction"
        assert system.stations == []
        assert system.bodies == []
        assert system.updated == datetime(2026, 10, 17, 2, 50, 47, tzinfo=timezone.utc)

    def test_spansh_station_creation(self):
        """Test SpanshStation dataclass creation."""
        station = SpanshStation(
            market_id=1000000001,
            name="Tertiary Station (ab1)",
            type="Planetary Outpost",
            controlling_minor_faction="Test Faction",
            controlling_minor_faction_state="Expansion",
            distance_to_arrival=100.0,
            has_large_pad=True,
            has_market=True,
            large_pads=4,
            medium_pads=4,
            small_pads=4,
            services=[
                "Dock",
                "Autodock",
                "Market",
                "Contacts",
                "Missions",
                "Crew Lounge",
                "Restock",
                "Refuel",
                "Repair",
                "Workshop",
            ],
        )
        assert station.market_id == 1000000001
        assert station.name == "Tertiary Station (ab1)"
        assert station.type == "Planetary Outpost"
        assert station.controlling_minor_faction == "Test Faction"
        assert station.controlling_minor_faction_state == "Expansion"
        assert station.distance_to_arrival == 100.0
        assert station.has_large_pad is True
        assert station.has_market is True
        assert station.large_pads == 4
        assert station.medium_pads == 4
        assert station.small_pads == 4
        assert station.services == [
            "Dock",
            "Autodock",
            "Market",
            "Contacts",
            "Missions",
            "Crew Lounge",
            "Restock",
            "Refuel",
            "Repair",
            "Workshop",
        ]


class TestSpanshClient:
    """Tests for SpanshClient."""

    @pytest.fixture
    def client(self):
        """Create a SpanshClient instance for testing."""
        return SpanshClient()

    @pytest.fixture
    def mock_httpx_client(self):
        """Create a mock httpx AsyncClient."""
        with patch("edcg.facts.spansh.httpx.AsyncClient") as mock_class:
            mock_client = AsyncMock()
            mock_class.return_value = mock_client
            yield mock_client

    def _make_mock_response(self, json_data, status_code=200):
        """Create a mock response with proper json() method."""
        mock_response = MagicMock()
        mock_response.json = MagicMock(return_value=json_data)
        if status_code >= 400:
            mock_response.raise_for_status = MagicMock(
                side_effect=httpx.HTTPStatusError(
                    f"{status_code} Error", request=MagicMock(), response=MagicMock(status_code=status_code)
                )
            )
        else:
            mock_response.raise_for_status = MagicMock()
        return mock_response

    @pytest.mark.asyncio
    async def test_get_system_success(self, client, mock_httpx_client):
        """Test successful get_system call."""
        # First call: field_values lookup
        lookup_response = self._make_mock_response({
            "min_max": [
                {"id64": 1234567890123, "name": "Test System Alpha", "x": 1.0, "y": 2.0, "z": 3.0}
            ]
        })
        # Second call: dump endpoint - controllingFaction is an object with 'name' field
        dump_response = self._make_mock_response({
            "system": {
                "id64": 1234567890123,
                "name": "Test System Alpha",
                "coords": {"x": 1.0, "y": 2.0, "z": 3.0},
                "population": 123456,
                "government": "Feudal",
                "allegiance": "Independent",
                "state": "Expansion",
                "security": "Low",
                "primaryEconomy": "Refinery",
                "secondaryEconomy": "Industrial",
                "controllingFaction": {
                    "name": "Test Faction",
                    "allegiance": "Independent",
                    "government": "Feudal",
                    "state": "Expansion",
                    "activeStates": [{"state": "Expansion"}]
                },
                "stations": [
                    {
                        "id": 1000000001,
                        "name": "Tertiary Station (ab1)",
                        "type": "Planetary Outpost",
                        "controllingFaction": "Test Faction",
                        "controllingFactionState": "Expansion",
                        "distanceToArrival": 100.0,
                        "has_large_pad": True,
                        "has_market": True,
                        "landingPads": {"large": 4, "medium": 4, "small": 4},
                        "services": ["Dock", "Autodock", "Market", "Contacts", "Missions"],
                    }
                ],
                "bodies": [
                    {"name": "Test System Alpha", "type": "Star", "subType": "K (Yellow-Orange) Star"},
                    {"name": "Test System Alpha 1", "type": "Planet", "subType": "Water world"},
                ],
                "updateTime": "2026-10-17T02:50:47Z",
            }
        })

        # Mock request to return different responses for each call
        mock_httpx_client.request = AsyncMock(side_effect=[lookup_response, dump_response])

        result = await client.get_system("Test System Alpha")

        assert isinstance(result, SpanshSystem)
        assert result.id64 == 1234567890123
        assert result.name == "Test System Alpha"
        assert result.coordinates == [1.0, 2.0, 3.0]
        assert result.population == 123456
        assert result.government == "Feudal"
        assert result.allegiance == "Independent"
        assert result.state == "Expansion"
        assert result.security == "Low"
        assert result.primary_economy == "Refinery"
        assert result.secondary_economy == "Industrial"
        assert result.controlling_minor_faction == "Test Faction"
        assert len(result.stations) == 1
        assert result.stations[0].market_id == 1000000001
        assert result.stations[0].name == "Tertiary Station (ab1)"
        assert len(result.bodies) == 2
        assert result.updated == datetime(2026, 10, 17, 2, 50, 47, tzinfo=timezone.utc)
        assert mock_httpx_client.request.call_count == 2

    @pytest.mark.asyncio
    async def test_get_system_not_found(self, client, mock_httpx_client):
        """Test get_system raises SpanshAPIError on 404."""
        mock_response = self._make_mock_response({}, status_code=404)
        mock_httpx_client.request = AsyncMock(return_value=mock_response)

        with pytest.raises(SpanshAPIError) as exc_info:
            await client.get_system("Nonexistent System")

        assert "404" in str(exc_info.value) or "Not Found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_get_system_network_error(self, client, mock_httpx_client):
        """Test get_system raises SpanshAPIError on network error."""
        mock_httpx_client.request = AsyncMock(side_effect=httpx.RequestError("Connection failed"))

        with pytest.raises(SpanshAPIError) as exc_info:
            await client.get_system("Test System")

        assert "Connection failed" in str(exc_info.value) or "network" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_get_system_timeout(self, client, mock_httpx_client):
        """Test get_system handles timeout."""
        mock_httpx_client.request = AsyncMock(side_effect=httpx.TimeoutException("Request timed out"))

        with pytest.raises(SpanshAPIError) as exc_info:
            await client.get_system("Test System")

        assert "timed out" in str(exc_info.value).lower() or "timeout" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_get_system_url_encoding(self, client, mock_httpx_client):
        """Test that system names with special characters are URL encoded."""
        lookup_response = self._make_mock_response({
            "min_max": [{"id64": 12345, "name": "System With Spaces & Symbols", "x": 0.0, "y": 0.0, "z": 0.0}]
        })
        dump_response = self._make_mock_response({
            "system": {
                "id64": 12345,
                "name": "System With Spaces & Symbols",
                "coords": {"x": 0.0, "y": 0.0, "z": 0.0},
                "population": 0,
                "government": "None",
                "allegiance": "None",
                "state": "None",
                "security": "None",
                "primaryEconomy": "None",
                "secondaryEconomy": "None",
                "stations": [],
                "bodies": [],
                "updateTime": "2024-01-01T00:00:00Z",
            }
        })
        mock_httpx_client.request = AsyncMock(side_effect=[lookup_response, dump_response])

        await client.get_system("System With Spaces & Symbols")

        # Check first call URL has encoded name
        call_args = mock_httpx_client.request.call_args_list[0]
        url = call_args[0][1]
        assert "System%20With%20Spaces%20%26%20Symbols" in url

    @pytest.mark.asyncio
    async def test_client_custom_timeout(self):
        """Test client can be configured with custom timeout."""
        client = SpanshClient(timeout=30.0)
        assert client.timeout == 30.0

    @pytest.mark.asyncio
    async def test_client_custom_retries(self):
        """Test client can be configured with custom retry count."""
        client = SpanshClient(max_retries=5)
        assert client.max_retries == 5

    @pytest.mark.asyncio
    async def test_client_context_manager(self):
        """Test client works as async context manager."""
        async with SpanshClient() as client:
            assert client._client is not None


class TestSpanshClientIntegration:
    """Integration tests for SpanshClient (require network)."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_real_api_system_by_name(self):
        """Test a real API call for the system named in EDCG_TEST_SYSTEM."""
        import os
        system_name = os.environ.get("EDCG_TEST_SYSTEM")
        if not system_name:
            pytest.skip("EDCG_TEST_SYSTEM not set")
        client = SpanshClient()

        try:
            system = await client.get_system(system_name)
            assert system.name == system_name
            assert system.id64 is not None
            assert isinstance(system.population, int)
            assert isinstance(system.government, str)
            # controlling_minor_faction is now correctly parsed from controllingFaction
            assert system.controlling_minor_faction is None or isinstance(
                system.controlling_minor_faction, str
            )
            assert len(system.stations) > 0

            # Verify the station payload parsed. Do not assert on specific
            # station names: carriers move between systems and construction
            # sites are renamed when finished, so any particular name makes
            # this test flaky.
            station_names = [s.name for s in system.stations]
            assert all(station_names)
            assert all(s.type for s in system.stations)
            assert len(station_names) == len(set(station_names))
        finally:
            await client.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])