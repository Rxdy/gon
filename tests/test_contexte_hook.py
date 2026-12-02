import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ICI = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("contexte_hook", os.path.join(ICI, "..", "scripts", "contexte_hook.py"))
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)


def ligne(tokens, sidechain=False):
    return json.dumps({"isSidechain": sidechain, "message": {
        "usage": {"input_tokens": 2, "cache_read_input_tokens": tokens - 2, "cache_creation_input_tokens": 0}}})


class ContexteHook(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        hook.ETAT = os.path.join(self.dir, "etat")
        self.journal = os.path.join(self.dir, "s.jsonl")

    def ecrire(self, *lignes):
        with open(self.journal, "w") as f:
            f.write("\n".join(lignes) + "\n")

    def lancer(self, session="s1"):
        entree = json.dumps({"transcript_path": self.journal, "session_id": session})
        sortie = io.StringIO()
        ancien = sys.stdin
        sys.stdin = io.StringIO(entree)
        try:
            with redirect_stdout(sortie):
                hook.main()
        finally:
            sys.stdin = ancien
        return sortie.getvalue()

    def test_silence_sous_le_seuil(self):
        self.ecrire(ligne(100_000))
        self.assertEqual(self.lancer(), "")

    def test_rappel_au_seuil_puis_silence(self):
        self.ecrire(ligne(160_000))
        sortie = json.loads(self.lancer())
        self.assertEqual(sortie["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("/clear", sortie["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.lancer(), "")  # même palier : pas de répétition

    def test_nouveau_rappel_au_palier_suivant(self):
        self.ecrire(ligne(160_000))
        self.lancer()
        self.ecrire(ligne(270_000))
        self.assertNotEqual(self.lancer(), "")

    def test_compteur_repart_apres_clear(self):
        self.ecrire(ligne(160_000))
        self.lancer()
        self.ecrire(ligne(20_000))
        self.assertEqual(self.lancer(), "")  # sous le seuil : compteur remis à zéro
        self.ecrire(ligne(170_000))
        self.assertNotEqual(self.lancer(), "")

    def test_sous_agents_ignores(self):
        self.ecrire(ligne(50_000), ligne(900_000, sidechain=True))
        self.assertEqual(self.lancer(), "")

    def test_erreurs_silencieuses(self):
        self.journal = os.path.join(self.dir, "absent.jsonl")
        self.assertEqual(self.lancer(), "")
        self.ecrire("pas du json", "{}")
        self.assertEqual(self.lancer(), "")

    def test_sessions_independantes(self):
        self.ecrire(ligne(160_000))
        self.lancer("a")
        self.assertNotEqual(self.lancer("b"), "")


if __name__ == "__main__":
    unittest.main()
