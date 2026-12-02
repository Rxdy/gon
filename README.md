# gon

Un skill Claude Code qui économise les tokens : la session (Sonnet) exécute, Opus n'intervient qu'à trois moments (plan, blocage, vérification finale), et les sous-agents Haiku/Sonnet absorbent la lecture volumineuse.

## Installation

```bash
git clone https://github.com/Rxdy/gon ~/.claude/skills/gon
mkdir -p ~/.claude/agents && cp ~/.claude/skills/gon/agents/*.md ~/.claude/agents/
```

Puis, dans votre `CLAUDE.md` (sinon le skill ne se déclenche que s'il est invoqué avec `/gon`) :

```
Pour toute tâche qui touche plus de deux fichiers ou de la logique, appliquer le skill gon, y compris la vérification par Opus avant de déclarer la tâche terminée.
```

Les agents du dossier `agents/` sont facultatifs : sans eux, le skill lance des agents avec `model: "opus"` ou `model: "haiku"`.
- `conseiller` (Opus) : avis sur un plan ou un blocage, sans rien modifier.
- `relecteur` (Opus) : relecture avant de déclarer une tâche terminée.
- `actions` (Haiku) : actions mécaniques entièrement décrites dans le brief (issues gh, étiquettes, lots de renommages). Il prépare sans publier, sauf si le brief dit « exécute ».
- `trouve` (Haiku) : recherche mécanique dans le code.

## Le conseiller natif (`/advisor`)

Claude Code propose une commande expérimentale `/advisor opus`, qui laisse Opus conseiller un modèle principal Sonnet. Elle est complémentaire : le skill dit quand escalader, `/advisor` fournit le mécanisme. Voir la documentation officielle (page « advisor »).

## Tester et améliorer

Ouvrir une session neuve, donner une tâche de test (par exemple modifier trois fichiers d'un petit projet) et vérifier que :

1. le plan est soumis à Opus avant toute modification ;
2. `relecteur` est lancé avant le « terminé » ;
3. la dernière ligne liste les points de contrôle faits et sautés.

Si un point manque, ajuster la description du skill (elle gouverne le déclenchement) puis rejouer.

## Mesurer le coût

`scripts/gon_stats.py` lit les journaux de Claude Code et affiche les tokens et un coût estimé par modèle et par agent, sous-agents imbriqués compris. Les tarifs sont dans `scripts/prices.json` (à vérifier sur la page officielle).

```bash
python3 scripts/gon_stats.py                 # dernière session du dossier courant
python3 scripts/gon_stats.py --detail        # une ligne par sous-agent
python3 scripts/gon_stats.py --all --by-session
python3 scripts/gon_stats.py --export ~/archive.json   # une ligne par session, tous projets
```

Claude Code supprime les anciens journaux après 30 jours par défaut. Pour comparer des mois, exportez avant, ou réglez `cleanupPeriodDays` dans `settings.json`.

Les cas de test sont dans `evals/` (une tâche à trois fichiers où Opus doit être appelé, une tâche triviale où il ne doit pas l'être).

## Licence

MIT
