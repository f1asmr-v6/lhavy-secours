# Bibliothèque de secours de Lhavy.com

[Consulter les textes en lecture seule](https://f1asmr-v6.github.io/lhavy-secours/)

Cette copie permet de lire les articles et les pages publics lorsque le site principal est indisponible. Ajoute le lien à tes favoris pour pouvoir le retrouver pendant une panne.

Le sommaire indique la date de la copie. Les textes et la feuille de style sont hébergés ensemble. Les liens marqués ↗ et les documents PDF restent sur leurs sites d’origine. Les illustrations indisponibles pendant la préparation peuvent être absentes.

## Mettre la copie à jour

GitHub Actions synchronise automatiquement les articles et les pages publics **tous les jours à 4 h 37, heure de Paris**, été comme hiver. GitHub peut lancer la tâche avec un peu de retard.

Pour actualiser la copie entre deux passages, ouvrir [Publier la bibliothèque de secours](https://github.com/f1asmr-v6/lhavy-secours/actions/workflows/publier.yml) et choisir **Run workflow** sur la branche `main`. Les modifications du générateur, de la feuille de style ou du workflow sur cette branche déclenchent également une publication.

[GitHub désactive les exécutions planifiées](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) après 60 jours sans activité dans un dépôt public. Si cela arrive, ouvrir le workflow et choisir **Enable workflow**.

Le programme lit les contenus publiés par l’API publique de WordPress. Il écarte les contenus protégés par mot de passe, reconstruit les liens internes et vérifie les fichiers avant publication. Les formulaires, les commentaires et les comptes utilisateurs ne sont pas repris. Une copie déjà déployée reste consultable en cas d’échec de la construction suivante.

Cette version est un instantané. Une modification ou un retrait sur le site d’origine apparaît lors de la prochaine publication réussie. Elle ne permet pas de restaurer une installation WordPress.
