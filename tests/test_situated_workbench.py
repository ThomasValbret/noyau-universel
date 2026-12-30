"""C05q application boundaries; abstract fixtures, not a game playtest."""
from copy import deepcopy
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch

from examples.situated_workbench import (
    A, B, CHOICES, Workbench, WorkbenchPolicy, make_owner,
)
from examples.situated_client import intent_for, render_reply, run_console
from noyau.activity_dispatch import ActivityDispatch
from noyau.activity_dispatch_state import export_dispatch, restore_dispatch

ROOT = Path(__file__).resolve().parents[1]
ALL = tuple(CHOICES)


def host(*, allowed=ALL, offered=ALL, readable=True, hidden=0, restored=False, **kwargs):
    owner = make_owner(hidden=hidden)
    if restored:
        owner = restore_dispatch(export_dispatch(owner)).dispatch
    return Workbench(owner, audience="operator", policy=WorkbenchPolicy(readable, offered, allowed), **kwargs)


def summary(owner):
    resources = owner.group.state.resources
    entry = owner.group.group.entries[A]
    return (owner.group.read(entry.handle).mode, resources.stock.bins["raw"].quantity,
            resources.stock.bins["piece"].quantity, resources.reserved("raw"), bool(owner.group.leases))


def b_mode(owner):
    return owner.group.read(owner.group.group.entries[B].handle).mode


