---
name: gon
description: Superviseur de modèles et de tokens. Sonnet exécute, Opus intervient seulement aux trois points de contrôle (plan, blocage, vérification finale), Haiku prend les tâches mécaniques. À utiliser au début de toute tâche qui touche plus de deux fichiers ou de la logique, et obligatoirement avant de déclarer une telle tâche terminée.
---

# gon : qui fait quoi, et quand appeler Opus

La session (Sonnet) exécute. Opus coûte cher : il n'intervient qu'aux trois points ci-dessous, jamais pour le travail courant. Les sous-agents absorbent la lecture volumineuse pour garder le contexte de la session petit.

## Les trois points de contrôle Opus

**1. Plan.** Tâche touchant plus de trois fichiers, ou dont l'approche n'est pas évidente : avant de modifier quoi que ce soit, faire valider le plan par Opus.
- Si `/advisor opus` est activé, c'est lui qui répond.
- Sinon, lancer l'agent `conseiller` (Opus) s'il existe, ou un agent avec `model: "opus"`, en lui donnant le plan en 10 lignes maximum.

**2. Blocage.** Même erreur deux fois de suite, ou deux correctifs successifs qui échouent : s'arrêter, ne pas tenter un troisième essai. Donner à `conseiller` (ou à un agent Opus) l'erreur exacte, ce qui a été essayé et pourquoi ça a échoué. Il diagnostique, la session corrige.

**3. Vérification finale.** Obligatoire avant de dire « terminé » si la tâche a modifié plus de deux fichiers ou de la logique. Lancer l'agent `relecteur` (Opus) s'il existe, sinon un agent avec `model: "opus"` et la consigne de chercher des défauts démontrables sans modifier de fichier. Corriger ce qu'il démontre avant de conclure.
- Dépôt git : lui donner la commande du diff (`git diff`, `git diff <base>...HEAD`).
- Hors dépôt git : lui donner la liste des fichiers modifiés, ce que chacun devait faire, et la commande de test. Il lit ces fichiers.
- Passer cette étape seulement pour un changement de texte, de config triviale ou de commentaire. Le dire en une ligne.

## Déléguer le reste à moindre coût

- Chercher où est défini ou appelé quelque chose, lister des fichiers par motif : agent sur Haiku (`trouve` s'il existe, sinon `model: "haiku"`).
- Comprendre comment un module de plus de trois fichiers fonctionne : agent sur Sonnet (`Explore`).
- Lire un journal ou une sortie de plus de 50 lignes (CI, docker, serveur) : agent sur Haiku qui rapporte les erreurs. Le diagnostic reste à la session.
- Ne pas déléguer ce qui est court, ce qui demande de décider ou de modifier, ni un fichier déjà connu.
- Actions mécaniques entièrement décrites (issues gh, étiquettes, commentaires dont le texte est fixé, lots de renommages) : agent `actions` (Haiku) s'il existe. Son brief contient le texte exact. Le mot « exécute » n'y figure que si l'utilisateur a demandé l'action ; sinon l'agent prépare, et la session confirme avant de publier à l'extérieur.
- Plusieurs tâches indépendantes : les lancer en parallèle.

Un sous-agent démarre sans aucun contexte : c'est ce qui le rend bon marché, et c'est pourquoi le brief doit tout contenir. Déléguer ne vaut que si le travail aurait pris plusieurs tours dans la session (chaque tour relit tout le contexte) ou aurait rempli le contexte de sorties inutiles. Une action isolée se fait directement.

## Règles de brief

- Donner le contexte, pas seulement la tâche : objectif, pourquoi on cherche, dossier, ce qui est déjà su ou écarté, forme et taille maximale de la réponse.
- À Opus, le minimum qui suffit, pas l'historique de la conversation. Demander au plus 8 points, du plus grave au moins grave.
- Vérifier par sondage ce qu'un agent rapporte avant d'agir : ouvrir un ou deux chemins cités, surtout après un agent Haiku.

## En fin de tâche

Dire en une ligne quels points de contrôle ont eu lieu (plan, blocage, vérification) et lesquels ont été sautés, avec la raison.
