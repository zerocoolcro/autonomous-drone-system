
import asyncio
import unittest

from unittest.mock import Mock, AsyncMock, patch

import connection


class TestConnectionLifecycle(unittest.IsolatedAsyncioTestCase):

    async def test_cleanup_on_discovery_failure(self):

        # Simulirani identifikator komunikacijske veze.
        connection_handle = object()

        # Simulirana MAVSDK instanca.
        fake_mavsdk = Mock()

        # Simuliramo uspješno otvaranje veze.
        fake_mavsdk.add_any_connection = AsyncMock(
            return_value=connection_handle
        )

        # Pripremamo kontroliranu pogrešku.
        original_error = RuntimeError(
            "TEST: Pogreška tijekom traženja autopilota."
        )

        # Simuliramo kvar tijekom traženja autopilota.
        fake_mavsdk.first_autopilot = AsyncMock(
            side_effect=original_error
        )

        # Simuliramo uspješno uklanjanje veze.
        fake_mavsdk.remove_connection = AsyncMock()

        # Privremeno zamjenjujemo stvarni MAVSDK.
        with patch(
            "connection.Mavsdk",
            return_value=fake_mavsdk
        ):

            with self.assertRaises(RuntimeError) as context:

                await connection.connect_to_px4()

        # Provjeravamo otvaranje veze.
        fake_mavsdk.add_any_connection.assert_awaited_once_with(
            "udpin://0.0.0.0:14540"
        )

        # Provjeravamo pokušaj traženja autopilota.
        fake_mavsdk.first_autopilot.assert_awaited_once_with(
            10.0
        )

        # Provjeravamo uklanjanje odgovarajuće veze.
        fake_mavsdk.remove_connection.assert_awaited_once_with(
            connection_handle
        )

        # Provjeravamo je li sačuvana izvorna pogreška.
        self.assertIs(
            context.exception,
            original_error
        )


    async def test_cleanup_on_discovery_cancellation(self):

        connection_handle = object()

        fake_mavsdk = Mock()

        fake_mavsdk.add_any_connection = AsyncMock(
            return_value=connection_handle
        )

        fake_mavsdk.remove_connection = AsyncMock()

        # Signal da je traženje autopilota započelo.
        discovery_started = asyncio.Event()

        # Događaj koji namjerno nećemo aktivirati.
        discovery_blocker = asyncio.Event()

        async def waiting_for_autopilot(timeout):

            discovery_started.set()

            await discovery_blocker.wait()

        fake_mavsdk.first_autopilot = AsyncMock(
            side_effect=waiting_for_autopilot
        )

        with patch(
            "connection.Mavsdk",
            return_value=fake_mavsdk
        ):

            connection_task = asyncio.create_task(
                connection.connect_to_px4()
            )

            try:

                # Čekamo potvrdu da je traženje započelo.
                await asyncio.wait_for(
                    discovery_started.wait(),
                    timeout=2.0
                )

                # Namjerno otkazujemo zadatak povezivanja.
                connection_task.cancel()

                with self.assertRaises(asyncio.CancelledError):

                    await connection_task

            finally:

                # Sprječavamo ostavljanje aktivnog testnog zadatka.
                if not connection_task.done():

                    connection_task.cancel()

                    await asyncio.gather(
                        connection_task,
                        return_exceptions=True
                    )

        fake_mavsdk.add_any_connection.assert_awaited_once_with(
            "udpin://0.0.0.0:14540"
        )

        fake_mavsdk.first_autopilot.assert_awaited_once_with(
            10.0
        )

        fake_mavsdk.remove_connection.assert_awaited_once_with(
            connection_handle
        )

        self.assertTrue(
            connection_task.cancelled()
        )



    async def test_preserve_original_error_on_cleanup_failure(self):

        connection_handle = object()

        fake_mavsdk = Mock()

        fake_mavsdk.add_any_connection = AsyncMock(
            return_value=connection_handle
        )

        # Primarna pogreška tijekom traženja autopilota.
        original_error = RuntimeError(
            "TEST: Pogreška tijekom traženja autopilota."
        )

        # Sekundarna pogreška tijekom čišćenja.
        cleanup_error = OSError(
            "TEST: Pogreška tijekom uklanjanja veze."
        )

        fake_mavsdk.first_autopilot = AsyncMock(
            side_effect=original_error
        )

        fake_mavsdk.remove_connection = AsyncMock(
            side_effect=cleanup_error
        )

        with patch(
            "connection.Mavsdk",
            return_value=fake_mavsdk
        ):

            with patch("builtins.print") as mock_print:

                with self.assertRaises(RuntimeError) as context:

                    await connection.connect_to_px4()

        # Provjeravamo pokušaj uklanjanja veze.
        fake_mavsdk.remove_connection.assert_awaited_once_with(
            connection_handle
        )

        # Provjeravamo očuvanje primarne pogreške.
        self.assertIs(
            context.exception,
            original_error
        )

        # Provjeravamo prijavu sekundarne pogreške.
        mock_print.assert_any_call(
            "Greška tijekom uklanjanja MAVSDK veze:",
            cleanup_error
        )

        # Ne smijemo prijaviti uspješno čišćenje.
        self.assertNotIn(
            unittest.mock.call(
                "MAVSDK komunikacijska veza je uklonjena."
            ),
            mock_print.call_args_list
        )



    async def test_successful_ownership_transfer(self):

        # Simulirani komunikacijski resurs.
        connection_handle = object()

        # Simulirani PX4 autopilot.
        fake_drone = Mock()

        # Simulirana MAVSDK instanca.
        fake_mavsdk = Mock()

        fake_mavsdk.add_any_connection = AsyncMock(
            return_value=connection_handle
        )

        # Simuliramo uspješno pronalaženje autopilota.
        fake_mavsdk.first_autopilot = AsyncMock(
            return_value=fake_drone
        )

        fake_mavsdk.remove_connection = AsyncMock()

        with patch(
            "connection.Mavsdk",
            return_value=fake_mavsdk
        ):

            mavsdk, drone, handle = (
                await connection.connect_to_px4()
            )

        # Provjeravamo otvaranje komunikacijske veze.
        fake_mavsdk.add_any_connection.assert_awaited_once_with(
            "udpin://0.0.0.0:14540"
        )

        # Provjeravamo pronalaženje autopilota.
        fake_mavsdk.first_autopilot.assert_awaited_once_with(
            10.0
        )

        # Provjeravamo identitet predanih objekata.
        self.assertIs(mavsdk, fake_mavsdk)

        self.assertIs(drone, fake_drone)

        self.assertIs(handle, connection_handle)

        # Veza mora ostati otvorena nakon uspješnog povratka.
        fake_mavsdk.remove_connection.assert_not_called()




    async def test_preserve_original_error_on_diagnostic_failure(self):

        connection_handle = object()

        fake_mavsdk = Mock()

        fake_mavsdk.add_any_connection = AsyncMock(
            return_value=connection_handle
        )

        original_error = RuntimeError(
            "TEST: Pogreška tijekom traženja autopilota."
        )

        fake_mavsdk.first_autopilot = AsyncMock(
            side_effect=original_error
        )

        fake_mavsdk.remove_connection = AsyncMock()

        diagnostic_error = BrokenPipeError(
            "TEST: Izlazni kanal je zatvoren."
        )

        def failing_print(*args, **kwargs):

            if fake_mavsdk.first_autopilot.await_count > 0:

                raise diagnostic_error

        with patch(
            "connection.Mavsdk",
            return_value=fake_mavsdk
        ):

            with patch(
                "builtins.print",
                side_effect=failing_print
            ) as mock_print:

                with self.assertRaises(RuntimeError) as context:

                    await connection.connect_to_px4()

        fake_mavsdk.remove_connection.assert_awaited_once_with(
            connection_handle
        )

        self.assertIs(
            context.exception,
            original_error
        )

        mock_print.assert_any_call(
            "MAVSDK komunikacijska veza je uklonjena."
        )



    async def test_preserve_original_error_on_cleanup_and_diagnostic_failure(self):

        connection_handle = object()

        fake_mavsdk = Mock()

        fake_mavsdk.add_any_connection = AsyncMock(
            return_value=connection_handle
        )

        original_error = RuntimeError(
            "TEST: Pogreška tijekom traženja autopilota."
        )

        cleanup_error = OSError(
            "TEST: Pogreška tijekom uklanjanja veze."
        )

        diagnostic_error = BrokenPipeError(
            "TEST: Izlazni kanal je zatvoren."
        )

        fake_mavsdk.first_autopilot = AsyncMock(
            side_effect=original_error
        )

        fake_mavsdk.remove_connection = AsyncMock(
            side_effect=cleanup_error
        )

        def failing_print(*args, **kwargs):

            if fake_mavsdk.first_autopilot.await_count > 0:

                raise diagnostic_error

        with patch(
            "connection.Mavsdk",
            return_value=fake_mavsdk
        ):

            with patch(
                "builtins.print",
                side_effect=failing_print
            ) as mock_print:

                with self.assertRaises(RuntimeError) as context:

                    await connection.connect_to_px4()

        fake_mavsdk.remove_connection.assert_awaited_once_with(
            connection_handle
        )

        self.assertIs(
            context.exception,
            original_error
        )

        mock_print.assert_any_call(
            "Greška tijekom uklanjanja MAVSDK veze:",
            cleanup_error
        )

        self.assertNotIn(
            unittest.mock.call(
                "MAVSDK komunikacijska veza je uklonjena."
            ),
            mock_print.call_args_list
        )



    async def test_ownership_transfer_after_exhausted_retries(self):

        connection_handle = object()

        fake_mavsdk = Mock()

        fake_mavsdk.add_any_connection = AsyncMock(
            return_value=connection_handle
        )

        fake_mavsdk.first_autopilot = AsyncMock(
            return_value=None
        )

        fake_mavsdk.remove_connection = AsyncMock()

        with patch(
            "connection.Mavsdk",
            return_value=fake_mavsdk
        ):

            with patch(
                "connection.asyncio.sleep",
                new_callable=AsyncMock
            ) as mock_sleep:

                mavsdk, drone, handle = (
                    await connection.connect_to_px4()
                )

        fake_mavsdk.add_any_connection.assert_awaited_once_with(
            "udpin://0.0.0.0:14540"
        )

        self.assertEqual(
            fake_mavsdk.first_autopilot.await_args_list,
            [
                unittest.mock.call(10.0),
                unittest.mock.call(10.0),
                unittest.mock.call(10.0)
            ]
        )

        self.assertEqual(
            mock_sleep.await_args_list,
            [
                unittest.mock.call(3),
                unittest.mock.call(3)
            ]
        )

        self.assertIs(
            mavsdk,
            fake_mavsdk
        )

        self.assertIsNone(drone)

        self.assertIs(
            handle,
            connection_handle
        )

        fake_mavsdk.remove_connection.assert_not_called()



    async def test_preserve_original_error_on_formatting_failure(self):

        class UnformattableCleanupError(Exception):

            def __str__(self):

                raise ValueError(
                    "TEST: Pogreška tijekom formatiranja iznimke."
                )

        connection_handle = object()

        fake_mavsdk = Mock()

        original_error = RuntimeError(
            "TEST: Pogreška tijekom traženja autopilota."
        )

        cleanup_error = UnformattableCleanupError()

        fake_mavsdk.add_any_connection = AsyncMock(
            return_value=connection_handle
        )

        fake_mavsdk.first_autopilot = AsyncMock(
            side_effect=original_error
        )

        fake_mavsdk.remove_connection = AsyncMock(
            side_effect=cleanup_error
        )

        with patch("connection.Mavsdk", return_value=fake_mavsdk):

            with self.assertRaises(RuntimeError) as context:

                await connection.connect_to_px4()

        fake_mavsdk.remove_connection.assert_awaited_once_with(
            connection_handle
        )

        self.assertIs(
            context.exception,
            original_error
        )

if __name__ == "__main__":
    unittest.main(verbosity=2)