class SituatedWorkbenchTests(unittest.TestCase):
    def test_default_policy_is_closed_even_for_admin_named_audience(self):
        owner = make_owner()
        bench = Workbench(owner, audience="administrator")
        page = bench.refresh()["page"]
        self.assertIsNone(page["summary"])
        self.assertEqual(page["menu"]["actions"], [])
        view = page["diagnostic"]["view"]
        self.assertEqual(view["requests"], [])
        self.assertEqual(view["header"], {})
        self.assertIs(bench.owner, owner)

    def test_initial_public_facts_and_two_choices(self):
        bench = host(); original = bench.owner
        reply = bench.refresh()
        self.assertEqual(reply["refresh"], "available")
        self.assertEqual(reply["page"]["summary"], {"activity": "Activite A", "mode": "paused",
                         "raw": "8", "products": "1", "reserved": "4"})
        self.assertEqual({x["key"] for x in reply["page"]["menu"]["actions"]}, set(ALL))
        self.assertEqual(reply["page"]["diagnostic"]["view"]["header"], {"phase": "reading", "at": "1"})
        self.assertIs(bench.owner, original)
        self.assertEqual(b_mode(original), "ready")

    def test_withdraw_keeps_work_products_and_engagements(self):
        bench = host(); page = bench.refresh(); original = bench.owner
        before = export_dispatch(original)
        reply = bench.submit(intent_for(page, "withdraw"))
        self.assertEqual(reply["feedback"]["status"], "adopted")
        self.assertEqual(summary(bench.owner), ("paused", 8, 1, 4, True))
        self.assertNotIn(A, bench.owner.entries)
        self.assertEqual(bench.owner.read(bench.owner.entries[B].ticket).status, "waiting")
        self.assertEqual(export_dispatch(original), before)
        self.assertEqual(reply["page"]["menu"]["actions"], [])

    def test_cancel_releases_only_remainders_without_starting_the_other_work(self):
        bench = host(); page = bench.refresh()
        reply = bench.submit(intent_for(page, "cancel"))
        self.assertEqual(reply["feedback"]["status"], "adopted")
        self.assertEqual(summary(bench.owner), ("cancelled", 8, 1, 0, False))
        self.assertEqual(b_mode(bench.owner), "ready")
        self.assertEqual(bench.owner.now.ticks, 1)
        self.assertEqual(bench.owner.read(bench.owner.entries[B].ticket).status, "eligible")
        later = bench.owner.commit(bench.owner.prepare_dispatch())
        self.assertEqual(b_mode(later), "running")  # an EXPLICIT separate operation

    def test_disclosure_and_controls_are_independent(self):
        bench = host(readable=False)
        page = bench.refresh()
        self.assertIsNone(page["page"]["summary"])
        self.assertEqual(page["page"]["diagnostic"]["view"]["requests"], [])
        reply = bench.submit(intent_for(page, "withdraw"))
        self.assertEqual(reply["feedback"]["status"], "adopted")
        self.assertEqual(reply["page"]["diagnostic"]["view"]["requests"], [])

    def test_observer_cannot_inject_an_unoffered_action(self):
        bench = host(allowed=(), offered=()); page = bench.refresh(); original = bench.owner
        wire = {"schema": "noyau.action_intent", "version": 1,
                "context": page["page"]["menu"]["context"], "action": "cancel"}
        reply = bench.submit(wire)
        self.assertEqual(reply["feedback"]["status"], "not_adopted")
        self.assertIs(bench.owner, original)

    def test_current_rights_are_rechecked_not_read_from_old_menu(self):
        bench = host(); page = bench.refresh(); original = bench.owner
        bench.set_policy(WorkbenchPolicy(True, ALL, ()))
        reply = bench.submit(intent_for(page, "cancel"))
        self.assertEqual(reply["feedback"]["status"], "not_adopted")
        self.assertIs(bench.owner, original)

    def test_second_permission_check_can_refuse_a_prepared_control(self):
        bench = host(); page = bench.refresh(); original = bench.owner
        with patch.object(bench, "_allowed", side_effect=[ALL, ()]):
            reply = bench.submit(intent_for(page, "cancel"))
        self.assertEqual(reply["feedback"]["status"], "not_adopted")
        self.assertIs(bench.owner, original)

    def test_refresh_replaces_context_without_retargeting_old_click(self):
        bench = host(); old = bench.refresh(); original = bench.owner
        fresh = bench.refresh()
        self.assertNotEqual(old["page"]["menu"]["context"], fresh["page"]["menu"]["context"])
        reply = bench.submit(intent_for(old, "cancel"))
        self.assertEqual(reply["feedback"]["status"], "not_adopted")
        self.assertIs(bench.owner, original)

    def test_another_session_context_is_not_accepted(self):
        first, second = host(), host()
        old = first.refresh(); second.refresh(); original = second.owner
        reply = second.submit(intent_for(old, "cancel"))
        self.assertEqual(reply["feedback"]["status"], "not_adopted")
        self.assertIs(second.owner, original)

    def test_restore_refuses_old_menu_and_fresh_refresh_works(self):
        bench = host(); old = bench.refresh(); original = bench.owner
        loaded = restore_dispatch(export_dispatch(original)).dispatch
        bench.replace_owner(loaded, expected=original)
        reply = bench.submit(intent_for(old, "cancel"))
        self.assertEqual(reply["feedback"]["status"], "not_adopted")
        self.assertIs(bench.owner, loaded)
        reply = bench.submit(intent_for(reply, "cancel"))
        self.assertEqual(reply["feedback"]["status"], "adopted")
        self.assertEqual(summary(bench.owner), ("cancelled", 8, 1, 0, False))

    def test_host_external_install_has_a_source_check(self):
        bench = host(); old = bench.owner; page = bench.refresh()
        bench.submit(intent_for(page, "withdraw")); current = bench.owner
        with self.assertRaises(ValueError): bench.replace_owner(old, expected=old)
        self.assertIs(bench.owner, current)

    def test_time_change_does_not_rebase_an_old_control(self):
        bench = host(); old = bench.refresh(); original = bench.owner
        advance = original.group.prepare_advance(original.group.group.clock.instant(2))
        new = original.commit(original.prepare_group(advance))
        bench.replace_owner(new, expected=original)
        reply = bench.submit(intent_for(old, "cancel"))
        self.assertEqual(reply["feedback"]["status"], "not_adopted")
        self.assertIs(bench.owner, new)
        self.assertEqual(summary(new), ("paused", 8, 1, 4, True))

    def test_repeated_old_click_has_no_second_effect(self):
        bench = host(); page = bench.refresh(); wire = intent_for(page, "cancel")
        first = bench.submit(wire); after = bench.owner
        second = bench.submit(wire)
        self.assertEqual((first["feedback"]["status"], second["feedback"]["status"]),
                         ("adopted", "not_adopted"))
        self.assertIs(bench.owner, after)

    def test_malformed_wire_never_supplies_target_or_rights(self):
        for extra in ({"target": A}, {"allowed": list(ALL)}, {"priority": 99}, {"audience": "admin"}):
            bench = host(); page = bench.refresh(); original = bench.owner
            wire = intent_for(page, "cancel"); wire.update(extra)
            reply = bench.submit(wire)
            self.assertEqual(reply["feedback"]["status"], "not_adopted")
            self.assertIs(bench.owner, original)

    def test_read_and_controls_never_dispatch_or_start_work(self):
        bench = host()
        with patch.object(ActivityDispatch, "prepare_dispatch", side_effect=AssertionError("dispatch")):
            reply = bench.refresh()
            reply = bench.submit(intent_for(reply, "cancel"))
        self.assertEqual(reply["feedback"]["status"], "adopted")
        self.assertEqual(b_mode(bench.owner), "ready")

    def test_refresh_failure_after_adoption_never_reports_a_rollback(self):
        bench = host(); page = bench.refresh(); wire = intent_for(page, "cancel")
        with patch.object(bench, "_build_page", side_effect=RuntimeError("private refresh details")):
            reply = bench.submit(wire)
            self.assertEqual(reply["feedback"]["status"], "adopted")
            self.assertEqual(reply["refresh"], "unavailable")
            self.assertIsNone(reply["page"])
            self.assertEqual(bench.submit(wire)["feedback"]["status"], "not_adopted")
        self.assertEqual(summary(bench.owner), ("cancelled", 8, 1, 0, False))
        self.assertEqual(bench.refresh()["page"]["summary"]["mode"], "cancelled")
        self.assertNotIn("private", json.dumps(reply))

    def test_feedback_build_failure_before_install_does_not_publish_candidate(self):
        bench = host(); page = bench.refresh(); original = bench.owner
        with patch("examples.situated_workbench.action_feedback_document", side_effect=RuntimeError("private feedback")):
            reply = bench.submit(intent_for(page, "cancel"))
        self.assertEqual(reply["feedback"]["status"], "not_adopted")
        self.assertIs(bench.owner, original)

    def test_unexpected_native_error_is_not_a_public_reason(self):
        bench = host(); page = bench.refresh(); original = bench.owner
        with patch("examples.situated_workbench.prepare_action", side_effect=RuntimeError("private native details")):
            reply = bench.submit(intent_for(page, "cancel"))
        self.assertEqual(reply["feedback"]["status"], "not_adopted")
        self.assertIs(bench.owner, original)
        self.assertNotIn("private", json.dumps(reply))

    def test_two_simultaneous_clicks_have_one_adoption(self):
        bench = host(); page = bench.refresh(); wire = intent_for(page, "cancel")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(bench.submit, [wire, wire]))
        self.assertEqual(sorted(x["feedback"]["status"] for x in results), ["adopted", "not_adopted"])
        self.assertEqual(summary(bench.owner), ("cancelled", 8, 1, 0, False))

    def test_failed_public_budget_invalidates_menu_not_world(self):
        bench = host(max_public_bytes=0); original = bench.owner
        reply = bench.refresh()
        self.assertEqual(reply, {"feedback": None, "refresh": "unavailable", "page": None})
        self.assertIsNone(bench._binding)
        self.assertIs(bench.owner, original)

    def test_public_data_are_detached_and_do_not_include_raw_names(self):
        bench = host(hidden=3); page = bench.refresh(); saved = deepcopy(page)
        page["page"]["summary"]["raw"] = "999"
        page["page"]["menu"]["actions"].clear()
        self.assertEqual(bench.refresh()["page"]["summary"]["raw"], "8")
        text = json.dumps(saved)
        for private in ("private-", "revision", "request_serial", "activity_rank", "_owner", "_binding"):
            self.assertNotIn(private, text)
        self.assertEqual(json.loads(text), saved)

    def test_policy_types_and_lists_are_validated_and_detached(self):
        values = ["cancel"]; p = WorkbenchPolicy(True, values, values); values.clear()
        self.assertEqual(p.offered, ("cancel",))
        for args in ((1, (), ()), (True, ["cancel", "cancel"], ()), (True, ["all"], ())):
            with self.assertRaises((ValueError, TypeError)): WorkbenchPolicy(*args)
        for bad in (-1, True, 1048577):
            with self.assertRaises(ValueError): host(max_public_bytes=bad)

    def test_console_refresh_does_not_submit_and_click_is_sent_once(self):
        bench = host(); calls = []
        def submit(wire): calls.append(wire); return bench.submit(wire)
        out = io.StringIO()
        self.assertEqual(run_console(bench.refresh, submit, inp=io.StringIO("voir\nannuler\nquitter\n"), out=out), 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(summary(bench.owner), ("cancelled", 8, 1, 0, False))
        self.assertIn("pas un demarrage", out.getvalue())

    def test_console_never_retries_after_refresh_error(self):
        bench = host(); build = bench._build_page; n = 0; sent = []
        def sometimes():
            nonlocal n
            n += 1
            if n == 2: raise RuntimeError("private")
            return build()
        def submit(wire): sent.append(wire); return bench.submit(wire)
        out = io.StringIO()
        with patch.object(bench, "_build_page", side_effect=sometimes):
            run_console(bench.refresh, submit, inp=io.StringIO("annuler\nannuler\nvoir\nquitter\n"), out=out)
        self.assertEqual(len(sent), 1)
        self.assertIn("Vue indisponible", out.getvalue())
        self.assertIn("annulee", out.getvalue())

    def test_renderer_quotes_public_labels_and_never_uses_a_raw_fallback(self):
        page = host().refresh()
        page["page"]["menu"]["actions"][0]["label"] = "x\x1b[2J\u202e"
        page["page"]["diagnostic"]["secret"] = "private-unrendered"
        text = render_reply(page)
        self.assertNotIn("\x1b", text); self.assertNotIn("\u202e", text)
        self.assertIn("\\u001b", text); self.assertNotIn("private-unrendered", text)

    def test_unknown_and_oversized_console_input_perform_no_action(self):
        for text, expected in (("inconnu\nquitter\n", 0), ("x" * 129 + "\nannuler\n", 2)):
            bench = host(); original = bench.owner; sent = []
            def submit(wire): sent.append(wire); return bench.submit(wire)
            result = run_console(bench.refresh, submit, inp=io.StringIO(text), out=io.StringIO())
            self.assertEqual(result, expected); self.assertFalse(sent); self.assertIs(bench.owner, original)

    def test_scalar_material_oracle_and_restored_public_worlds(self):
        count = 0
        for hidden in (0, 1, 3):
            for restored in (False, True):
                for authorized in (False, True):
                    for operation in ALL:
                        bench = host(hidden=hidden, restored=restored, allowed=ALL if authorized else ())
                        page = bench.refresh()
                        reply = bench.submit(intent_for(page, operation))
                        cancelled = authorized and operation == "cancel"
                        expected = ("cancelled" if cancelled else "paused", 8, 1, 0 if cancelled else 4, not cancelled)
                        self.assertEqual(summary(bench.owner), expected)
                        self.assertEqual(A in bench.owner.entries, not authorized)
                        self.assertEqual(b_mode(bench.owner), "ready")
                        self.assertEqual(reply["feedback"]["status"], "adopted" if authorized else "not_adopted")
                        self.assertEqual(reply["page"]["summary"], {"activity": "Activite A", "mode": expected[0],
                            "raw": "8", "products": "1", "reserved": str(expected[3])})
                        self.assertNotIn("private-", json.dumps(reply)); count += 1
        print(f"C05Q_CONSUMER_ORACLE_CASES={count}")

    def test_hidden_queue_variations_have_identical_disclosed_data(self):
        documents = []
        for hidden in (0, 1, 3):
            page = host(hidden=hidden).refresh()
            page["page"]["menu"]["context"] = "independent-routing-entropy"
            documents.append(page)
        self.assertEqual(documents, [documents[0]] * len(documents))

    def test_cli_and_observer_path(self):
        for role, command, expected in (("operator", "annuler", "annulee"),
                                         ("operator", "retirer", "suspendue"),
                                         ("observer", "annuler", "Choix non propose")):
            result = subprocess.run([sys.executable, "-m", "examples.situated_workbench", "--role", role],
                input=command + "\nquitter\n", text=True, capture_output=True, cwd=ROOT, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(expected, result.stdout); self.assertNotIn("private-", result.stdout)

    def test_public_client_isolated_in_another_process_without_noyau(self):
        producer = subprocess.run([sys.executable, "-m", "examples.situated_workbench", "--json"],
            text=True, capture_output=True, cwd=ROOT, check=True, timeout=30)
        client = str(ROOT / "examples" / "situated_client.py")
        code = "import runpy,sys; runpy.run_path(sys.argv[1],run_name='__main__'); assert not any(x=='noyau' or x.startswith('noyau.') for x in sys.modules)"
        result = subprocess.run([sys.executable, "-I", "-S", "-c", code, client],
            input=producer.stdout, text=True, capture_output=True, check=True, timeout=30)
        self.assertIn("suspendue", result.stdout); self.assertNotIn("private-", result.stdout)

    def test_source_copy_runs_without_checkout_or_site_packages(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ("examples", "noyau"):
                shutil.copytree(ROOT / name, Path(directory) / name, ignore=shutil.ignore_patterns("__pycache__"))
            code = "import sys,runpy; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('examples.situated_workbench',run_name='__main__')"
            result = subprocess.run([sys.executable, "-I", "-S", "-c", code, directory],
                input="annuler\nquitter\n", text=True, capture_output=True, cwd=directory, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr); self.assertIn("annulee", result.stdout)

    def test_catalogue_links_resolve_and_runtime_does_not_import_workbench(self):
        manifest = json.loads((ROOT / "catalogue/c05q.json").read_text())
        for name in ("guide", "plan", "receipt", "host", "client"):
            self.assertTrue((ROOT / manifest[name]).is_file(), name)
        code = "import sys; import noyau.admission_actions; assert 'examples.situated_workbench' not in sys.modules"
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
