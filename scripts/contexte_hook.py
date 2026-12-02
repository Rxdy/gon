#!/usr/bin/env python3
"""gon-contexte : hook UserPromptSubmit qui prévient le modèle quand le contexte devient trop gros.

Le modèle ne voit pas la taille de son propre contexte. Ce hook la mesure dans le journal de la
session (dernier usage : entrée + lecture + écriture de cache) et, au-delà d'un seuil, ajoute un
rappel au contexte : finir la tâche en cours, ne pas en ouvrir de nouvelle, proposer /clear.
Le rappel n'est donné qu'une fois par palier (seuil, puis tous les PAS tokens au-dessus).

Réglages (variables d'environnement) :
  GON_SEUIL_TOKENS  seuil du premier rappel (défaut 150000, soit 15 % d'une fenêtre de 1 M)
  GON_PAS_TOKENS    écart entre deux rappels suivants (défaut 100000)

À brancher dans settings.json : hooks.UserPromptSubmit -> commande `contexte_hook.py`.
Toute erreur est silencieuse : un hook de confort ne doit jamais gêner la session.
"""
import json
import os
import sys
import tempfile

SEUIL = int(os.environ.get("GON_SEUIL_TOKENS", "150000"))
PAS = int(os.environ.get("GON_PAS_TOKENS", "100000"))
LECTURE_MAX = 3_000_000  # octets lus à la fin du journal
ETAT = os.path.join(tempfile.gettempdir(), "gon-contexte")


def contexte_courant(journal):
    """Taille du contexte au dernier tour du fil principal (sous-agents exclus), ou None."""
    with open(journal, "rb") as f:
        f.seek(0, os.SEEK_END)
        taille = f.tell()
        f.seek(max(0, taille - LECTURE_MAX))
        morceau = f.read().decode("utf8", errors="replace")
    dernier = None
    for ligne in morceau.splitlines():
        try:
            d = json.loads(ligne)
        except ValueError:
            continue
        u = (d.get("message") or {}).get("usage")
        if not u or d.get("isSidechain"):
            continue
        dernier = (u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                   + u.get("cache_creation_input_tokens", 0))
    return dernier


def palier(tokens):
    """0 sous le seuil, 1 au seuil, 2 au seuil + PAS, etc."""
    return 0 if tokens < SEUIL else 1 + (tokens - SEUIL) // PAS


def message(tokens):
    return (f"Rappel gon : le contexte de cette session atteint environ {tokens // 1000} 000 tokens. "
            "Chaque tour relit tout ce contexte, donc le coût monte. Termine la tâche en cours sans en "
            "ouvrir de nouvelle, évite de lire de gros fichiers entiers, et propose à l'utilisateur de "
            "faire /clear à la fin de la tâche (un recap est conservé automatiquement).")


def deja_donne(session):
    try:
        with open(os.path.join(ETAT, session)) as f:
            return int(f.read())
    except (OSError, ValueError):
        return 0


def noter(session, p):
    os.makedirs(ETAT, exist_ok=True)
    with open(os.path.join(ETAT, session), "w") as f:
        f.write(str(p))


def main():
    if os.environ.get("RECAP_SESSION_EN_COURS"):  # le `claude -p` du recap ne doit pas être gêné
        return
    try:
        d = json.load(sys.stdin)
        journal = d.get("transcript_path")
        session = "".join(c for c in str(d.get("session_id", "")) if c.isalnum() or c in "-_") or "inconnue"
        if not journal or not os.path.isfile(journal):
            return
        tokens = contexte_courant(journal)
        if tokens is None:
            return
        p = palier(tokens)
        if p == 0:
            noter(session, 0)  # après un /clear ou un /compact, le compteur repart
            return
        if p <= deja_donne(session):
            return
        noter(session, p)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                 "additionalContext": message(tokens)}}, ensure_ascii=False))
    except Exception:
        return


if __name__ == "__main__":
    main()
