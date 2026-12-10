import unittest

from unittest.mock import Mock, AsyncMock, patch

import main as app


class TestMainStartupFailure(unittest.IsolatedAsyncioTestCase):

    async def test_startup_failure_when_px4_not_found(self):

        connection_handle = object()

        fake_mavsdk = Mock()

        fake_mavsdk.remove_connection = AsyncMock()

        with patch(
            "main.connect_to_px4",
            new_callable=AsyncMock
        ) as mock_connect:

            mock_connect.return_value = (
                fake_mavsdk,
                None,
                connection_handle
            )

            with self.assertRaises(RuntimeError) as context:

                await app.main()

        mock_connect.assert_awaited_once_with()

        fake_mavsdk.remove_connection.assert_awaited_once_with(
            connection_handle
        )

        self.assertEqual(
            str(context.exception),
            "Pokretanje sustava nije uspjelo: "
            "PX4 autopilot nije pronađen."
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
