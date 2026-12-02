import unittest
from restore_tables import selected_entries, copy_counts, failure_label


class RestoreParsingTests(unittest.TestCase):
    def test_selection_excludes_security_and_functions(self):
        selected, tables = selected_entries('''1; 1 1 TABLE public member_cards postgres
2; 1 2 TABLE public member_registrations postgres
3; 0 1 TABLE DATA public member_cards postgres
4; 0 2 TABLE DATA public member_registrations postgres
5; 1 9 FUNCTION public unsafe() postgres
6; 1 8 TABLE auth users postgres
7; 1 3 POLICY public member_cards reader postgres''')
        self.assertEqual(tables, ['member_cards', 'member_registrations'])
        self.assertNotIn('FUNCTION', selected)
        self.assertNotIn('POLICY', selected)
        self.assertNotIn('auth', selected)

    def test_copy_data_count(self):
        self.assertEqual(copy_counts('COPY public.member_cards (id) FROM stdin;\n1\n2\n\\.\nCOPY public.member_registrations (id) FROM stdin;\n\\.\n'),
                         {'member_cards': 2, 'member_registrations': 0})
        with self.assertRaises(ValueError):
            copy_counts('COPY public.member_cards (id) FROM stdin;\n1')


class SafeDiagnosticTests(unittest.TestCase):
    def test_safe_labels(self):
        self.assertEqual(failure_label(b'ERROR: database "restore_test" does not exist'), 'DATABASE_MISSING')
        self.assertEqual(failure_label(b'ERROR: function private_function does not exist'), 'DEPENDENCY_MISSING')
        self.assertEqual(failure_label(b'arbitrary secret-token-output'), 'COMMAND_FAILED')


class CheckDependencyTests(unittest.TestCase):
    def test_only_exact_album_validator_is_preserved_in_order(self):
        toc = """10; 1 1 FUNCTION public valid_activity_album(text[]) postgres
11; 1 2 FUNCTION public valid_activity_album(text) postgres
12; 1 3 FUNCTION public has_admin_role(text[]) postgres
13; 1 4 TABLE public activity_posts postgres
14; 1 5 TABLE public member_cards postgres
15; 1 6 TABLE public member_registrations postgres
16; 0 4 TABLE DATA public activity_posts postgres"""
        selected, tables = selected_entries(toc)
        self.assertIn('FUNCTION public valid_activity_album(text[])', selected)
        self.assertNotIn('valid_activity_album(text)', selected)
        self.assertNotIn('has_admin_role', selected)
        self.assertLess(selected.index('FUNCTION'), selected.index('TABLE'))
        self.assertIn('activity_posts', tables)
