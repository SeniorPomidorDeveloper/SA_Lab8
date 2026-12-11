from pathlib import Path
import runpy
import unittest


REPO = Path(__file__).resolve().parents[1]
FILTERS = runpy.run_path(str(REPO / "filter_plugins/ejabberd_cluster.py"))
NODES = FILTERS["FilterModule"]().filters()["ejabberd_cluster_nodes"]


class EjabberdClusterTests(unittest.TestCase):
    def test_running_cluster_names_are_unquoted_and_sorted(self):
        output = "'ejabberd@xmpp-02.lab.test'\nejabberd@xmpp-01.lab.test\n"
        self.assertEqual(NODES(output), [
            "ejabberd@xmpp-01.lab.test",
            "ejabberd@xmpp-02.lab.test",
        ])

    def test_detailed_membership_includes_stopped_nodes_and_ignores_status_text(self):
        output = (
            "'ejabberd@xmpp-01.lab.test'\ttrue\tThe node is started.\n"
            "Status: started\t1\t2\t3\tnone\n"
            "'ejabberd@xmpp-02.lab.test'\tfalse\t\t-1\t-1\t-1\tunknown\n"
        )
        self.assertEqual(NODES(output), [
            "ejabberd@xmpp-01.lab.test",
            "ejabberd@xmpp-02.lab.test",
        ])

    def test_an_unexpected_member_remains_visible_to_the_join_guard(self):
        output = "'ejabberd@old.lab.test'\tfalse\t\t-1\t-1\t-1\tunknown\n"
        self.assertEqual(NODES(output), ["ejabberd@old.lab.test"])
        self.assertEqual(NODES("No members reported"), [])
