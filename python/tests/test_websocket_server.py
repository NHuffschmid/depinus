import json
import socket
import unittest

from unittest.mock import AsyncMock, patch

import mido
import websockets

from depinus.websocket_server import WebsocketServer


class FakeWebsocket:
    '''A client connection delivering the given JSON commands'''

    def __init__(self, *commands):
        self.commands = [json.dumps(command) for command in commands]
        self.send = AsyncMock()

    async def __aiter__(self):
        for command in self.commands:
            yield command

    def received(self):
        return [json.loads(call.args[0]) for call in self.send.await_args_list]


class IncomingCommandTest(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.server = WebsocketServer(0)
        self.control = AsyncMock()
        self.keyboard = AsyncMock()
        self.connected = AsyncMock()
        self.server.register_for_control_commands(self.control)
        self.server.register_for_keyboard_commands(self.keyboard)
        self.server.register_for_connect_notifications(self.connected)

    async def handle(self, *commands):
        websocket = FakeWebsocket(*commands)
        await self.server._websocket_handler(websocket, '/')
        return websocket

    async def test_announces_new_clients_and_forgets_closed_ones(self):
        websocket = await self.handle()

        self.connected.assert_awaited_once_with(websocket)
        self.assertEqual(self.server._websockets, set())

    async def test_keyboard_commands(self):
        await self.handle({'commandType': 'keyboard', 'note': 60, 'pressed': True},
                          {'commandType': 'keyboard', 'note': 60, 'pressed': False})

        self.assertEqual([(c.args[0].note, c.args[0].velocity) for c in self.keyboard.await_args_list],
                         [(60, 100), (60, 0)])

    async def test_control_commands(self):
        await self.handle(
            {'commandType': 'control', 'command': 'tempo', 'value': 1.5},
            {'commandType': 'control', 'command': 'play_composition', 'name': 'Title',
             'composer': 'Composer', 'duration': 3, 'mididata': {'data': [77, 84]}})

        tempo, play = (c.args[0] for c in self.control.await_args_list)
        self.assertEqual((tempo.command, tempo.value), ('tempo', 1.5))
        self.assertEqual((play.name, play.composer, play.duration, play.mididata),
                         ('Title', 'Composer', 3, b'MT'))

    async def test_rpc_returns_the_result(self):
        method = AsyncMock(return_value=42)
        self.server.register_for_rpc('Answer', method)

        websocket = await self.handle({'commandType': 'rpc', 'method': 'Answer', 'params': {'a': 1}})

        method.assert_awaited_once_with(a=1)
        self.assertEqual(websocket.received(), [{'infoType': 'rpcResponse', 'result': 42}])

    async def test_rpc_errors_are_reported_to_the_client(self):
        self.server.register_for_rpc('Fail', AsyncMock(side_effect=ValueError('boom')))

        with self.assertLogs('depinus', 'ERROR'):
            websocket = await self.handle({'commandType': 'rpc'},
                                          {'commandType': 'rpc', 'method': 'Missing'},
                                          {'commandType': 'rpc', 'method': 'Fail'})

        self.assertEqual([response['error'] for response in websocket.received()],
                         ['No method found in RPC request',
                          "Unknown method 'Missing'",
                          'RPC error: boom'])

    async def test_an_unsupported_command_type_drops_the_client(self):
        with self.assertLogs('depinus', 'ERROR'):
            await self.handle({'commandType': 'nonsense'})

        self.assertEqual(self.server._websockets, set())


class OutgoingMessageTest(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.server = WebsocketServer(0)
        self.client = FakeWebsocket()
        self.server._websockets.add(self.client)

    async def test_keyboard_messages(self):
        await self.server.send_keyboard_message(mido.Message('note_on', note=60, velocity=70), 1.5)
        await self.server.send_keyboard_message(mido.Message('note_off', note=60, velocity=40))
        await self.server.send_keyboard_message(mido.Message('control_change', control=123))
        await self.server.send_keyboard_message(mido.Message('control_change', control=64))

        self.assertEqual(self.client.received(), [
            {'infoType': 'keyboard', 'note': 60, 'velocity': 70, 'playTime': 1.5},
            {'infoType': 'keyboard', 'note': 60, 'velocity': 0},
            {'infoType': 'keyboard', 'note': 0, 'velocity': 0}])

    async def test_info_messages_go_to_one_client_or_to_all(self):
        other = FakeWebsocket()

        await self.server.send_info_message({'infoType': 'settings'}, other)
        with patch.object(websockets, 'broadcast') as broadcast:
            await self.server.send_info_message({'infoType': 'playState'})

        self.assertEqual(other.received(), [{'infoType': 'settings'}])
        self.client.send.assert_not_awaited()
        broadcast.assert_called_once_with({self.client}, '{"infoType": "playState"}')


class ConnectionTest(unittest.IsolatedAsyncioTestCase):
    '''Guards the compatibility with the installed websockets package'''

    async def test_rpc_round_trip_over_a_real_connection(self):
        servers = []
        serve = websockets.serve

        async def capture(*args, **kwargs):
            servers.append(await serve(*args, **kwargs))

        server = WebsocketServer(0)
        server.register_for_rpc('Echo', AsyncMock(return_value='pong'))
        with patch.object(websockets, 'serve', capture):
            await server.run()
        port = next(s.getsockname()[1] for s in servers[0].sockets if s.family == socket.AF_INET)

        try:
            async with websockets.connect(f'ws://127.0.0.1:{port}') as client:
                await client.send(json.dumps({'commandType': 'rpc', 'method': 'Echo'}))
                response = json.loads(await client.recv())
        finally:
            servers[0].close()
            await servers[0].wait_closed()

        self.assertEqual(response, {'infoType': 'rpcResponse', 'result': 'pong'})


if __name__ == '__main__':
    unittest.main()
