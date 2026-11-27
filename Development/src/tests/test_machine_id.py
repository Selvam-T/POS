import unittest

from modules.licensing.machine_id import (
    IdentifierQueryError, Source, Status, _QUERY_ERROR, generate_machine_id,
)


class Provider:
    def __init__(self, system_uuid=None, board=None):
        self.values = {Source.SYSTEM_UUID: system_uuid, Source.BASEBOARD_SERIAL: board}

    def read(self):
        return self.values


class MachineIdTests(unittest.TestCase):
    def test_repeatable_and_normalized_uuid(self):
        first = generate_machine_id(Provider('  AABBCCDD-1234-4567-89AB-123456789ABC  '))
        second = generate_machine_id(Provider('aabbccdd-1234-4567-89ab-123456789abc'))
        self.assertEqual(first, second)
        self.assertEqual(first.status, Status.OK)
        self.assertTrue(first.machine_id.startswith('SPOS1-UUID-'))
        self.assertNotIn('AABBCCDD', first.machine_id)

    def test_different_machines_produce_different_ids(self):
        a = generate_machine_id(Provider('aabbccdd-1234-4567-89ab-123456789abc'))
        b = generate_machine_id(Provider('aabbccdd-1234-4567-89ab-123456789abd'))
        self.assertNotEqual(a.machine_id, b.machine_id)

    def test_placeholder_uuid_falls_back_to_normalized_board(self):
        a = generate_machine_id(Provider('00000000-0000-0000-0000-000000000000', ' abc  123 '))
        b = generate_machine_id(Provider(None, 'ABC 123'))
        self.assertEqual(a, b)
        self.assertTrue(a.machine_id.startswith('SPOS1-BOARD-'))

    def test_unusable_identifiers(self):
        for board in (None, '', 'To be filled by O.E.M.', '00000000', 'FFFFFFFF'):
            with self.subTest(board=board):
                result = generate_machine_id(Provider('FFFFFFFF-FFFF-FFFF-FFFF-FFFFFFFFFFFF', board))
                self.assertEqual(result.status, Status.IDENTIFIER_UNAVAILABLE)
                self.assertIsNone(result.machine_id)

    def test_explicit_source_never_falls_back(self):
        p = Provider('aabbccdd-1234-4567-89ab-123456789abc', 'board-123')
        board_id = generate_machine_id(p, Source.BASEBOARD_SERIAL)
        self.assertTrue(board_id.machine_id.startswith('SPOS1-BOARD-'))
        missing = generate_machine_id(Provider(None, 'board-123'), Source.SYSTEM_UUID)
        self.assertEqual(missing.status, Status.IDENTIFIER_UNAVAILABLE)

    def test_query_failure_is_controlled(self):
        class Broken:
            def read(self):
                raise IdentifierQueryError('sensitive raw identifier')
        result = generate_machine_id(Broken())
        self.assertEqual(result.status, Status.QUERY_FAILED)
        self.assertNotIn('sensitive', repr(result))

    def test_source_query_failure_does_not_silently_fall_back(self):
        p = Provider(_QUERY_ERROR, 'board-123')
        self.assertEqual(generate_machine_id(p).status, Status.QUERY_FAILED)
        self.assertEqual(generate_machine_id(p, Source.BASEBOARD_SERIAL).status, Status.OK)


if __name__ == '__main__':
    unittest.main()
